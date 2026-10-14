/** Server messages for tests, matching what the backend sends. */
import type { GameStarted, ProblemView, RoomCreated, RoomJoined, TestCase } from "../protocol/messages.ts";

export const PROBLEM: ProblemView = {
    id: 1,
    title: "Two Sum",
    difficulty: "Easy",
    description: "Return indices of the two numbers that add up to target.",
    examples: ["Input: nums = [2,7,11,15], target = 9\nOutput: [0,1]"],
    constraints: ["2 <= nums.length <= 10^4"],
    topics: ["Arrays & Hashing"],
    code: "def twoSum(nums, target):\n    pass",
};

export const TESTS: TestCase[] = [
    { input: { nums: [2, 7, 11, 15], target: 9 }, expected: [0, 1] },
    { input: { nums: [3, 2, 4], target: 6 }, expected: [1, 2] },
];

export function roomCreated(playerId = "alice", roomId = "ABC123"): RoomCreated {
    return { type: "room-created", roomId, playerId, minPlayers: 3, maxPlayers: 5 };
}

export function roomJoined(playerId: string, playerList: string[], roomId = "ABC123"): RoomJoined {
    return { type: "room-joined", roomId, playerId, playerList, minPlayers: 3, maxPlayers: 5 };
}

/** game-started as a crewmate receives it. */
export function crewmateStart(players = ["alice", "bob", "carol"]): GameStarted {
    return {
        type: "game-started",
        playerList: players,
        chat: [{ sender: "System", message: "Chatroom is open. Keep your clues subtle.", timestamp: 0 }],
        problem: PROBLEM,
        testCycle: TESTS,
        turnSeconds: 30,
        votingSeconds: 120,
    };
}

/** game-started as the imposter receives it. */
export function imposterStart(imposter: string, players = ["alice", "bob", "carol"]): GameStarted {
    return {
        ...crewmateStart(players),
        imposterId: imposter,
        problem: { topics: PROBLEM.topics, code: PROBLEM.code },
        testCycle: [],
    };
}
