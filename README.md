# CheetCode

**A social deduction game for coders. One imposter. One problem. Can you blend in?**

CheetCode combines social deduction with LeetCode-style problem solving. Players take turns editing one shared solution in a live code editor. One player, the **imposter**, never sees the problem. They have to work out what everyone is building from the code and the chat, and add code that is convincing enough not to get caught. When coding ends, everyone votes on who they think the imposter is.

---

## Table of Contents

- [How to Play](#how-to-play)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Deploying](#deploying)

---

## How to Play

1. **Create or join a room.** One player creates a room and gets a 6-character room code. Others join with that code and a username. A room holds **3–5 players**.
2. **Start the game.** The room creator (host) starts the game once at least 3 players have joined. One player is secretly chosen as the imposter, and a random problem is picked.
3. **Briefing (30s).** Crewmates read the problem. The imposter sees only that they are the imposter. The phase ends early when every player clicks Ready.
4. **Coding (5 min).** Players take **30-second turns** editing one shared Python solution. Only the current player can type; everyone else watches in real time. Players can:
   - **Run tests** against the problem's test cases and view the results in the console.
   - **Chat** in the chatroom to share clues or throw suspicion. Keep the clues subtle so the imposter can't use them.

   At the end of each turn, the code is saved as a **commit** and the editor passes to the next player.
5. **Coding ends** in one of two ways:
   - A player's test run passes **every** test case (*solved*).
   - The coding timer runs out (*timeout*).
6. **Voting (2 min).** Everyone reviews the commit history, sees who wrote which code, and votes for the player they think is the imposter. Voting ends early once all votes are in.
7. **Results.**
   - **Crewmates win** if the imposter received the most votes.
   - **The imposter wins** by surviving the vote.

---

## Features

- Real-time multiplayer over WebSockets
- Shared, turn-based [Monaco](https://microsoft.github.io/monaco-editor/) editor (the editor behind VS Code)
- Test runner that checks Python solutions against hidden test cases, on a separate service that never sees the expected outputs
- In-game chatroom with system announcements (turn changes, votes, disconnects)
- Commit history so players can review who wrote what during voting
- Server-driven timers for each phase
- Problems at Easy, Medium and Hard difficulty

---

## Tech Stack

| Layer    | Technology |
| -------- | ---------- |
| Frontend | React 19, TypeScript, Vite 7, Tailwind CSS 4, React Router 7, Monaco Editor (`@monaco-editor/react`), lucide-react |
| Backend  | Python 3.9+, `asyncio`, [`websockets`](https://websockets.readthedocs.io/), [Pydantic](https://docs.pydantic.dev/) for the message protocol |
| Runner   | A separate HTTP service (standard library only) that runs code in a `subprocess` with a time limit and OS resource limits, as an unprivileged user |
| Data     | JSON problem bank (`backend/data/problems.json`); all game state is held in memory |

---

## Project Structure

```
cheetcode/
├── backend/
│   ├── endpoints.txt          # Plain-text protocol reference (source of truth: cheetcode/protocol.py)
│   ├── cheetcode/
│   │   ├── __main__.py        # Entry point: `python -m cheetcode`
│   │   ├── config.py          # Settings (phase lengths, limits) from environment variables
│   │   ├── protocol.py        # Every WebSocket message, both directions (Pydantic models)
│   │   ├── server.py          # Connections: binds each socket to a player, dispatches messages
│   │   ├── rooms.py           # Rooms: members, host, per-room lock, the 1-second game clock
│   │   ├── problems.py        # Loads and validates the problem bank
│   │   ├── game/
│   │   │   ├── state.py       # Game rules as a pure state machine (no I/O)
│   │   │   ├── events.py      # What happened; returned by the game
│   │   │   └── views.py       # Events → per-player messages (hides the imposter and problem)
│   │   └── runner/
│   │       ├── runner.py      # Grades runs; LocalRunner (dev) and RemoteRunner (runner service)
│   │       ├── execute.py     # Runs a solution in a resource-limited subprocess
│   │       ├── harness.py     # Script that runs inside that subprocess
│   │       └── service.py     # The runner service: `python -m cheetcode.runner.service`
│   ├── runner/
│   │   └── Dockerfile         # Image for the runner service (only the runner package)
│   ├── data/
│   │   └── problems.json      # Problem bank + test cases
│   └── tests/                 # unit/ (rules, views, runner) and integration/ (real server)
└── frontend/
    ├── index.html
    ├── vite.config.ts
    ├── package.json
    └── src/
        ├── App.tsx            # Providers + routes
        ├── main.tsx
        ├── protocol/          # Message types generated from backend/cheetcode/protocol.py
        ├── net/               # GameSocket: one typed WebSocket connection
        ├── session/           # Reducer holding room + game state, player actions, route guard
        ├── lib/               # Formatting helpers
        ├── pages/
        │   ├── Welcome.tsx    # Landing page: create / join / how to play
        │   ├── Lobby.tsx      # Waiting room
        │   └── Game.tsx       # Renders the panel for the current phase
        ├── components/        # Panels (Briefing, Problem, Editor, Console, Commit,
        │                      # CodingOver, Results, Error), sidebars, cards, forms
        └── test/              # Test setup and a fake server for UI tests
```

---

## Getting Started

### Prerequisites

- **Python** 3.9+
- **Node.js** 20.19+ or 22.12+ (required by Vite 7) and npm

### 1. Clone the repository

```bash
git clone https://github.com/AVEDtek/CheetCode.git
cd CheetCode
```

### 2. Run the backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m cheetcode
# Running on ws://0.0.0.0:8765
```

Optional environment variables:

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `HOST`, `PORT` | `0.0.0.0`, `8765` | Where the server listens |
| `CHEETCODE_ALLOWED_ORIGINS` | any | Comma-separated browser origins allowed to connect, e.g. `https://cheetcode.example` |
| `CHEETCODE_BRIEFING_SECONDS`, `CHEETCODE_CODING_SECONDS`, `CHEETCODE_TURN_SECONDS`, `CHEETCODE_VOTING_SECONDS` | `30`, `300`, `30`, `120` | Phase lengths |
| `CHEETCODE_RUNNER_URL` | unset | The [runner service](#deploying) that runs player code, e.g. `https://cheetcode-runner.onrender.com`. Unset: code runs on this host (development only, see below) |
| `CHEETCODE_RUNNER_TOKEN` | unset | The runner service's shared token. Required when `CHEETCODE_RUNNER_URL` is set |
| `CHEETCODE_RUNNER_REQUEST_TIMEOUT_SECONDS` | `20` | How long to wait for the runner service before telling the player to try again |

Without `CHEETCODE_RUNNER_URL`, the backend runs submitted code itself, in a subprocess with CPU, memory, file and process limits and an empty environment. That code can still read the backend's files, including every problem's expected outputs in `data/problems.json`, so the backend logs a warning: use this for development and tests only. In production, [deploy the runner service](#deploying).

To run the tests and linter:

```bash
pip install -r requirements-dev.txt
ruff check .
pytest                    # ~25s; `pytest -m "not slow"` skips timer tests
```

### 3. Run the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints (http://localhost:5173). To try a game by yourself, open 3 or more browser tabs and join the same room with different usernames. Set `VITE_BACKEND_URL` (e.g. `wss://api.example`) if the backend isn't at `ws://localhost:8765`.

To run the tests and linter:

```bash
npm test
npm run lint
```

### Changing the protocol

Messages are defined once, in `backend/cheetcode/protocol.py`. After changing them, regenerate the frontend's types (CI fails if they're out of date):

```bash
cd backend && python scripts/export_schema.py ../frontend/src/protocol/schema.json
cd ../frontend && npm run gen:protocol
```

---

## Deploying

Production is two services. Player code never runs on the backend, which holds the problem bank:

- **Backend** (`python -m cheetcode`): the game server. It sends each test run's code, function name and test *inputs* to the runner service, and grades the outputs it gets back against the expected outputs, which never leave the backend.
- **Runner service** (`python -m cheetcode.runner.service`, built from `backend/runner/Dockerfile`): runs code and returns raw outputs. It holds no problems and no secrets other than its token. Its image contains only the `cheetcode/runner` package.

The runner's URL is public, so every `POST /run` must carry `Authorization: Bearer <token>`. In the container the service runs as root and starts each run as the unprivileged `sandbox` user, with an empty environment, so player code can't read the token from the service's environment. `sandbox` can only write to its own job directory, which is deleted after the run: when it starts, the service removes other users' write access to `/tmp`, `/var/tmp`, `/dev/shm`, `/run/lock` and `/dev/mqueue`, because Render mounts some of these at runtime, writable by everyone. If Render adds another such directory, add it to `SHARED_WRITABLE_DIRS` in `cheetcode/runner/service.py`.

The one exception is `/opt/render-ssh`, which Render mounts writable by everyone and needs to stay that way: locking it makes deploys fail with "no open ports detected" even though the service is listening. Player code can leave small files there (at most 1 MiB each, written during its time limit). It can't reach the token or any expected outputs through it.

### Runner service on Render

1. Generate a token: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
2. Create a **Web Service** from this repository with **Docker** as the runtime. Set **Root Directory** to `backend`, **Dockerfile Path** to `runner/Dockerfile` and **Docker Build Context Directory** to `.` (the image needs `backend/cheetcode/runner/`).
3. Set the health check path to `/healthz`.
4. Add the environment variable `CHEETCODE_RUNNER_TOKEN` (set it in the dashboard, not in a secret file: secret files may be readable by player code).

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `CHEETCODE_RUNNER_TOKEN` | — | Required, at least 16 characters. Must match the backend's |
| `CHEETCODE_RUNNER_USER` | `sandbox` in the image | User that player code runs as (the service must be root to switch to it). Unset runs code as the service's own user, which can read the token: development only |
| `CHEETCODE_RUNNER_CONCURRENCY` | `2` | Runs at once. Each may use up to 512 MiB, so keep this low on small instances |
| `CHEETCODE_RUNNER_MAX_TIMEOUT_SECONDS` | `10` | Upper limit on the time limit a request can ask for |
| `HOST`, `PORT` | `0.0.0.0`, `10000` in the image | Where the service listens (Render sets `PORT`) |

When every slot is busy for 10 seconds, the service answers `503` and the player sees "The test runner is busy".

### Backend

Set `CHEETCODE_RUNNER_URL` to the runner's `https://` URL and `CHEETCODE_RUNNER_TOKEN` to the same token. The backend refuses to start if the URL is set without the token. Set the backend's health check path to `/healthz`: it answers `200` over plain HTTP. Any other plain HTTP request is rejected (`426` or `400` in the logs), because the backend only speaks WebSocket.

Free Render services sleep after 15 minutes without traffic and take up to a minute to wake. The backend pings the runner's `/healthz` (at most once a minute) when a room is created and when a game starts, so the runner is usually awake before coding begins. If a run still times out, or the runner is down or busy, the player gets an error in the console telling them to try again; the game, its timers and other players aren't affected.

To try the runner service locally:

```bash
cd backend
docker build -f runner/Dockerfile -t cheetcode-runner .
docker run --rm -p 10000:10000 -e CHEETCODE_RUNNER_TOKEN=dev-token-0123456789 cheetcode-runner

# in another terminal
CHEETCODE_RUNNER_URL=http://127.0.0.1:10000 CHEETCODE_RUNNER_TOKEN=dev-token-0123456789 python -m cheetcode
```
