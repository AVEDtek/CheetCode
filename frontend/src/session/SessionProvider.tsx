import { useEffect, useMemo, useReducer, type ReactNode } from "react";

import { chatTimestamp } from "../lib/format.ts";
import { useSocket } from "../net/socketContext.ts";
import { SessionContext, type SessionActions } from "./sessionContext.ts";
import { initialSession, sessionReducer } from "./sessionReducer.ts";

export default function SessionProvider({ children }: { children: ReactNode }) {
    const { socket } = useSocket();
    const [state, dispatch] = useReducer(sessionReducer, initialSession);

    useEffect(() => socket.subscribe(dispatch), [socket]);

    const actions = useMemo<SessionActions>(() => ({
        createRoom: (username) => socket.send({ type: "create-room", playerId: username }),
        joinRoom: (roomId, username) => socket.send({ type: "join-room", roomId, playerId: username }),
        leaveRoom: () => {
            socket.send({ type: "leave-room" });
            dispatch({ type: "local/left" });
        },
        startGame: () => socket.send({ type: "start-game" }),
        setReady: () => socket.send({ type: "set-ready" }),
        editCode: (code) => {
            dispatch({ type: "local/code-edited", code });
            return socket.send({ type: "new-code", code });
        },
        runTests: () => socket.send({ type: "run-test-cycle" }),
        sendChat: (message) =>
            socket.send({ type: "send-message", message, timestamp: chatTimestamp(new Date()) }),
        castVote: (target) => socket.send({ type: "cast-vote", votedId: target }),
    }), [socket]);

    const value = useMemo(() => ({ state, actions }), [state, actions]);

    return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
