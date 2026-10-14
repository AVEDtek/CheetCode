import { createContext, useContext } from "react";

import type { GameState, SessionState } from "./sessionReducer.ts";

/** Everything a player can do. Each returns whether the request was sent. */
export type SessionActions = {
    createRoom: (username: string) => boolean;
    joinRoom: (roomId: string, username: string) => boolean;
    leaveRoom: () => void;
    startGame: () => boolean;
    setReady: () => boolean;
    editCode: (code: string) => boolean;
    runTests: () => boolean;
    sendChat: (message: string) => boolean;
    castVote: (target: string) => boolean;
};

export type SessionContextValue = {
    state: SessionState;
    actions: SessionActions;
};

export const SessionContext = createContext<SessionContextValue | null>(null);

export function useSession(): SessionContextValue {
    const context = useContext(SessionContext);
    if (!context) {
        throw new Error("useSession must be used within a SessionProvider");
    }
    return context;
}

/** The current game. Only for components rendered on the game page. */
export function useGame(): GameState {
    const { game } = useSession().state;
    if (!game) {
        throw new Error("useGame used outside a game");
    }
    return game;
}
