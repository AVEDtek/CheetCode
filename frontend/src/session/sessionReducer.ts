/**
 * Everything the client knows about its room and game, as a pure function of the
 * server messages it has received (plus two local actions).
 */
import type {
    ChatMessage,
    Commit,
    GameStarted,
    ImposterBrief,
    ProblemView,
    ServerMessage,
    TestCase,
    TestResults,
} from "../protocol/messages.ts";

export type Phase = "briefing" | "coding" | "voting" | "results";

export type GameState = {
    phase: Phase;
    players: string[]; // turn order
    currentPlayer: string;
    imposter: string; // "" until known: crewmates learn it when voting ends
    problem: ProblemView | ImposterBrief;
    testCycle: TestCase[]; // empty for the imposter
    turnSeconds: number;
    votingSeconds: number;
    code: string;
    chat: ChatMessage[];
    readyCount: number;
    briefingTime: number;
    codingTime: number;
    turnTime: number;
    votingTime: number;
    testResults: TestResults | null; // the latest run during this player's turn
    codingOver: { reason: "solved" | "timeout"; solvedBy: string } | null;
    commits: Commit[];
    votes: Record<string, number>;
    voted: string[];
    votedCorrectly: boolean;
    abortMessage: string; // non-empty if the game ended early
};

export type SessionState = {
    roomId: string; // "" when not in a room
    username: string;
    players: string[]; // everyone in the room; the first is host
    minPlayers: number;
    maxPlayers: number;
    game: GameState | null;
};

export type LocalAction =
    | { type: "local/left" }
    | { type: "local/code-edited"; code: string };

export type SessionAction = ServerMessage | LocalAction;

export const initialSession: SessionState = {
    roomId: "",
    username: "",
    players: [],
    minPlayers: 3,
    maxPlayers: 5,
    game: null,
};

const ABORT_MESSAGES = {
    "imposter-disconnected": "The imposter has disconnected. The game cannot continue.",
    "not-enough-players": "Not enough players. The game cannot continue.",
} as const;

export function sessionReducer(state: SessionState, action: SessionAction): SessionState {
    switch (action.type) {
        case "local/left":
            return initialSession;
        case "room-created":
            return {
                ...initialSession,
                roomId: action.roomId,
                username: action.playerId,
                players: [action.playerId],
                minPlayers: action.minPlayers,
                maxPlayers: action.maxPlayers,
            };
        case "room-joined":
            return {
                ...initialSession,
                roomId: action.roomId,
                username: action.playerId,
                players: action.playerList,
                minPlayers: action.minPlayers,
                maxPlayers: action.maxPlayers,
            };
        case "room-players-update":
            return { ...state, players: action.playerList };
        case "game-started":
            return state.roomId ? { ...state, game: newGame(action) } : state;
        default: {
            if (!state.game) return state;
            const game = gameReducer(state.game, action);
            return game === state.game ? state : { ...state, game };
        }
    }
}

function gameReducer(game: GameState, action: SessionAction): GameState {
    switch (action.type) {
        case "local/code-edited":
        case "new-code":
            return { ...game, code: action.code };
        case "briefing-time-left":
            return { ...game, briefingTime: action.briefingTimeLeft };
        case "player-ready":
            return { ...game, readyCount: action.readyCount };
        case "briefing-over":
            return { ...game, phase: "coding" };
        case "coding-time-left":
            return { ...game, codingTime: action.codingTimeLeft, turnTime: action.turnTimeLeft };
        case "next-turn":
            return {
                ...game,
                currentPlayer: action.currentPlayer,
                code: action.code,
                chat: action.chat,
                testResults: null,
            };
        case "chat-update":
            return { ...game, chat: action.chat };
        case "test-results":
            return { ...game, testResults: action };
        case "coding-over":
            return {
                ...game,
                phase: "voting",
                commits: action.commits,
                votes: action.votes,
                chat: action.chat,
                codingOver: { reason: action.reason, solvedBy: action.solvedBy ?? "" },
                testResults: null,
            };
        case "vote-casted":
            return { ...game, votes: action.voteList, chat: action.chat };
        case "voting-time-left":
            return { ...game, votingTime: action.votingTimeLeft };
        case "voting-over":
            return {
                ...game,
                phase: "results",
                voted: action.voted,
                votedCorrectly: action.votedCorrectly,
                imposter: action.imposterId,
            };
        case "game-players-update":
            return {
                ...game,
                players: action.playerList,
                currentPlayer: action.currentPlayer,
                chat: action.chat,
            };
        case "imposter-disconnected":
        case "not-enough-players":
            return { ...game, abortMessage: ABORT_MESSAGES[action.type] };
        default:
            return game;
    }
}

function newGame(message: GameStarted): GameState {
    return {
        phase: "briefing",
        players: message.playerList,
        currentPlayer: message.playerList[0] ?? "",
        imposter: message.imposterId ?? "",
        problem: message.problem,
        testCycle: message.testCycle,
        turnSeconds: message.turnSeconds,
        votingSeconds: message.votingSeconds,
        code: message.problem.code,
        chat: message.chat,
        readyCount: 0,
        briefingTime: 0,
        codingTime: 0,
        turnTime: 0,
        votingTime: 0,
        testResults: null,
        codingOver: null,
        commits: [],
        votes: {},
        voted: [],
        votedCorrectly: false,
        abortMessage: "",
    };
}

// --- Selectors

export type AppRoute = "/" | "/Lobby" | "/Game";

/** The page the session belongs on. */
export function routeFor(state: SessionState): AppRoute {
    if (!state.roomId) return "/";
    return state.game ? "/Game" : "/Lobby";
}

export function isImposter(state: SessionState): boolean {
    return state.game !== null && state.game.imposter === state.username;
}

export function isProblemView(problem: ProblemView | ImposterBrief): problem is ProblemView {
    return "title" in problem;
}
