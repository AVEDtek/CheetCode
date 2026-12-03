# API

CheetCode exposes two interfaces:

- [**Game WebSocket**](#game-websocket): between the browser and the game server.
- [**Runner HTTP API**](#runner-http-api): between the game server and the runner service.

The game WebSocket messages are defined in `backend/cheetcode/protocol.py`, and that file is authoritative. If this document disagrees with it, the code wins.

---

## Game WebSocket

The server listens on `ws://<host>:8765` by default. Every message is a JSON object with a `type` field. Field names are camelCase, except inside `Commit`.

### Connection rules

- **Identity.** Creating or joining a room binds the connection to that player. Later requests act as that player, and any `playerId` or `roomId` they carry is ignored.
- **One room per connection.** Creating or joining another room leaves the current one.
- **Leaving.** Closing the socket is the same as sending `leave-room`.

### Errors

A request that is malformed or not allowed gets an `error` message:

| Field | Type |
| ----- | ---- |
| `code` | string |
| `message` | string, readable by a person |

| Code | Meaning |
| ---- | ------- |
| `invalid-json`, `invalid-message`, `missing-type`, `unknown-type` | The message could not be parsed or validated |
| `invalid-username` | The username is empty, longer than 20 characters, or reserved (`System`) |
| `not-in-room`, `not-in-game`, `no-game` | The request needs a room or a game the player isn't in |
| `not-host` | Only the host can start the game |
| `already-started` | The game has already started |
| `wrong-phase` | The request isn't allowed in the current phase |
| `not-your-turn` | Only the current player can edit code or run tests |
| `tests-running` | A test run is already in progress in this room |
| `unknown-player`, `invalid-vote`, `already-voted` | The vote is invalid |

### Client → server

| Type | Fields | Allowed | Responses |
| ---- | ------ | ------- | --------- |
| `create-room` | `playerId` (the username) | Any time | `room-created` |
| `join-room` | `roomId` (case-insensitive), `playerId` | Room exists, has space, game not started, username free | `room-joined` to the joiner, `room-players-update` to everyone; or `unable-to-join` |
| `leave-room` | none | In a room | `room-players-update` to the remaining players, plus game updates if a game is in progress |
| `start-game` | none | Host, enough players | `game-started` |
| `set-ready` | none | Briefing | `player-ready`; `briefing-over` once everyone is ready |
| `new-code` | `code` (up to 20,000 characters) | Coding, current player | `new-code` to every other player |
| `run-test-cycle` | none | Coding, current player, one run per room at a time | `test-results` to the requester; or `coding-over` to everyone if every test passes |
| `send-message` | `message` (1–500 characters), `timestamp` (display string) | In a game | `chat-update` |
| `cast-vote` | `votedId` | Voting, once, not for yourself | `vote-casted`; `voting-over` once everyone has voted |

### Server → client

| Type | Fields | Sent when |
| ---- | ------ | --------- |
| `room-created` | `roomId`, `playerId`, `minPlayers`, `maxPlayers` | The player created a room |
| `room-joined` | `roomId`, `playerId`, `playerList`, `minPlayers`, `maxPlayers` | The player joined a room |
| `unable-to-join` | `errorMessage` | A join was refused |
| `room-players-update` | `playerList` (the first entry is the host) | Room membership changed |
| `game-started` | `playerList` (turn order), `imposterId`?, `chat`, `problem`, `testCycle`, `turnSeconds`, `votingSeconds` | The game started. Each player gets their own version (see below) |
| `briefing-time-left` | `briefingTimeLeft` | Every second during briefing |
| `player-ready` | `readyCount` | A player marked themselves ready |
| `briefing-over` | none | Briefing ended |
| `coding-time-left` | `codingTimeLeft`, `turnTimeLeft` | Every second during coding |
| `new-code` | `code` | The current player edited the code |
| `next-turn` | `currentPlayer`, `code`, `chat` | A turn ended and the code was committed |
| `test-results` | `error`, `timeLimitExceeded`, `outputList`, `passedList` | The requester's test run finished without solving the problem |
| `chat-update` | `chat` | A chat message was sent |
| `coding-over` | `reason` (`solved` or `timeout`), `solvedBy`?, `commits`, `votes`, `chat` | Coding ended |
| `vote-casted` | `voteList` (player → vote count), `chat` | A vote was cast |
| `voting-time-left` | `votingTimeLeft` | Every second during voting |
| `voting-over` | `voted`, `votedCorrectly`, `imposterId` | Voting ended |
| `game-players-update` | `playerList`, `currentPlayer`, `chat` | A player left during a game that continues |
| `imposter-disconnected` | none | The imposter left, so the game is cancelled |
| `not-enough-players` | none | Too few players remain, so the game is cancelled |
| `error` | `code`, `message` | See [Errors](#errors) |

Fields marked `?` are left out when they have no value. `chat` is always the room's full chat history.

**What each player sees in `game-started`:**

| Field | Crewmate | Imposter |
| ----- | -------- | -------- |
| `imposterId` | absent | their own id |
| `problem` | `ProblemView` | `ImposterBrief` |
| `testCycle` | the problem's test cases | `[]` |

### Shared types

| Type | Fields |
| ---- | ------ |
| `ChatMessage` | `sender` (`System` for announcements), `message`, `timestamp` (a string from players, epoch seconds from the system) |
| `Commit` | `player_id` (`System` for the starter code), `code` |
| `ProblemView` | `id`, `title`, `difficulty`, `description`, `examples`, `constraints`, `topics`, `code` (starter code) |
| `ImposterBrief` | `topics`, `code` (starter code) |
| `TestCase` | `input` (argument name → value), `expected` |

---

## Runner HTTP API

The game server calls the runner service when `CHEETCODE_RUNNER_URL` is set. Requests and responses are JSON.

### `POST /run`

Runs code against test inputs and returns the raw outputs. The game server does the grading.

Requires the header `Authorization: Bearer <CHEETCODE_RUNNER_TOKEN>`.

Request:

| Field | Type |
| ----- | ---- |
| `code` | string: the Python source |
| `entrypoint` | string: the name of the function to call |
| `inputs` | list of objects: keyword arguments for each test |
| `timeout` | number of seconds, capped by the service |

`200` response:

| Field | Type |
| ----- | ---- |
| `results` | one `{ "output": any, "error": string \| null }` per input; empty if the run failed as a whole |
| `error` | string or null: why the whole run failed (for example a syntax error) |
| `time_limit_exceeded` | boolean |

Errors return `{ "message": string }` with one of these statuses: `400` invalid job, `401` bad token, `411` missing `Content-Length`, `413` body too large, `503` busy (try again).

### `GET /healthz`

Returns `200 {"status": "ok"}` and needs no token. Hosting platforms use it as a health check, and the game server calls it to wake the service before tests are run.
