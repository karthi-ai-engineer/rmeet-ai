# tests/

| Where | What | How to run | Cost |
|---|---|---|---|
| `unit/` | Fast offline tests with a fake AI | `python run.py test` (4 processes, low priority) | Free, no keys |
| `e2e/` | End to end: starts its own simulator + Max on free ports, drives the screens in a browser (Playwright) | `python run.py e2e` | Free (scripted fake AI) |
| `*_quality.py`, `quality_round.py` | Quality rounds with the **real** AI model: answers, behaviour, memory, plans, email, meetings, briefs, search | `python run.py quality` (full round) or `python run.py <name>-quality` | Small AI cost, capped by the test budget in `limits.toml` |
| `judge_marks.yaml` | Human marks used to check the AI judge of the quality rounds | — | — |
| `sandbox.py`, `world_copy.py`, `quality_env.py` | Helpers: where tests may write (never the live `data/`), a ready-made copy of the sample company, settings for the quality rounds | — | — |

Every quality test runs against whichever model is set in `.env`, so a new model can be measured the same way.
