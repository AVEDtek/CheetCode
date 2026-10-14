import { useState } from "react";

import { useSocketEvent } from "../net/socketContext.ts";
import { useSession } from "../session/sessionContext.ts";

type CreateFormProps = {
  onCancelCreateClick: () => void;
};

export default function CreateForm({ onCancelCreateClick }: CreateFormProps) {
  const { actions } = useSession();

  const [errorMessage, setErrorMessage] = useState<string>("");
  const [username, setUsername] = useState<string>("");

  // On success the session moves to the lobby; only rejections need handling here.
  useSocketEvent("error", (message) => setErrorMessage(message.message));

  function onCreateClick() {
    if (!username.trim()) return;
    actions.createRoom(username);
  }

  const canCreate = username.trim() !== "";

  return (
    <>
      <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex justify-center items-center">
        <form className="bg-brand-gray rounded-2xl border border-gray-700 w-96 flex flex-col gap-6 p-7 shadow-xl" autoComplete="off">
          <div className="flex flex-col gap-1">
            <div className="flex items-center gap-2 mb-1">
              <div className="w-1 h-5 bg-purple-600 rounded-full" />
              <h1 className="text-gray-100 text-lg font-bold">Create Room</h1>
            </div>
            <p className="text-gray-500 text-xs">You'll be the host. Share the room code to invite others.</p>
          </div>

          <div className="flex flex-col gap-2">
            <label htmlFor="username" className="text-gray-400 text-xs uppercase tracking-widest font-semibold">Username</label>
            <input
              type="text"
              id="username"
              placeholder="Enter your username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="border border-gray-700 rounded-xl bg-brand-gray-light text-gray-100 placeholder-gray-600 px-4 py-2.5 text-sm outline-none focus:border-purple-600 transition-colors duration-200"
            />
          </div>

          {errorMessage && (
            <div className="flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-2.5">
              <span className="text-red-400 text-sm">{errorMessage}</span>
            </div>
          )}

          <div className="flex gap-3">
            <button
              type="button"
              onClick={onCancelCreateClick}
              className="cursor-pointer flex-1 py-2.5 rounded-xl font-bold text-sm text-gray-400 border border-gray-700 hover:border-gray-500 hover:text-gray-200 transition-all duration-200 active:scale-95"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={onCreateClick}
              className={`cursor-pointer flex-1 py-2.5 rounded-xl font-bold text-sm text-white bg-purple-700 ${canCreate ? "hover:bg-purple-600 active:scale-95" : ""} transition-all duration-200 disabled:opacity-40 disabled:cursor-default`}
              disabled={!canCreate}
            >
              Create Room
            </button>
          </div>
        </form>
      </div>
    </>
  );
}