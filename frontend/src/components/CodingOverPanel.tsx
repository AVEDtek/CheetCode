import { useRoom } from "../contexts/RoomContext.tsx";
import { useGame } from "../contexts/GameContext.tsx";

import { CheckCircle, Clock } from "lucide-react";

type CodingOverPanelProps = {
    onDismiss: () => void;
};

export default function CodingOverPanel({ onDismiss }: CodingOverPanelProps) {
    const { username } = useRoom();
    const { codingOverReason, solvedBy, votingTime } = useGame();

    if (codingOverReason !== "solved" && codingOverReason !== "timeout") {
        return null;
    }

    const isSolved = codingOverReason === "solved";

    return (
        <div className="fixed inset-0 z-40 flex items-center justify-center p-4">
            <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" />
            <div className="relative z-50 w-full max-w-lg overflow-hidden rounded-3xl border border-gray-700 bg-brand-gray shadow-xl">
                <div className="border-b border-gray-700 px-6 py-4">
                    <div className="flex items-center justify-between gap-3">
                        <div className="flex items-center gap-2">
                            <div className="h-5 w-1 rounded-full bg-purple-600" />
                            <h2 className="text-sm font-bold uppercase tracking-widest text-gray-100">Coding Over</h2>
                        </div>
                        <div className="rounded-full border border-gray-700 bg-brand-gray-light/40 px-3 py-1 text-xs font-semibold uppercase tracking-widest text-gray-400">
                            {Math.floor(votingTime / 60)}:{String(votingTime % 60).padStart(2, "0")}
                        </div>
                    </div>
                </div>

                <div className="space-y-4 p-6">
                    {isSolved ? (
                        <div className="rounded-2xl border border-green-500/30 bg-green-500/10 px-5 py-6 text-center">
                            <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full border border-green-400/30 bg-green-500/20 text-green-300">
                                <CheckCircle size={18} />
                            </div>
                            <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-green-300">Problem Solved</p>
                            <p className="text-sm leading-relaxed text-gray-300">
                                {solvedBy === username
                                    ? "You passed all test cases."
                                    : <><span className="font-bold text-gray-100">{solvedBy}</span> passed all test cases.</>}
                            </p>
                        </div>
                    ) : (
                        <div className="rounded-2xl border border-yellow-500/30 bg-yellow-500/10 px-5 py-6 text-center">
                            <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full border border-yellow-400/30 bg-yellow-500/20 text-yellow-300">
                                <Clock size={18} />
                            </div>
                            <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-yellow-300">Time's Up</p>
                            <p className="text-sm leading-relaxed text-gray-300">
                                The coding timer ran out before the problem was solved.
                            </p>
                        </div>
                    )}

                    <div className="rounded-xl border border-gray-700 bg-brand-gray-light/40 px-4 py-3">
                        <p className="text-xs uppercase tracking-widest text-gray-500">Next Step</p>
                        <p className="mt-1 text-sm text-gray-300">Review the commits and vote for the imposter.</p>
                    </div>
                </div>

                <div className="flex justify-end border-t border-gray-700 px-6 py-4">
                    <button
                        type="button"
                        onClick={onDismiss}
                        className="cursor-pointer rounded-xl bg-purple-700 px-5 py-3 text-sm font-bold text-white transition-all duration-200 hover:bg-purple-600 active:scale-95"
                    >
                        Continue
                    </button>
                </div>
            </div>
        </div>
    );
}
