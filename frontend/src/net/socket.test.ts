import { describe, expect, it, vi } from "vitest";

import { createFakeServer } from "../test/fakeServer.ts";
import { roomCreated } from "../test/messages.ts";

describe("GameSocket", () => {
    it("reports status changes", () => {
        const server = createFakeServer();
        const statuses: string[] = [];
        server.socket.onStatus((status) => statuses.push(status));

        server.socket.connect();
        server.open();
        server.ws.close();

        expect(statuses).toEqual(["connecting", "open", "closed"]);
    });

    it("closes an open socket immediately on disconnect", () => {
        const server = createFakeServer();
        server.socket.connect();
        server.open();

        server.socket.disconnect();

        expect(server.ws.closed).toBe(true);
        expect(server.socket.status).toBe("closed");
    });

    it("sends JSON only while open", () => {
        const server = createFakeServer();
        vi.spyOn(console, "error").mockImplementation(() => {});
        server.socket.connect();

        expect(server.socket.send({ type: "start-game" })).toBe(false);
        server.open();
        expect(server.socket.send({ type: "start-game" })).toBe(true);

        expect(server.received()).toEqual([{ type: "start-game" }]);
    });

    it("delivers messages to subscribers and typed listeners", () => {
        const server = createFakeServer();
        const all = vi.fn();
        const created = vi.fn();
        const joined = vi.fn();
        server.socket.subscribe(all);
        server.socket.on("room-created", created);
        server.socket.on("room-joined", joined);
        server.socket.connect();

        server.push(roomCreated());

        expect(all).toHaveBeenCalledWith(roomCreated());
        expect(created).toHaveBeenCalledWith(roomCreated());
        expect(joined).not.toHaveBeenCalled();
    });

    it("stops delivering after unsubscribe", () => {
        const server = createFakeServer();
        const listener = vi.fn();
        const unsubscribe = server.socket.subscribe(listener);
        server.socket.connect();

        unsubscribe();
        server.push(roomCreated());

        expect(listener).not.toHaveBeenCalled();
    });

    it("ignores malformed messages", () => {
        const server = createFakeServer();
        const listener = vi.fn();
        vi.spyOn(console, "error").mockImplementation(() => {});
        server.socket.subscribe(listener);
        server.socket.connect();

        server.ws.onmessage?.({ data: "not json" });
        server.ws.onmessage?.({ data: "[1, 2]" });

        expect(listener).not.toHaveBeenCalled();
    });

    it("survives StrictMode's connect → disconnect → connect with one live socket", () => {
        const server = createFakeServer();
        const listener = vi.fn();
        const errors = vi.spyOn(console, "error").mockImplementation(() => {});
        server.socket.subscribe(listener);

        server.socket.connect();
        const first = server.ws;
        server.socket.disconnect();
        server.socket.connect();
        server.open();

        // The first socket was still connecting, so it is closed once it opens
        // rather than aborted (which browsers report as a failed connection).
        expect(first.closed).toBe(false);
        first.accept();
        expect(first.closed).toBe(true);
        first.onerror?.();
        expect(errors).not.toHaveBeenCalled();
        expect(server.socket.status).toBe("open");
        // A late event from the replaced socket is ignored.
        first.onmessage?.({ data: JSON.stringify(roomCreated()) });
        expect(listener).not.toHaveBeenCalled();
    });
});
