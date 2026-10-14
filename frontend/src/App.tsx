import { Navigate, Route, Routes } from "react-router-dom";

import Welcome from "./pages/Welcome.tsx";
import Lobby from "./pages/Lobby.tsx";
import Game from "./pages/Game.tsx";

import SocketProvider from "./net/SocketProvider.tsx";
import type { GameSocket } from "./net/socket.ts";
import SessionProvider from "./session/SessionProvider.tsx";
import SessionRoute from "./session/SessionRoute.tsx";

type AppProps = {
    /** Tests pass a socket wired to a fake server. */
    socket?: GameSocket;
};

function App({ socket }: AppProps) {
    return (
        <SocketProvider socket={socket}>
            <SessionProvider>
                <Routes>
                    <Route path="/" element={<SessionRoute path="/"><Welcome /></SessionRoute>} />
                    <Route path="/Lobby" element={<SessionRoute path="/Lobby"><Lobby /></SessionRoute>} />
                    <Route path="/Game" element={<SessionRoute path="/Game"><Game /></SessionRoute>} />
                    <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
            </SessionProvider>
        </SocketProvider>
    );
}

export default App;
