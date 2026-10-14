import { useSession } from "../session/sessionContext.ts";

// Clicking the logo leaves the room; the session reset sends the player home.
export default function Logo() {
    const { actions } = useSession();

    return (
        <>
            <h1 onClick={() => actions.leaveRoom()} className="text-2xl font-extrabold tracking-tight cursor-pointer">
                <span className="text-purple-500">Cheet</span>
                <span className="text-white">Code</span>
            </h1>
        </>
    );
}
