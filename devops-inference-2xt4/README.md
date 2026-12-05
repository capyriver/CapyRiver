# DevOps inference on 2× NVIDIA T4

This folder contains a Kaggle runner for Qwen3-8B inference with a public EAGLE3 draft head and standard, lossless target verification. The target model verifies speculative tokens; the draft does not bypass target acceptance.

## Historical result

A previous local full run was reported as +68.7 against the contest kit's published baseline, with 75.3% quality, 0 reported request errors, and 10m38s startup. The reported scenario goodput was S1 90.50, S2 3.80, S3 6.60, and S4 86.50 good/min.

This is a historical local score report, not a confirmed leaderboard rank. The raw `run.json` and `quality.json` are unavailable, so the score cannot be independently recomputed. The exact EAGLE3 head revision used by that old run was not recorded. See [RESULTS.md](RESULTS.md) for the evidence limits and later run result.

## Configuration recorded from the notebook

- Target: `Qwen/Qwen3-8B`, FP16, tensor parallel size 2.
- Draft method: EAGLE3 with standard/lossless target verification, 3 speculative tokens.
- Target model revision: `b968826d9c46dd6066d109eabc6255188de91218`.
- Context: 8192; max sequences: 32; batched tokens: 4096.
- KV cache cap: 2.5 GiB per GPU.
- vLLM: 0.34.0 via the contest's baseline launcher.
- `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`; custom all-reduce disabled.

## Files

- `runner.py`: guarded one-process runner based on the saved configuration, with separately labeled diagnostic options. It is not the captured original run artifact and has not been run as part of this publication.
- `RESULTS.md`: historical score details and evidence limitations.

The public EAGLE3 head family is available at [RedHatAI/Qwen3-8B-speculator.eagle3](https://huggingface.co/RedHatAI/Qwen3-8B-speculator.eagle3). Because the historical revision was not captured, that link is provenance context, not a claim that the old run used a particular revision.

The contest's official evaluation uses clean Kaggle sessions, hidden prompts, and repeated runs. See the [contest kit](https://www.kaggle.com/datasets/gefghfhrgbnrtbrtbrt/devops-contest-inference-2xt4) for its scoring and evaluation procedure. A local public-workload score is not a guarantee of final leaderboard placement.
