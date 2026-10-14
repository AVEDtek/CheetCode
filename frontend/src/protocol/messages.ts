/* Generated from backend/cheetcode/protocol.py by npm run gen:protocol. Do not edit. */

/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "ClientMessage".
 */
export type ClientMessage =
  CreateRoom | JoinRoom | LeaveRoom | StartGame | SetReady | NewCode | RunTests | SendMessage | CastVote;
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "ServerMessage".
 */
export type ServerMessage =
  | RoomCreated
  | RoomJoined
  | UnableToJoin
  | RoomPlayersUpdate
  | GameStarted
  | BriefingTimeLeft
  | PlayerReady
  | BriefingOver
  | CodingTimeLeft
  | NewCodeBroadcast
  | NextTurn
  | ChatUpdate
  | TestResults
  | CodingOver
  | VoteCasted
  | VotingTimeLeft
  | VotingOver
  | GamePlayersUpdate
  | ImposterDisconnected
  | NotEnoughPlayers
  | ServerError;

/**
 * Generated from backend/cheetcode/protocol.py. Do not edit.
 */
export interface Protocol {
  client: ClientMessage;
  server: ServerMessage;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "CreateRoom".
 */
export interface CreateRoom {
  type: "create-room";
  playerId: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "JoinRoom".
 */
export interface JoinRoom {
  type: "join-room";
  roomId: string;
  playerId: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "LeaveRoom".
 */
export interface LeaveRoom {
  type: "leave-room";
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "StartGame".
 */
export interface StartGame {
  type: "start-game";
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "SetReady".
 */
export interface SetReady {
  type: "set-ready";
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "NewCode".
 */
export interface NewCode {
  type: "new-code";
  code: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "RunTests".
 */
export interface RunTests {
  type: "run-test-cycle";
  code?: string | null;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "SendMessage".
 */
export interface SendMessage {
  type: "send-message";
  message: string;
  timestamp?: string | number;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "CastVote".
 */
export interface CastVote {
  type: "cast-vote";
  votedId: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "RoomCreated".
 */
export interface RoomCreated {
  type: "room-created";
  roomId: string;
  playerId: string;
  minPlayers: number;
  maxPlayers: number;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "RoomJoined".
 */
export interface RoomJoined {
  type: "room-joined";
  roomId: string;
  playerId: string;
  playerList: string[];
  minPlayers: number;
  maxPlayers: number;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "UnableToJoin".
 */
export interface UnableToJoin {
  type: "unable-to-join";
  errorMessage: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "RoomPlayersUpdate".
 */
export interface RoomPlayersUpdate {
  type: "room-players-update";
  playerList: string[];
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "GameStarted".
 */
export interface GameStarted {
  type: "game-started";
  playerList: string[];
  imposterId?: string | null;
  chat: ChatMessage[];
  problem: ProblemView | ImposterBrief;
  testCycle: TestCase[];
  turnSeconds: number;
  votingSeconds: number;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "ChatMessage".
 */
export interface ChatMessage {
  sender: string;
  message: string;
  timestamp: string | number;
}
/**
 * What crewmates see.
 *
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "ProblemView".
 */
export interface ProblemView {
  id: number;
  title: string;
  difficulty: string;
  description: string;
  examples: string[];
  constraints: string[];
  topics: string[];
  code: string;
}
/**
 * What the imposter sees: topic hints and the starter code, nothing else.
 *
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "ImposterBrief".
 */
export interface ImposterBrief {
  topics: string[];
  code: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "TestCase".
 */
export interface TestCase {
  input: {
    [k: string]: unknown;
  };
  expected: unknown;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "BriefingTimeLeft".
 */
export interface BriefingTimeLeft {
  type: "briefing-time-left";
  briefingTimeLeft: number;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "PlayerReady".
 */
export interface PlayerReady {
  type: "player-ready";
  readyCount: number;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "BriefingOver".
 */
export interface BriefingOver {
  type: "briefing-over";
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "CodingTimeLeft".
 */
export interface CodingTimeLeft {
  type: "coding-time-left";
  codingTimeLeft: number;
  turnTimeLeft: number;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "NewCodeBroadcast".
 */
export interface NewCodeBroadcast {
  type: "new-code";
  code: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "NextTurn".
 */
export interface NextTurn {
  type: "next-turn";
  currentPlayer: string;
  code: string;
  chat: ChatMessage[];
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "ChatUpdate".
 */
export interface ChatUpdate {
  type: "chat-update";
  chat: ChatMessage[];
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "TestResults".
 */
export interface TestResults {
  type: "test-results";
  error: boolean;
  timeLimitExceeded: boolean;
  outputList: unknown[];
  passedList: boolean[];
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "CodingOver".
 */
export interface CodingOver {
  type: "coding-over";
  reason: "solved" | "timeout";
  solvedBy?: string | null;
  commits: Commit[];
  votes: {
    [k: string]: number;
  };
  chat: ChatMessage[];
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "Commit".
 */
export interface Commit {
  player_id: string;
  code: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "VoteCasted".
 */
export interface VoteCasted {
  type: "vote-casted";
  voteList: {
    [k: string]: number;
  };
  chat: ChatMessage[];
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "VotingTimeLeft".
 */
export interface VotingTimeLeft {
  type: "voting-time-left";
  votingTimeLeft: number;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "VotingOver".
 */
export interface VotingOver {
  type: "voting-over";
  voted: string[];
  votedCorrectly: boolean;
  imposterId: string;
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "GamePlayersUpdate".
 */
export interface GamePlayersUpdate {
  type: "game-players-update";
  playerList: string[];
  currentPlayer: string;
  chat: ChatMessage[];
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "ImposterDisconnected".
 */
export interface ImposterDisconnected {
  type: "imposter-disconnected";
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "NotEnoughPlayers".
 */
export interface NotEnoughPlayers {
  type: "not-enough-players";
}
/**
 * This interface was referenced by `Protocol`'s JSON-Schema
 * via the `definition` "ServerError".
 */
export interface ServerError {
  type: "error";
  code: string;
  message: string;
}
