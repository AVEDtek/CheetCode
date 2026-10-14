import { useState } from "react";

import { useGame, useSession } from "../session/sessionContext.ts";
import { isProblemView } from "../session/sessionReducer.ts";
import { ImposterRoleCard, ProblemDetails, ProblemHeading, TopicChips } from "./shared/Problem.tsx";

export default function BriefingPanel() {
    const { actions } = useSession();
    const { briefingTime, players, readyCount, problem } = useGame();

    const [isBriefingOpen, setIsBriefingOpen] = useState<boolean>(true);
    const [isReady, setIsReady] = useState<boolean>(false);

    function handleCloseBriefing() {
        if (!actions.setReady()) return;
        setIsBriefingOpen(false);
        setIsReady(true);
    }

    return (
        <>
            <div className="fixed inset-0 z-40 flex items-center justify-center">
                <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" />

                {isBriefingOpen && (
                    <div className="relative z-50 mx-4 w-full max-w-4xl rounded-3xl border border-gray-700 bg-brand-gray shadow-xl overflow-hidden">
                        <div className="border-b border-gray-700 px-6 py-4">
                            <div className="flex items-center justify-between gap-3">
                                <div className="flex items-center gap-2">
                                    <div className="w-1 h-5 bg-purple-600 rounded-full" />
                                    <h2 className="text-sm font-bold uppercase tracking-widest text-gray-100">Briefing</h2>
                                </div>
                                <div className="rounded-full border border-gray-700 bg-brand-gray-light/40 px-3 py-1 text-xs font-semibold uppercase tracking-widest text-gray-400">
                                    {briefingTime}s
                                </div>
                            </div>
                        </div>

                        <div className="p-6">
                            <div className="min-w-0">
                                {isProblemView(problem) ? (
                                    <div className="space-y-4">
                                        <ProblemHeading problem={problem} />

                                        <div className="max-h-[60vh] space-y-4 overflow-y-auto pr-1 text-gray-300 custom-scrollbar">
                                            <ProblemDetails problem={problem} />
                                        </div>
                                    </div>
                                ) : (
                                    <div className="space-y-4">
                                        <ImposterRoleCard />

                                        <div className="rounded-xl border border-gray-700 bg-brand-gray-light/40 p-4">
                                            <p className="mb-2 text-xs uppercase tracking-widest font-semibold text-gray-500">Mission</p>
                                            <p className="text-sm leading-relaxed text-gray-300">
                                                Speak confidently, ask smart questions, and mirror the group to stay under the radar.
                                            </p>
                                        </div>

                                        <div className="rounded-xl border border-gray-700 bg-brand-gray-light/40 p-4">
                                            <p className="mb-3 text-xs uppercase tracking-widest font-semibold text-gray-500">Hints</p>
                                            <TopicChips topics={problem.topics} />
                                        </div>
                                    </div>
                                )}
                            </div>
                        </div>

                        <div className="flex justify-end border-t border-gray-700 px-6 py-4 bg-brand-gray">
                            <button
                                type="button"
                                onClick={handleCloseBriefing}
                                className="cursor-pointer rounded-xl bg-purple-700 px-5 py-3 text-sm font-bold text-white transition-all duration-200 hover:bg-purple-600 active:scale-95"
                            >
                                Ready
                            </button>
                        </div>
                    </div>
                )}

                {isReady && (
                    <div className="relative z-50 mx-4 w-full max-w-md rounded-3xl border border-gray-700 bg-brand-gray px-6 py-7 text-center shadow-xl">
                        <p className="text-xs font-semibold uppercase tracking-widest text-gray-500">Stand By</p>
                        <div className="mt-2 inline-block rounded-full border border-gray-700 bg-brand-gray-light/40 px-2 py-1 text-xs font-semibold uppercase tracking-widest text-gray-400">
                            {briefingTime}s
                        </div>
                        <h3 className="mt-2 text-xl font-bold text-gray-100">Waiting for the rest of the room</h3>
                        <p className="mt-2 text-sm text-gray-300">
                            You&rsquo;re ready. Other players still need to dismiss their briefing panel.
                        </p>
                        <div className="mt-5 rounded-xl border border-gray-700 bg-brand-gray-light/40 px-4 py-3">
                            <p className="text-xs font-semibold uppercase tracking-widest text-gray-500">Ready Status</p>
                            <p className="mt-1 text-lg font-bold text-gray-100">{readyCount} / {players.length}</p>
                        </div>
                    </div>
                )}
            </div>
        </>
    );
}
