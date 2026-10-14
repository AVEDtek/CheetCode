import type { ClientMessage, ServerMessage } from "../protocol/messages.ts";

export type ServerMessageType = ServerMessage["type"];
export type ServerMessageOf<K extends ServerMessageType> = Extract<ServerMessage, { type: K }>;
export type ConnectionStatus = "connecting" | "open" | "closed";

const CONNECTING = 0; // WebSocket.CONNECTING

type MessageListener = (message: ServerMessage) => void;
type StatusListener = (status: ConnectionStatus) => void;

/**
 * One WebSocket connection to the backend, with typed send and subscribe.
 *
 * connect() after disconnect() opens a fresh connection, and events from a
 * replaced connection are ignored, so React StrictMode's mount → unmount →
 * mount leaves exactly one live socket.
 */
export class GameSocket {
    private readonly url: string;
    private readonly createWebSocket: (url: string) => WebSocket;
    private ws: WebSocket | null = null;
    private currentStatus: ConnectionStatus = "closed";
    private readonly listeners = new Set<MessageListener>();
    private readonly statusListeners = new Set<StatusListener>();

    constructor(url: string, createWebSocket: (url: string) => WebSocket = (u) => new WebSocket(u)) {
        this.url = url;
        this.createWebSocket = createWebSocket;
    }

    get status(): ConnectionStatus {
        return this.currentStatus;
    }

    connect(): void {
        if (this.ws) return;
        const ws = this.createWebSocket(this.url);
        this.ws = ws;
        this.setStatus("connecting");

        ws.onopen = () => {
            if (this.ws === ws) this.setStatus("open");
        };
        ws.onclose = () => {
            if (this.ws !== ws) return;
            this.ws = null;
            this.setStatus("closed");
        };
        ws.onerror = () => {
            if (this.ws === ws) console.error("WebSocket error");
        };
        ws.onmessage = (event: MessageEvent) => {
            if (this.ws !== ws) return;
            const message = parseServerMessage(event.data);
            if (message) this.listeners.forEach((listener) => listener(message));
        };
    }

    disconnect(): void {
        const ws = this.ws;
        this.ws = null;
        this.setStatus("closed");
        if (!ws) return;

        // Closing a socket that is still connecting makes the browser report a
        // failed connection (React StrictMode does exactly this in development),
        // so let it finish opening and close it then.
        if (ws.readyState === CONNECTING) {
            ws.onopen = () => ws.close();
            ws.onerror = null;
        } else {
            ws.close();
        }
    }

    /** Sends if connected; returns whether the message was sent. */
    send(message: ClientMessage): boolean {
        if (!this.ws || this.currentStatus !== "open") {
            console.error("Socket not connected");
            return false;
        }
        this.ws.send(JSON.stringify(message));
        return true;
    }

    /** Every server message. Returns an unsubscribe function. */
    subscribe(listener: MessageListener): () => void {
        this.listeners.add(listener);
        return () => this.listeners.delete(listener);
    }

    /** Server messages of one type. Returns an unsubscribe function. */
    on<K extends ServerMessageType>(type: K, listener: (message: ServerMessageOf<K>) => void): () => void {
        return this.subscribe((message) => {
            if (message.type === type) listener(message as ServerMessageOf<K>);
        });
    }

    onStatus(listener: StatusListener): () => void {
        this.statusListeners.add(listener);
        return () => this.statusListeners.delete(listener);
    }

    private setStatus(status: ConnectionStatus): void {
        if (status === this.currentStatus) return;
        this.currentStatus = status;
        this.statusListeners.forEach((listener) => listener(status));
    }
}

function parseServerMessage(data: unknown): ServerMessage | null {
    if (typeof data !== "string") return null;
    try {
        const message: unknown = JSON.parse(data);
        if (typeof message === "object" && message !== null && typeof (message as { type?: unknown }).type === "string") {
            return message as ServerMessage;
        }
    } catch {
        // fall through
    }
    console.error("Ignoring malformed server message:", data);
    return null;
}
