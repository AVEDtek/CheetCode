# Architecture

For what the game is and how it plays, see [PRODUCT.md](PRODUCT.md). For the messages exchanged between components, see [API.md](API.md).

## Overview

```mermaid
flowchart LR
    subgraph Browser["Browser (one per player)"]
        UI["Pages & components"]
        Session["Session state"]
        Socket["WebSocket client"]
        UI -- actions --> Socket
        Socket -- server messages --> Session
        Session -- renders --> UI
    end

    subgraph Server["Game server"]
        Conn["Connections<br/>(player identity)"]
        Rooms["Rooms<br/>(membership, lock, 1s clock)"]
        Rules["Game rules<br/>(pure state machine)"]
        Views["Per-player views<br/>(hides secrets)"]
        Grader["Grader"]
        Bank[("Problem bank<br/>+ expected outputs")]
        Conn --> Rooms
        Rooms -- commands & ticks --> Rules
        Rules -- events --> Views
        Views -- filtered messages --> Conn
        Bank --> Rules
        Rooms -- test run --> Grader
        Bank --> Grader
    end

    subgraph Runner["Runner service"]
        API["HTTP API"]
        Sandbox["Sandboxed subprocess<br/>(unprivileged user, resource limits)"]
        API --> Sandbox
    end

    Socket <-- "WebSocket (JSON)" --> Conn
    Grader -- "code + inputs" --> API
    API -. "raw outputs" .-> Grader
```

CheetCode has three deployable parts:

- **Frontend**: a single-page app. It renders whatever state the server sends and passes player actions to the server. It has no game logic of its own.
- **Game server**: owns all game state, in memory, with no database. It manages rooms, enforces the rules, runs the phase timers, and decides what each player is allowed to see. It also grades test runs against the expected outputs.
- **Runner service**: runs untrusted player code with limits on time and resources, under an unprivileged user. It receives code and test inputs and returns raw outputs. It never sees the expected outputs or the problem bank.

## Design principles

- **The server is authoritative.** Clients send intents and the server decides the result. A player's identity is bound to their connection, not taken from message contents.
- **Secrets are filtered per player.** The imposter's identity, the problem statement and the test cases reach only the players allowed to see them. This filtering happens in one place on the server.
- **Game rules are pure.** The rules are a state machine with no networking or timing inside it. The room layer around it handles locking, the per-second clock and message delivery.
- **Untrusted code runs elsewhere.** In production, player code never runs on the host that holds the problem bank. Without a configured runner service, the game server runs code locally. That mode is for development only.
- **The protocol has one definition.** Messages are defined once on the backend. The frontend's types are generated from that definition, and CI rejects any drift.

## Tech stack

| Part | Technology |
| ---- | ---------- |
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router, Monaco Editor |
| Game server | Python, asyncio, `websockets`, Pydantic |
| Runner service | Python standard library only, packaged as a Docker image |
| Testing | pytest and ruff (backend); Vitest, Testing Library and ESLint (frontend) |
| CI | GitHub Actions |

## Repository layout

```
cheetcode/
├── docs/                  Project documentation
├── backend/
│   ├── cheetcode/         Game server package
│   │   ├── game/          Game rules and per-player views
│   │   └── runner/        Code execution, grading and the runner service
│   ├── data/              Problem bank and test cases
│   ├── runner/            Runner service Docker image
│   ├── scripts/           Protocol schema export
│   └── tests/             Unit and integration tests
├── frontend/
│   └── src/
│       ├── pages/         Home, lobby and game screens
│       ├── components/    UI panels and widgets
│       ├── session/       Client-side room and game state
│       ├── net/           WebSocket connection
│       └── protocol/      Message types generated from the backend
└── .github/workflows/     CI
```
