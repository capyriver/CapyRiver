"""One-process Kaggle runner for the +68.7 EAGLE3 configuration.

Run only after the SFT workload has released the GPU. This script does not
install packages, download weights, save a Kaggle version, or submit anything.
It launches vLLM, runs either the S2/S3 diagnostic or the complete official
quality + loadgen + score pipeline, then terminates its own server process.

Examples (from a Kaggle notebook cell):
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache fixed --phase diag
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache auto --phase diag
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache auto --phase diag --diag-scenarios S1,S4 --enable-prefix-caching
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache auto --phase diag --max-num-seqs 64 --dynamic-speculation
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache auto --phase diag --max-num-seqs 64 --dynamic-schedule low-overhead
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache auto --phase diag --max-num-seqs 64 --max-num-active-seqs 48
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache auto --phase diag --diag-scenarios S2,S3 --speculative-tokens 5
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache auto --phase diag --diag-scenarios S2,S3 --speculative-tokens 7
  !python /kaggle/working/devops_kaggle_eagle3_runner.py --cache auto --phase full
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


DATASET = Path("/kaggle/input/datasets/gefghfhrgbnrtbrtbrt/devops-contest-inference-2xt4")
TARGET = Path("/tmp/models/Qwen3-8B")
HEAD = Path("/tmp/models/Qwen3-8B-EAGLE3")
WORK = Path("/kaggle/working")
PORT = 8000
BASELINE_KV_BYTES = 2_684_354_560
STARTUP_LIMIT_S = 900
QUALITY_TIMEOUT_S = 1200
DIAGNOSTIC_LOADGEN_TIMEOUT_S = 1800
FULL_LOADGEN_TIMEOUT_S = 2400
SCORE_TIMEOUT_S = 120


def run_to_log(args: list[str], cwd: Path, log_path: Path, timeout_s: int) -> None:
    print(f"RUN {Path(args[0]).name} {' '.join(args[1:])}", flush=True)
    with log_path.open("w", encoding="utf-8") as log:
        try:
            result = subprocess.run(
                args, cwd=cwd, stdout=log, stderr=subprocess.STDOUT,
                check=False, timeout=timeout_s,
            )
        except subprocess.TimeoutExpired as e:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-6000:]
            raise TimeoutError(
                f"Command exceeded its {timeout_s}s limit: {args}\n{tail}"
            ) from e
    print(f"EXIT {result.returncode} LOG {log_path}", flush=True)
    if result.returncode:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-6000:]
        raise RuntimeError(f"Command failed ({result.returncode}): {args}\n{tail}")


def gpu_snapshot() -> str:
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=index,name,memory.total,memory.used,utilization.gpu", "--format=csv,noheader"],
        capture_output=True, text=True, check=False, timeout=20,
    )
    if result.returncode:
        raise RuntimeError(f"nvidia-smi failed: {result.stderr[-2000:]}")
    print("GPU_STATE\n" + result.stdout.strip(), flush=True)
    return result.stdout.strip()


def start_gpu_telemetry(path: Path, interval_s: float = 5.0) -> tuple[threading.Event, threading.Thread]:
    stop = threading.Event()

    def sample() -> None:
        with path.open("w", encoding="utf-8", buffering=1) as log:
            log.write("timestamp_utc,index,name,memory_used_mib,utilization_pct\n")
            while not stop.wait(interval_s):
                result = subprocess.run(
                    ["nvidia-smi", "--query-gpu=index,name,memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, check=False, timeout=15,
                )
                stamp = datetime.now(timezone.utc).isoformat()
                for row in result.stdout.splitlines():
                    log.write(f"{stamp},{row}\n")
                if result.returncode:
                    log.write(f"{stamp},telemetry_error,{result.stderr.strip()}\n")

    thread = threading.Thread(target=sample, name="gpu-telemetry", daemon=True)
    thread.start()
    return stop, thread


def preflight(args: argparse.Namespace, head_dir: Path) -> None:
    required = (DATASET / "loadgen.py", DATASET / "quality.py", DATASET / "score.py",
                DATASET / "contest.json", DATASET / "baseline.json",
                TARGET / "config.json", head_dir / "config.json")
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise FileNotFoundError("Required files are missing; stopping before GPU launch:\n" + "\n".join(missing))
    for config_path in (TARGET / "config.json", head_dir / "config.json",
                        DATASET / "contest.json", DATASET / "baseline.json"):
        try:
            parsed = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as e:
            raise RuntimeError(f"Invalid JSON in {config_path}; stopping before GPU launch: {e}") from e
        if not isinstance(parsed, dict):
            raise RuntimeError(f"Expected a JSON object in {config_path}; stopping before GPU launch.")
    weight_suffixes = ("*.safetensors", "*.bin", "*.pt")
    for model_dir, label in ((TARGET, "Qwen3-8B target"), (head_dir, "EAGLE3 head")):
        if not any(next(model_dir.glob(pattern), None) is not None for pattern in weight_suffixes):
            raise FileNotFoundError(f"No top-level {label} weight files found in {model_dir}; stopping before GPU launch.")
    if args.baseline_run:
        try:
            run_data = json.loads(args.baseline_run.read_text(encoding="utf-8"))
            quality_data = json.loads(args.baseline_quality.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as e:
            raise RuntimeError(f"Invalid same-session baseline JSON; stopping before GPU launch: {e}") from e
        if not isinstance(run_data, dict) or not isinstance(quality_data, dict):
            raise RuntimeError("Same-session baseline files must contain JSON objects; stopping before GPU launch.")
        scenarios = set(json.loads((DATASET / "contest.json").read_text(encoding="utf-8"))["weights"])
        if isinstance(run_data.get("records"), dict):
            if not all(key in run_data for key in ("meta", "windows_s")):
                raise RuntimeError("Baseline run log is missing meta/windows_s; stopping before GPU launch.")
            if not scenarios.issubset(run_data["records"]) or not scenarios.issubset(run_data["windows_s"]):
                raise RuntimeError("Baseline run log must contain all four contest scenarios; stopping before GPU launch.")
        else:
            rates = run_data.get("goodput_per_min")
            if not isinstance(rates, dict) or not scenarios.issubset(rates):
                raise RuntimeError("Baseline score file must contain goodput_per_min for every scenario; stopping before GPU launch.")
        if not isinstance(quality_data.get("acc"), (int, float)):
            raise RuntimeError(f"Baseline quality file has no numeric 'acc': {args.baseline_quality}")
    try:
        installed_vllm = version("vllm")
    except PackageNotFoundError as e:
        raise RuntimeError("vLLM is not installed; refusing to install on this run. Prepare the runtime first.") from e
    print(f"VLLM_VERSION {installed_vllm}", flush=True)
    if installed_vllm != "0.34.0":
        raise RuntimeError(f"Expected contest baseline vLLM 0.34.0, found {installed_vllm}; stopping before GPU launch.")
    gpu_lines = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, check=True, timeout=20).stdout.strip().splitlines()
    if len(gpu_lines) != 2 or any("T4" not in line.upper() for line in gpu_lines):
        raise RuntimeError("Expected exactly two T4 GPUs; stopping before model launch. Detected:\n" + "\n".join(gpu_lines))
    print("GPU_DEVICES\n" + "\n".join(gpu_lines), flush=True)
    state = subprocess.run(
        ["nvidia-smi", "--query-gpu=index,memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=True, timeout=20,
    ).stdout.strip().splitlines()
    busy = []
    for row in state:
        index, used_mib, util_pct = (part.strip() for part in row.split(","))
        if int(used_mib) > 1024 or int(util_pct) > 10:
            busy.append(f"GPU {index}: {used_mib} MiB in use, {util_pct}% utilization")
    if busy:
        raise RuntimeError("GPU is not idle; refusing to overlap an existing workload:\n" + "\n".join(busy))
    print("GPU_IDLE_PREFLIGHT\n" + "\n".join(state), flush=True)
    # Avoid colliding with an existing server or another notebook workload.
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=1):
            raise RuntimeError(f"Port {PORT} already has a listener; stopping without touching it.")
    except OSError:
        pass
    gpu_snapshot()


def wait_ready(proc: subprocess.Popen[bytes], log_path: Path) -> float:
    started = time.monotonic()
    while time.monotonic() - started < STARTUP_LIMIT_S:
        if proc.poll() is not None:
            raise RuntimeError(f"vLLM exited early ({proc.returncode}):\n{log_path.read_text(errors='replace')[-6000:]}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2):
                elapsed = time.monotonic() - started
                print(f"SERVER_READY_SECONDS {elapsed:.1f}", flush=True)
                return elapsed
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5)
    raise TimeoutError(f"vLLM did not become ready in {STARTUP_LIMIT_S}s:\n{log_path.read_text(errors='replace')[-6000:]}")


def spec_metrics_snapshot() -> dict[str, object]:
    """Read aggregate EAGLE/speculative counters without changing request behavior."""
    names = (
        "vllm:spec_decode_num_drafts_total",
        "vllm:spec_decode_num_draft_tokens_total",
        "vllm:spec_decode_num_accepted_tokens_total",
    )
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/metrics", timeout=5) as response:
            body = response.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"available": False, "error": f"{type(exc).__name__}: {exc}"}

    totals = {name: 0.0 for name in names}
    found = set()
    for line in body.splitlines():
        if not line or line.startswith("#"):
            continue
        sample = re.match(r"^([^\s{]+)(?:\{[^}]*\})?\s+([-+0-9.eE]+)(?:\s+\d+)?$", line)
        if not sample:
            continue
        name, raw_value = sample.groups()
        if name in totals:
            try:
                totals[name] += float(raw_value)
                found.add(name)
            except ValueError:
                continue
    if not found:
        return {"available": False, "error": "speculative decoding counters were absent from /metrics"}
    return {"available": True, "counters": {name: totals[name] for name in sorted(found)}}


def save_spec_metrics_delta(out_dir: Path, label: str, before: dict[str, object],
                            after: dict[str, object]) -> dict[str, object]:
    """Persist before/after counters and derive acceptance for the wrapped loadgen."""
    payload: dict[str, object] = {"before": before, "after": after}
    if before.get("available") and after.get("available"):
        before_counters = before.get("counters", {})
        after_counters = after.get("counters", {})
        if isinstance(before_counters, dict) and isinstance(after_counters, dict):
            delta = {
                name: float(after_counters.get(name, 0.0)) - float(before_counters.get(name, 0.0))
                for name in before_counters.keys() | after_counters.keys()
            }
            drafts = delta.get("vllm:spec_decode_num_drafts_total", 0.0)
            proposed = delta.get("vllm:spec_decode_num_draft_tokens_total", 0.0)
            accepted = delta.get("vllm:spec_decode_num_accepted_tokens_total", 0.0)
            payload["delta"] = delta
            payload["draft_acceptance_rate"] = accepted / proposed if proposed > 0 else None
            payload["mean_acceptance_length"] = 1.0 + accepted / drafts if drafts > 0 else None
    path = out_dir / f"spec_metrics_{label}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def stop_owned_server(proc: subprocess.Popen[bytes]) -> None:
    if proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=20)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=10)
    print("OWN_SERVER_STOPPED", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", choices=("fixed", "auto"), required=True,
                        help="fixed reproduces the old 2.5 GiB cap; auto omits the manual cap")
    parser.add_argument("--phase", choices=("diag", "quality", "full"), required=True,
                        help="diag runs the selected subset; quality runs only the official quality gate; full runs quality, all scenarios, and score")
    parser.add_argument("--diag-scenarios", default="S2,S3",
                        help="comma-separated scenarios for --phase diag; for example S1,S4")
    parser.add_argument("--enable-prefix-caching", action="store_true",
                        help="enable vLLM prefix caching; useful to measure the shared S1/S4 system prompt")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--baseline-run", type=Path,
                        help="optional same-session baseline run.json for contest-style scoring")
    parser.add_argument("--baseline-quality", type=Path,
                        help="quality.json from the same session as --baseline-run")
    parser.add_argument("--max-num-seqs", type=int, default=32)
    parser.add_argument("--max-num-active-seqs", type=int, default=None,
                        help="optional vLLM admission cap independent of max-num-seqs; must be 1..max-num-seqs")
    parser.add_argument("--max-num-batched-tokens", type=int, default=4096)
    parser.add_argument("--speculative-tokens", type=int, choices=range(1, 8), default=3,
                        help="EAGLE3 draft width; compare 3/5/7 with standard verifier after SFT releases the GPU")
    parser.add_argument("--head-dir", type=Path, default=HEAD,
                        help="local EAGLE3 draft/head directory; may point to the SFT output")
    parser.add_argument("--dynamic-speculation", action="store_true",
                        help="use balanced vLLM 0.34 batch-size schedule: K=3/2/1/0 at batch sizes 1-4/5-16/17-64/65+")
    parser.add_argument("--dynamic-schedule", choices=("balanced", "low-overhead"), default=None,
                        help="choose EAGLE3 schedule: balanced=3/2/1/0; low-overhead=3/2/0/0 for batch ranges 1-4/5-16/17-64/65+")
    args = parser.parse_args()
    if bool(args.baseline_run) != bool(args.baseline_quality):
        parser.error("--baseline-run and --baseline-quality must be supplied together")
    if (args.baseline_run or args.baseline_quality) and args.phase != "full":
        parser.error("same-session baseline files are only used with --phase full")
    if args.dynamic_speculation and args.dynamic_schedule:
        parser.error("use either --dynamic-speculation or --dynamic-schedule, not both")
    if (args.dynamic_speculation or args.dynamic_schedule) and args.speculative_tokens != 3:
        parser.error("the current dynamic schedules are defined for the K=3 baseline; use static K for width comparisons")
    diag_scenarios = [item.strip().upper() for item in args.diag_scenarios.split(",") if item.strip()]
    if not diag_scenarios or len(set(diag_scenarios)) != len(diag_scenarios):
        parser.error("--diag-scenarios must contain unique scenario names")
    if args.phase == "diag":
        try:
            contest_scenarios = set(json.loads((DATASET / "contest.json").read_text(encoding="utf-8"))["weights"])
        except (OSError, UnicodeError, json.JSONDecodeError, KeyError) as e:
            parser.error(f"cannot read contest scenarios for --diag-scenarios: {e}")
        unknown = set(diag_scenarios) - contest_scenarios
        if unknown:
            parser.error("unknown --diag-scenarios: " + ", ".join(sorted(unknown)))
    if (args.max_num_active_seqs is not None
            and not 1 <= args.max_num_active_seqs <= args.max_num_seqs):
        parser.error("--max-num-active-seqs must be between 1 and --max-num-seqs")
    if args.max_num_seqs < 1:
        parser.error("--max-num-seqs must be at least 1")
    if args.max_num_batched_tokens < 1:
        parser.error("--max-num-batched-tokens must be at least 1")
    if args.baseline_run:
        args.baseline_run = args.baseline_run.expanduser().resolve()
        args.baseline_quality = args.baseline_quality.expanduser().resolve()
        missing_baseline = [str(path) for path in (args.baseline_run, args.baseline_quality) if not path.is_file()]
        if missing_baseline:
            parser.error("same-session baseline files do not exist: " + ", ".join(missing_baseline))
    head_dir = args.head_dir.expanduser().resolve()

    preflight(args, head_dir)
    WORK.mkdir(parents=True, exist_ok=True)
    dynamic_schedule = args.dynamic_schedule or ("balanced" if args.dynamic_speculation else None)
    # Include sub-second precision so rapid retries cannot collide on the same
    # output directory after an expensive GPU preflight.
    run_id = (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
              + f"_{args.cache}_s{args.max_num_seqs}"
              + f"_k{args.speculative_tokens}"
              + f"_a{args.max_num_active_seqs if args.max_num_active_seqs is not None else 'def'}"
              + f"_sched{dynamic_schedule or 'fixed'}_pc{int(args.enable_prefix_caching)}"
              + f"_seed{args.seed}_sc{''.join(diag_scenarios) if args.phase == 'diag' else 'full'}_{args.phase}")
    out_dir = WORK / f"devops_{run_id}"
    out_dir.mkdir(parents=True, exist_ok=False)

    env = os.environ.copy()
    env["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    spec_config = {
        "method": "eagle3",
        "model": str(head_dir),
        "num_speculative_tokens": args.speculative_tokens,
        "rejection_sample_method": "standard",
    }
    if dynamic_schedule:
        k_17_64 = 1 if dynamic_schedule == "balanced" else 0
        spec_config["num_speculative_tokens_per_batch_size"] = [
            [1, 4, 3], [5, 16, 2], [17, 64, k_17_64], [65, 512, 0],
        ]
    spec = json.dumps(spec_config, separators=(",", ":"))
    serve = [
        "vllm", "serve", str(TARGET),
        "--served-model-name", "qwen3-8b",
        "--tensor-parallel-size", "2",
        "--dtype", "half",
        "--port", str(PORT),
        "--max-model-len", "8192",
        "--speculative-config", spec,
        "--max-num-seqs", str(args.max_num_seqs),
        "--max-num-batched-tokens", str(args.max_num_batched_tokens),
        "--disable-custom-all-reduce",
    ]
    if args.max_num_active_seqs is not None:
        serve += ["--max-num-active-seqs", str(args.max_num_active_seqs)]
    if args.enable_prefix_caching:
        serve += ["--enable-prefix-caching"]
    if args.cache == "fixed":
        serve += ["--kv-cache-memory-bytes", str(BASELINE_KV_BYTES)]
    manifest = {
        "run_id": run_id,
        "phase": args.phase,
        "score_reference": "provided_baseline_files" if args.baseline_run else "published_baseline",
        "baseline_run": str(args.baseline_run) if args.baseline_run else None,
        "baseline_quality": str(args.baseline_quality) if args.baseline_quality else None,
        "seed": args.seed,
        "cache_mode": args.cache,
        "vllm_version": version("vllm"),
        "target": str(TARGET),
        "head": str(head_dir),
        "model_revision": "b968826d9c46dd6066d109eabc6255188de91218",
        "head_revision": "not recorded in old notebook backup; same local snapshot must be reused for A/B",
        "speculative_tokens": args.speculative_tokens,
        "dynamic_speculation": dynamic_schedule is not None,
        "dynamic_schedule": dynamic_schedule,
        "batch_size_schedule": spec_config.get("num_speculative_tokens_per_batch_size"),
        "max_num_seqs": args.max_num_seqs,
        "max_num_active_seqs": args.max_num_active_seqs,
        "max_num_batched_tokens": args.max_num_batched_tokens,
        "enable_prefix_caching": args.enable_prefix_caching,
        "diagnostic_scenarios": diag_scenarios if args.phase == "diag" else None,
        "verification": "standard",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "command": serve,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    gpu_snapshot()

    server_log = out_dir / "server.log"
    server_proc: subprocess.Popen[bytes] | None = None
    telemetry_stop, telemetry_thread = start_gpu_telemetry(out_dir / "gpu_telemetry.csv")
    try:
        with server_log.open("wb") as log:
            server_proc = subprocess.Popen(serve, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        (out_dir / "server.pid").write_text(str(server_proc.pid), encoding="ascii")
        startup_s = wait_ready(server_proc, server_log)
        manifest["server_ready_utc"] = datetime.now(timezone.utc).isoformat()
        manifest["startup_seconds"] = round(startup_s, 2)
        if startup_s > STARTUP_LIMIT_S:
            raise RuntimeError("15-minute startup gate exceeded")
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        gpu_snapshot()

        base = [sys.executable]
        if args.phase == "diag":
            metrics_before = spec_metrics_snapshot()
            run_to_log(base + [str(DATASET / "loadgen.py"), "--url", f"http://127.0.0.1:{PORT}",
                               "--model", "qwen3-8b", "--scenarios", ",".join(diag_scenarios), "--seed", str(args.seed),
                               "--out", str(out_dir / "diag.json")], DATASET, out_dir / "loadgen.log",
                       DIAGNOSTIC_LOADGEN_TIMEOUT_S)
            metrics_after = spec_metrics_snapshot()
            metrics = save_spec_metrics_delta(out_dir, "diag", metrics_before, metrics_after)
            manifest["spec_metrics"] = str(out_dir / "spec_metrics_diag.json")
            manifest["draft_acceptance_rate"] = metrics.get("draft_acceptance_rate")
            manifest["mean_acceptance_length"] = metrics.get("mean_acceptance_length")
            (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            print(
                f"DIAGNOSTIC_ONLY: scenarios={','.join(diag_scenarios)}; "
                "do not treat as an overall score.",
                flush=True,
            )
        else:
            run_to_log(base + [str(DATASET / "quality.py"), "--url", f"http://127.0.0.1:{PORT}",
                               "--model", "qwen3-8b", "--out", str(out_dir / "quality.json")], DATASET,
                       out_dir / "quality.log", QUALITY_TIMEOUT_S)
            quality = json.loads((out_dir / "quality.json").read_text(encoding="utf-8"))
            baseline = json.loads((DATASET / "baseline.json").read_text(encoding="utf-8"))
            quality_margin = json.loads((DATASET / "contest.json").read_text(encoding="utf-8"))["quality_margin"]
            quality_reference_acc = (
                float(json.loads(args.baseline_quality.read_text(encoding="utf-8"))["acc"])
                if args.baseline_quality else float(baseline["quality_acc"])
            )
            quality_floor = quality_reference_acc - float(quality_margin)
            quality_passes = float(quality["acc"]) >= quality_floor
            manifest["quality_accuracy"] = float(quality["acc"])
            manifest["quality_reference_accuracy"] = quality_reference_acc
            manifest["quality_floor"] = quality_floor
            manifest["quality_passes"] = quality_passes
            (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            print(f"QUALITY_GATE acc={quality['acc']:.6f} floor={quality_floor:.6f} passes={quality_passes}", flush=True)
            if not quality_passes:
                raise RuntimeError("Official quality threshold failed; skipping the expensive full loadgen run.")
            if args.phase == "full":
                metrics_before = spec_metrics_snapshot()
                run_to_log(base + [str(DATASET / "loadgen.py"), "--url", f"http://127.0.0.1:{PORT}",
                                   "--model", "qwen3-8b", "--seed", str(args.seed),
                                   "--out", str(out_dir / "run.json")], DATASET, out_dir / "loadgen.log",
                           FULL_LOADGEN_TIMEOUT_S)
                metrics_after = spec_metrics_snapshot()
                metrics = save_spec_metrics_delta(out_dir, "full", metrics_before, metrics_after)
                manifest["spec_metrics"] = str(out_dir / "spec_metrics_full.json")
                manifest["draft_acceptance_rate"] = metrics.get("draft_acceptance_rate")
                manifest["mean_acceptance_length"] = metrics.get("mean_acceptance_length")
                (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
                score_cmd = base + [str(DATASET / "score.py"), "--run", str(out_dir / "run.json"),
                                    "--quality", str(out_dir / "quality.json")]
                if args.baseline_run:
                    score_cmd += ["--baseline", str(args.baseline_run),
                                  "--baseline-quality", str(args.baseline_quality)]
                run_to_log(score_cmd, DATASET, out_dir / "score.log", SCORE_TIMEOUT_S)
                score_text = (out_dir / "score.log").read_text(encoding="utf-8", errors="replace")
                score_lines = [line.strip() for line in score_text.splitlines()
                               if line.startswith("SCORE:")]
                if len(score_lines) != 1:
                    raise RuntimeError(
                        "Official scorer did not emit exactly one SCORE line; "
                        f"inspect {out_dir / 'score.log'}"
                    )
                match = re.match(r"^SCORE:\s*([+-]?[0-9]+(?:\.[0-9]+)?)\b", score_lines[0])
                if not match:
                    raise RuntimeError(
                        f"Could not parse official scorer output: {score_lines[0]!r}"
                    )
                score_value = float(match.group(1))
                manifest["public_full_run_score"] = score_value
                manifest["score_line"] = score_lines[0]
                manifest["goal_score"] = 100.0
                manifest["public_full_run_target_met"] = score_value >= 100.0
                manifest["leaderboard_result_confirmed"] = False
                manifest["score_reference"] = (
                    "same_session_baseline"
                    if args.baseline_run
                    else "published_baseline"
                )
                (out_dir / "manifest.json").write_text(
                    json.dumps(manifest, indent=2), encoding="utf-8"
                )
            else:
                print("QUALITY_ONLY: public quality gate passed; no loadgen or score run.", flush=True)
        manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
        manifest["status"] = "complete"
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"RESULT_DIR {out_dir}", flush=True)
    except BaseException as exc:
        manifest["status"] = "failed"
        manifest["error"] = f"{type(exc).__name__}: {exc}"
        manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        raise
    finally:
        telemetry_stop.set()
        telemetry_thread.join(timeout=20)
        if server_proc is not None:
            stop_owned_server(server_proc)
        gpu_snapshot()


if __name__ == "__main__":
    main()

