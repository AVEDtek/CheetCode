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
- Server-side test runner that checks Python solutions against hidden test cases
- In-game chatroom with system announcements (turn changes, votes, disconnects)
- Commit history so players can review who wrote what during voting
- Server-driven timers for each phase
- Problems at Easy, Medium and Hard difficulty

---

## Tech Stack

| Layer    | Technology |
| -------- | ---------- |
| Frontend | React 19, TypeScript, Vite 7, Tailwind CSS 4, React Router 7, Monaco Editor (`@monaco-editor/react`), lucide-react |
| Backend  | Python 3, `asyncio`, [`websockets`](https://websockets.readthedocs.io/) |
| Runner   | Python `subprocess` with a per-run time limit |
| Data     | JSON problem bank (`backend/data/problems.json`); all game state is held in memory |

---

## Project Structure

```
cheetcode/
├── backend/
│   ├── server.py              # WebSocket server entry point & message handlers
│   ├── endpoints.txt          # Plain-text protocol reference
│   ├── requirements.txt
│   ├── data/
│   │   └── problems.json      # Problem bank + test cases
│   ├── managers/
│   │   ├── roomManager.py     # Creates/looks up/removes rooms, generates room codes
│   │   ├── timeManager.py     # Briefing / coding / turn / voting countdowns
│   │   └── testRunner.py      # Runs submitted code against test cases in a subprocess
│   └── models/
│       ├── room.py            # Room: players, broadcast, game creation, phase durations
│       ├── game.py            # Game state machine, turns, commits, chat, votes
│       └── player.py          # Player: id, role, votes, ready flag, socket
└── frontend/
    ├── index.html
    ├── vite.config.ts
    ├── package.json
    └── src/
        ├── App.tsx            # Routes + context providers
        ├── main.tsx
        ├── contexts/
        │   ├── SocketContext.tsx  # WebSocket connection, send(), onMessage() pub/sub
        │   ├── RoomContext.tsx    # Room code, username, lobby player list
        │   └── GameContext.tsx    # All in-game state, driven by server messages
        ├── pages/
        │   ├── Welcome.tsx    # Landing page: create / join / how to play
        │   ├── Lobby.tsx      # Waiting room
        │   └── Game.tsx       # Renders the panel for the current phase
        └── components/        # Panels (Briefing, Problem, Editor, Console, Commit,
                               # CodingOver, Results, Error), sidebars, cards, forms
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
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

python -m backend.server
# Running on ws://0.0.0.0:8765
```

### 3. Run the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints (http://localhost:5173). To try a game by yourself, open 3 or more browser tabs and join the same room with different usernames.
