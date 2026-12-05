# Historical result record

The following numbers were reported from a prior full local public-harness run:

| Measure | Reported value |
|---|---:|
| Public-harness score | +68.7 |
| Quality | 75.3% |
| Errors | 0% |
| Startup | 10m 38s |
| S1 good/min | 90.50 |
| S2 good/min | 3.80 |
| S3 good/min | 6.60 |
| S4 good/min | 86.50 |

## Evidence status

The underlying `run.json` and `quality.json` were not retained, so the score cannot be recalculated from raw requests. The notebook backup records the launch settings but the EAGLE3 download did not pin a revision; the exact head commit behind this run is unknown.

The reported +68.7 is therefore a historical local result, not a verified final leaderboard result. The challenge kit describes final scoring as hidden-prompt runs across three Kaggle sessions, with a baseline from each same session.

A later full run used EAGLE3 width 5 and a larger batch-token budget and scored +17.6. It is not the same configuration or result.

For future runs, retain the full run JSON, quality JSON, scorer output, model/head revisions, and startup command alongside each result.
