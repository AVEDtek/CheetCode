import { act } from "@testing-library/react";

import { GameSocket } from "../net/socket.ts";
import type { ClientMessage, ServerMessage } from "../protocol/messages.ts";

/** Just enough of the browser WebSocket for GameSocket. */
export class FakeWebSocket {
    onopen: (() => void) | null = null;
    onclose: (() => void) | null = null;
    onerror: (() => void) | null = null;
    onmessage: ((event: { data: unknown }) => void) | null = null;
    sent: string[] = [];
    closed = false;
    readyState = 0; // CONNECTING

    send(data: string) {
        this.sent.push(data);
    }

    /** What the browser does when the connection is established. */
    accept() {
        this.readyState = 1; // OPEN
        this.onopen?.();
    }

    close() {
        this.closed = true;
        this.readyState = 3; // CLOSED
        this.onclose?.();
    }
}

/**
 * A GameSocket wired to fake WebSockets, plus helpers to play the server's side.
 * Each connect() makes a new FakeWebSocket; `ws` is the latest one.
 */
export function createFakeServer() {
    const sockets: FakeWebSocket[] = [];
    const socket = new GameSocket("ws://test", () => {
        const ws = new FakeWebSocket();
        sockets.push(ws);
        return ws as unknown as WebSocket;
    });

    const server = {
        socket,
        sockets,
        get ws(): FakeWebSocket {
            const ws = sockets[sockets.length - 1];
            if (!ws) throw new Error("no connection yet");
            return ws;
        },
        open() {
            act(() => server.ws.accept());
        },
        push(message: ServerMessage) {
            act(() => server.ws.onmessage?.({ data: JSON.stringify(message) }));
        },
        /** Messages the client sent on the latest connection. */
        received(): ClientMessage[] {
            return server.ws.sent.map((raw) => JSON.parse(raw) as ClientMessage);
        },
        lastReceived(): ClientMessage | undefined {
            return server.received().at(-1);
        },
    };
    return server;
}
