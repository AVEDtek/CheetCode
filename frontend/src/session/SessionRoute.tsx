import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";

import { useSession } from "./sessionContext.ts";
import { routeFor, type AppRoute } from "./sessionReducer.ts";

type SessionRouteProps = {
    path: AppRoute;
    children: ReactNode;
};

/**
 * Renders the page only when the session belongs on it; otherwise redirects.
 * Creating a room moves you to the lobby, a game starting moves you to the game,
 * leaving (or refreshing, which starts a fresh session) moves you home.
 */
export default function SessionRoute({ path, children }: SessionRouteProps) {
    const target = routeFor(useSession().state);
    return target === path ? children : <Navigate to={target} replace />;
}
