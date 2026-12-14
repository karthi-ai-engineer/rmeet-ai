# teams_sim/: the simulated Teams

A stand-in for Microsoft Teams and the Microsoft cloud, used for development until Max runs on a real tenant. Max
cannot tell the difference: it talks to the same Bot Framework, Graph and calling contracts it would use for real.
`python run.py start` builds the screens if needed and opens them at http://localhost:5100.

| Path | What |
|---|---|
| `server.py` | The simulator server (port 5100): the screens, a small API for them, live updates |
| `cloud/bot_connector.py` | The fake Microsoft bot service (real Bot Framework contract) |
| `cloud/graph.py`, `cloud/outlook.py`, `cloud/notify.py` | The fake Microsoft Graph: teams, channels, chats, files, calendars, mail, change notifications |
| `cloud/calls.py` | Teams calls: stands in for the call servers and the audio connection |
| `cloud/store.py`, `cloud/world.py` | The simulator's data (SQLite) and the loader for the sample company in `world/` |
| `cloud/clock.py` | The simulator's clock with "time travel" (simulator only) |
| `web/` | The Teams screens: React + Fluent UI, built with Vite (`web/src/`) |

`web/src/` also holds a few design showcases used to pick looks (`*Lab.tsx`, `CardsGallery.tsx`, `MeetingDemo.tsx`,
`standalone.tsx`); they are not part of the Teams screens.

Folder rule (checked by `tests/unit/test_boundaries.py`): `teams_sim/` never imports `max/`.
