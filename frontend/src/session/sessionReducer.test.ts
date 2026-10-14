import { describe, expect, it } from "vitest";

import type { ServerMessage } from "../protocol/messages.ts";
import { crewmateStart, imposterStart, PROBLEM, roomCreated, roomJoined } from "../test/messages.ts";
import {
    initialSession,
    isImposter,
    isProblemView,
    routeFor,
    sessionReducer,
    type SessionAction,
    type SessionState,
} from "./sessionReducer.ts";

function run(...actions: SessionAction[]): SessionState {
    return actions.reduce(sessionReducer, initialSession);
}

function inGame(...actions: SessionAction[]): SessionState {
    return run(roomJoined("bob", ["alice", "bob", "carol"]), crewmateStart(), ...actions);
}

const chat = [{ sender: "bob", message: "hi", timestamp: "10:42 AM" }];

describe("room membership", () => {
    it("creating a room makes you its only player", () => {
        const state = run(roomCreated("alice", "XYZ789"));
        expect(state).toMatchObject({ roomId: "XYZ789", username: "alice", players: ["alice"], game: null });
    });

    it("joining a room takes its player list and limits", () => {
        const state = run({ ...roomJoined("bob", ["alice", "bob"]), minPlayers: 4, maxPlayers: 6 });
        expect(state).toMatchObject({ username: "bob", players: ["alice", "bob"], minPlayers: 4, maxPlayers: 6 });
    });

    it("tracks the room's players", () => {
        const state = run(roomCreated(), { type: "room-players-update", playerList: ["alice", "bob"] });
        expect(state.players).toEqual(["alice", "bob"]);
    });

    it("leaving resets everything", () => {
        expect(run(roomCreated(), crewmateStart(), { type: "local/left" })).toEqual(initialSession);
    });

    it("ignores game messages outside a game and a game start outside a room", () => {
        expect(run({ type: "briefing-over" })).toBe(initialSession);
        expect(run(crewmateStart())).toBe(initialSession);
    });
});

describe("game start", () => {
    it("starts in briefing with the first player's turn and the starter code", () => {
        const { game } = inGame();
        expect(game).toMatchObject({
            phase: "briefing",
            players: ["alice", "bob", "carol"],
            currentPlayer: "alice",
            imposter: "",
            code: PROBLEM.code,
            testCycle: crewmateStart().testCycle,
            turnSeconds: 30,
            votingSeconds: 120,
        });
    });

    it("tells only the imposter their role", () => {
        const crewmate = inGame();
        const imposter = run(roomJoined("bob", ["alice", "bob", "carol"]), imposterStart("bob"));
        expect(isImposter(crewmate)).toBe(false);
        expect(isImposter(imposter)).toBe(true);
        expect(isProblemView(imposter.game!.problem)).toBe(false);
        expect(imposter.game!.testCycle).toEqual([]);
    });
});

describe("game progress", () => {
    it("tracks timers and readiness", () => {
        const { game } = inGame(
            { type: "briefing-time-left", briefingTimeLeft: 12 },
            { type: "player-ready", readyCount: 2 },
            { type: "briefing-over" },
            { type: "coding-time-left", codingTimeLeft: 250, turnTimeLeft: 10 },
            { type: "voting-time-left", votingTimeLeft: 99 },
        );
        expect(game).toMatchObject({
            briefingTime: 12, readyCount: 2, phase: "coding", codingTime: 250, turnTime: 10, votingTime: 99,
        });
    });

    it("applies local edits and edits from the current player", () => {
        expect(inGame({ type: "local/code-edited", code: "mine" }).game!.code).toBe("mine");
        expect(inGame({ type: "new-code", code: "theirs" }).game!.code).toBe("theirs");
    });

    it("keeps the latest test results until the turn passes", () => {
        const results: ServerMessage = {
            type: "test-results", error: false, timeLimitExceeded: false,
            outputList: [null, null], passedList: [false, false],
        };
        const tested = inGame(results);
        expect(tested.game!.testResults).toEqual(results);

        const next = sessionReducer(tested, { type: "next-turn", currentPlayer: "bob", code: "x", chat });
        expect(next.game).toMatchObject({ currentPlayer: "bob", code: "x", chat, testResults: null });
    });

    it("ends coding into voting", () => {
        const commits = [{ player_id: "System", code: "" }, { player_id: "alice", code: "x" }];
        const { game } = inGame({
            type: "coding-over", reason: "solved", solvedBy: "alice", commits,
            votes: { alice: 0, bob: 0, carol: 0 }, chat,
        });
        expect(game).toMatchObject({
            phase: "voting", commits, votes: { alice: 0, bob: 0, carol: 0 }, chat,
            codingOver: { reason: "solved", solvedBy: "alice" },
        });
    });

    it("records a timeout without a solver", () => {
        const { game } = inGame({
            type: "coding-over", reason: "timeout", commits: [], votes: {}, chat,
        });
        expect(game!.codingOver).toEqual({ reason: "timeout", solvedBy: "" });
    });

    it("tracks votes and reveals the imposter when voting ends", () => {
        const state = inGame(
            { type: "vote-casted", voteList: { alice: 1 }, chat },
            { type: "voting-over", voted: ["alice"], votedCorrectly: true, imposterId: "alice" },
        );
        expect(state.game).toMatchObject({
            phase: "results", votes: { alice: 1 }, voted: ["alice"], votedCorrectly: true, imposter: "alice",
        });
        expect(isImposter(state)).toBe(false);
    });

    it("follows players leaving mid-game", () => {
        const { game } = inGame({
            type: "game-players-update", playerList: ["alice", "carol"], currentPlayer: "carol", chat,
        });
        expect(game).toMatchObject({ players: ["alice", "carol"], currentPlayer: "carol", chat });
    });

    it.each([
        ["imposter-disconnected", "The imposter has disconnected. The game cannot continue."],
        ["not-enough-players", "Not enough players. The game cannot continue."],
    ] as const)("%s aborts with a message", (type, message) => {
        expect(inGame({ type }).game!.abortMessage).toBe(message);
    });

    it("leaves state alone for errors and join rejections", () => {
        const state = inGame();
        expect(sessionReducer(state, { type: "error", code: "x", message: "y" })).toBe(state);
        expect(sessionReducer(state, { type: "unable-to-join", errorMessage: "z" })).toBe(state);
    });
});

describe("routeFor", () => {
    it("sends you home, to the lobby or to the game", () => {
        expect(routeFor(initialSession)).toBe("/");
        expect(routeFor(run(roomCreated()))).toBe("/Lobby");
        expect(routeFor(inGame())).toBe("/Game");
        expect(routeFor(inGame({ type: "local/left" }))).toBe("/");
    });
});
