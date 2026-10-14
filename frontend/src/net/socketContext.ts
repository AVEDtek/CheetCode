import { createContext, useContext, useEffect, useRef } from "react";

import type { ConnectionStatus, GameSocket, ServerMessageOf, ServerMessageType } from "./socket.ts";

export type SocketContextValue = {
    socket: GameSocket;
    status: ConnectionStatus;
};

export const SocketContext = createContext<SocketContextValue | null>(null);

export function useSocket(): SocketContextValue {
    const context = useContext(SocketContext);
    if (!context) {
        throw new Error("useSocket must be used within a SocketProvider");
    }
    return context;
}

/**
 * Run `handler` for each server message of `type` while the component is mounted.
 * For one-off responses a component cares about (e.g. a join error); durable
 * state belongs in the session reducer instead.
 */
export function useSocketEvent<K extends ServerMessageType>(
    type: K,
    handler: (message: ServerMessageOf<K>) => void,
): void {
    const { socket } = useSocket();
    const handlerRef = useRef(handler);

    useEffect(() => {
        handlerRef.current = handler;
    });

    useEffect(() => socket.on(type, (message) => handlerRef.current(message)), [socket, type]);
}
