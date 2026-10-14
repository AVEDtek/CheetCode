/**
 * Player flows through the real UI, against a fake server that plays the backend's part.
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import App from "./App.tsx";
import { createFakeServer } from "./test/fakeServer.ts";
import { crewmateStart, imposterStart, PROBLEM, roomCreated, roomJoined } from "./test/messages.ts";

const PLAYERS = ["alice", "bob", "carol"];

function renderApp(path = "/") {
    const server = createFakeServer();
    render(
        <MemoryRouter initialEntries={[path]}>
            <App socket={server.socket} />
        </MemoryRouter>,
    );
    server.open();
    return { server, user: userEvent.setup() };
}

/** Puts `username` in a lobby of PLAYERS (alice hosts). */
function renderLobby(username = "alice") {
    const app = renderApp();
    app.server.push(roomJoined(username, PLAYERS));
    return app;
}

function renderGame(username: string, start = crewmateStart(PLAYERS)) {
    const app = renderLobby(username);
    app.server.push(start);
    return app;
}

function inCoding(username: string, start = crewmateStart(PLAYERS)) {
    const app = renderGame(username, start);
    app.server.push({ type: "briefing-over" });
    return app;
}

describe("welcome", () => {
    it("creating a room sends the username and opens the lobby", async () => {
        const { server, user } = renderApp();

        await user.click(screen.getByRole("button", { name: "Create Room" }));
        await user.type(screen.getByLabelText("Username"), "alice");
        await user.click(screen.getAllByRole("button", { name: "Create Room" }).at(-1)!);

        expect(server.lastReceived()).toEqual({ type: "create-room", playerId: "alice" });
        server.push(roomCreated("alice", "QWE123"));
        expect(await screen.findByText("QWE123")).toBeInTheDocument();
        expect(screen.getByText("Need at least 3 players")).toBeInTheDocument();
    });

    it("shows why creating a room failed", async () => {
        const { server, user } = renderApp();
        await user.click(screen.getByRole("button", { name: "Create Room" }));

        server.push({ type: "error", code: "invalid-username", message: "The username 'System' is reserved" });

        expect(await screen.findByText("The username 'System' is reserved")).toBeInTheDocument();
    });

    it("joining sends the room code and shows rejections", async () => {
        const { server, user } = renderApp();

        await user.click(screen.getByRole("button", { name: "Join Room" }));
        await user.type(screen.getByLabelText("Username"), "bob");
        await user.type(screen.getByLabelText("Room Code"), "abc123");
        await user.click(screen.getAllByRole("button", { name: "Join Room" }).at(-1)!);

        expect(server.lastReceived()).toEqual({ type: "join-room", roomId: "ABC123", playerId: "bob" });
        server.push({ type: "unable-to-join", errorMessage: "Room is full" });
        expect(await screen.findByText("Room is full")).toBeInTheDocument();
    });

    it("sends you home from a page you have no session for", () => {
        renderApp("/Game");
        expect(screen.getByText(/A social deduction game for coders/)).toBeInTheDocument();
    });
});

describe("lobby", () => {
    it("lets the host start once enough players are in", async () => {
        const { server, user } = renderApp();
        server.push(roomCreated("alice"));
        const start = await screen.findByRole("button", { name: "Start Game" });
        expect(start).toBeDisabled();

        server.push({ type: "room-players-update", playerList: PLAYERS });
        expect(start).toBeEnabled();
        await user.click(start);

        expect(server.lastReceived()).toEqual({ type: "start-game" });
    });

    it("tells other players only the host can start", () => {
        renderLobby("bob");
        expect(screen.getByRole("button", { name: "Start Game" })).toBeDisabled();
        expect(screen.getByText("Only the host can start")).toBeInTheDocument();
    });

    it("leaving returns to the main menu", async () => {
        const { server, user } = renderLobby("bob");
        await user.click(screen.getByRole("button", { name: "Leave Room" }));

        expect(server.lastReceived()).toEqual({ type: "leave-room" });
        expect(screen.getByText(/A social deduction game for coders/)).toBeInTheDocument();
    });
});

describe("briefing", () => {
    it("shows crewmates the problem and marks them ready", async () => {
        const { server, user } = renderGame("bob");

        expect(screen.getAllByText(PROBLEM.title).length).toBeGreaterThan(0);
        await user.click(screen.getByRole("button", { name: "Ready" }));

        expect(server.lastReceived()).toEqual({ type: "set-ready" });
        server.push({ type: "player-ready", readyCount: 1 });
        expect(screen.getByText("1 / 3")).toBeInTheDocument();
    });

    it("shows the imposter their role and topics, not the problem", () => {
        renderGame("bob", imposterStart("bob", PLAYERS));

        expect(screen.getAllByText("You are the Imposter").length).toBeGreaterThan(0);
        expect(screen.getAllByText("Arrays & Hashing").length).toBeGreaterThan(0);
        expect(screen.queryByText(PROBLEM.title)).not.toBeInTheDocument();
    });
});

describe("coding", () => {
    it("the current player's edits and runs go to the server", async () => {
        const { server, user } = inCoding("alice");
        expect(screen.getByText("Your Turn")).toBeInTheDocument();

        await user.type(screen.getByLabelText("code editor"), "#");
        expect(server.lastReceived()).toEqual({ type: "new-code", code: `${PROBLEM.code}#` });

        await user.click(screen.getByRole("button", { name: "Run" }));
        expect(server.lastReceived()).toEqual({ type: "run-test-cycle" });

        server.push({
            type: "test-results", error: false, timeLimitExceeded: false,
            outputList: [[0, 1], null], passedList: [true, false],
        });
        expect(screen.getByText("1/2 Passed")).toBeInTheDocument();
    });

    it("other players watch read-only", () => {
        const { server } = inCoding("bob");
        expect(screen.getByText("alice's Turn")).toBeInTheDocument();
        expect(screen.getByLabelText("code editor")).toHaveAttribute("readonly");

        server.push({ type: "new-code", code: "x = 1" });
        expect(screen.getByLabelText("code editor")).toHaveValue("x = 1");
    });

    it("the turn passes when the server says so", () => {
        const { server } = inCoding("bob");
        server.push({ type: "next-turn", currentPlayer: "bob", code: "x = 2", chat: [] });
        expect(screen.getByText("Your Turn")).toBeInTheDocument();
        expect(screen.getByLabelText("code editor")).toHaveValue("x = 2");
    });

    it("the imposter's console hides test inputs and expected results", () => {
        const { server } = inCoding("alice", imposterStart("alice", PLAYERS));
        server.push({
            type: "test-results", error: false, timeLimitExceeded: false,
            outputList: [1, 2], passedList: [false, false],
        });

        expect(screen.getByText("0/2 Passed")).toBeInTheDocument();
        expect(screen.getAllByText("Hidden from the imposter")).toHaveLength(2);
        expect(screen.getByRole("button", { name: "Test 2" })).toBeInTheDocument();
    });

    it("chat messages are sent and shown", async () => {
        const { server, user } = inCoding("bob");
        await user.click(screen.getByRole("button", { name: "Chatroom" }));
        await user.type(screen.getByPlaceholderText("Drop a hint or ask a question..."), "hello{Enter}");

        expect(server.lastReceived()).toMatchObject({ type: "send-message", message: "hello" });
        server.push({ type: "chat-update", chat: [{ sender: "alice", message: "hey bob", timestamp: "10:42 AM" }] });
        expect(screen.getByText("hey bob")).toBeInTheDocument();
    });

    it("an aborted game shows why and leads back to the menu", async () => {
        const { server, user } = inCoding("bob");
        server.push({ type: "imposter-disconnected" });

        expect(screen.getByText("The imposter has disconnected. The game cannot continue.")).toBeInTheDocument();
        await user.click(screen.getByRole("button", { name: "Back to Main Menu" }));
        expect(server.lastReceived()).toEqual({ type: "leave-room" });
        expect(screen.getByText(/A social deduction game for coders/)).toBeInTheDocument();
    });
});

describe("voting and results", () => {
    it("a crewmate votes, sees the imposter revealed, and returns to the menu", async () => {
        const { server, user } = inCoding("bob");
        server.push({
            type: "coding-over", reason: "solved", solvedBy: "alice",
            commits: [{ player_id: "System", code: PROBLEM.code }, { player_id: "alice", code: "x" }],
            votes: { alice: 0, bob: 0, carol: 0 }, chat: [],
        });

        expect(screen.getByText("Problem Solved")).toBeInTheDocument();
        await user.click(screen.getByRole("button", { name: "Continue" }));

        const voteBar = screen.getByRole("heading", { name: "Voting" }).closest("div.flex-col") as HTMLElement;
        expect(within(voteBar).getByRole("button", { name: /bob/ })).toBeDisabled(); // can't vote for yourself
        await user.click(within(voteBar).getByRole("button", { name: /carol/ }));
        await user.click(screen.getByRole("button", { name: "Vote" }));
        expect(server.lastReceived()).toEqual({ type: "cast-vote", votedId: "carol" });

        server.push({ type: "voting-over", voted: ["carol"], votedCorrectly: true, imposterId: "carol" });
        expect(screen.getByText("Imposter Caught!")).toBeInTheDocument();
        expect(screen.getByText("carol was voted out")).toBeInTheDocument();

        await user.click(screen.getByRole("button", { name: "Back to Main Menu" }));
        expect(server.lastReceived()).toEqual({ type: "leave-room" });
        expect(screen.getByText(/A social deduction game for coders/)).toBeInTheDocument();
    });

    it("the imposter who survives sees that they got away", () => {
        const { server } = inCoding("bob", imposterStart("bob", PLAYERS));
        server.push({ type: "coding-over", reason: "timeout", commits: [], votes: {}, chat: [] });
        server.push({ type: "voting-over", voted: [], votedCorrectly: false, imposterId: "bob" });

        expect(screen.getByText("You Got Away!")).toBeInTheDocument();
        expect(screen.getByText("No one was voted out")).toBeInTheDocument();
    });
});
