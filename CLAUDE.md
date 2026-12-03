# CLAUDE.md

CheetCode is a multiplayer social deduction game where players code together. The backend is Python and the frontend is React; they talk over WebSockets.

Read these before making non-trivial changes:
- `docs/PRODUCT.md`: the game rules and phases
- `docs/ARCHITECTURE.md`: the components, design principles and repo layout
- `docs/API.md`: the WebSocket messages and the runner HTTP API

## Commands

Backend (run from `backend/`, inside a venv with `requirements-dev.txt` installed):

```bash
python -m cheetcode                    # game server on ws://localhost:8765
ruff check .                           # lint
pytest                                 # all tests (~25s)
pytest -m "not slow"                   # skip timer and timeout tests
pytest tests/unit/test_game_state.py   # a single file
```

Frontend (run from `frontend/`):

```bash
npm run dev      # http://localhost:5173
npm run lint
npm test         # vitest
npm run build    # type-check and build
```

CI (`.github/workflows/ci.yml`) runs all of the above on Python 3.9 and 3.12 and on Node 22.

## Rules

- **Protocol changes take two steps.** Edit `backend/cheetcode/protocol.py`, then regenerate the frontend types. Never hand-edit `frontend/src/protocol/messages.ts` or `schema.json`; CI fails if they are out of date.
  ```bash
  cd backend && python scripts/export_schema.py ../frontend/src/protocol/schema.json
  cd ../frontend && npm run gen:protocol
  ```
  Then update `docs/API.md`.
- **Keep `game/state.py` pure.** No asyncio, sockets, sleeping or wall-clock reads in it. Time advances only through `tick()`, and every action returns events. Locking, timing and sending belong in `rooms.py`.
- **Only `game/views.py` turns events into outbound messages.** It is the one place that hides the imposter's identity, the problem and the test cases from players who shouldn't see them. Any new event or message must go through it, and must be checked for what the imposter receives.
- **Player identity comes from the connection**, never from message fields.
- **Expected outputs never leave the game server.** The runner service gets only code and inputs, and grading happens in `runner/runner.py`.
- **The runner image ships only `runner/execute.py`, `runner/harness.py` and `runner/service.py`** (see `backend/runner/Dockerfile`). Those three files must stay standard-library only and must not import anything else from `cheetcode`.
- **Code must run on Python 3.9.** Use `Optional`/`Union` rather than `X | Y`, and don't use `match`. Ruff targets py39.
- The game server holds all state in memory and has no database.

## Testing

- Backend unit tests (`tests/unit/`) exercise the rules, views, protocol and runner directly. Integration tests (`tests/integration/`) start a real server process and talk to it over WebSockets. Shared helpers are in `tests/support/`.
- Mark tests that take seconds as `@pytest.mark.slow`. `xfail_strict` is on, so a known-issue test that starts passing fails the run until its `xfail` marker is removed.
- Frontend tests render the app against a fake server (`src/test/fakeServer.ts`). Session logic is a pure reducer (`src/session/sessionReducer.ts`) and is tested directly.
