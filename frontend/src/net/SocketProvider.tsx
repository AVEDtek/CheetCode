import { useEffect, useMemo, useState, type ReactNode } from "react";

import { GameSocket } from "./socket.ts";
import { SocketContext } from "./socketContext.ts";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "ws://localhost:8765";

type SocketProviderProps = {
    children: ReactNode;
    /** Tests pass a socket wired to a fake server. */
    socket?: GameSocket;
};

export default function SocketProvider({ children, socket }: SocketProviderProps) {
    const [instance] = useState(() => socket ?? new GameSocket(BACKEND_URL));
    const [status, setStatus] = useState(instance.status);

    useEffect(() => {
        const unsubscribe = instance.onStatus(setStatus);
        instance.connect();
        return () => {
            unsubscribe();
            instance.disconnect();
        };
    }, [instance]);

    const value = useMemo(() => ({ socket: instance, status }), [instance, status]);

    return <SocketContext.Provider value={value}>{children}</SocketContext.Provider>;
}
