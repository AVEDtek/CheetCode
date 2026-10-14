import { useState } from "react";

import BriefingPanel from "../components/BriefingPanel.tsx";
import SideBar from "../components/SideBar.tsx";
import VoteSideBar from "../components/VoteSideBar.tsx";
import ProblemPanel from "../components/ProblemPanel.tsx";
import ResultsPanel from "../components/ResultsPanel.tsx";
import EditorPanel from "../components/EditorPanel.tsx";
import CommitPanel from "../components/CommitPanel.tsx";
import ErrorPanel from "../components/ErrorPanel.tsx";
import CodingOverPanel from "../components/CodingOverPanel.tsx";
import Logo from "../components/Logo.tsx";
import { useGame } from "../session/sessionContext.ts";
import type { Phase } from "../session/sessionReducer.ts";

const PHASE_LABELS: Record<Phase, string> = {
    briefing: "Briefing",
    coding: "Coding",
    voting: "Voting",
    results: "Results",
};

export default function Game() {
    const { phase, abortMessage, codingOver } = useGame();

    const [isCodingOverDismissed, setIsCodingOverDismissed] = useState<boolean>(false);

    const gameError = abortMessage !== "";
    const isBriefing = phase === "briefing";
    const isCodingOverOpen = phase === "voting" && codingOver !== null && !isCodingOverDismissed;
    const phaseLabel = PHASE_LABELS[phase];

    return (
        <>
            {isBriefing && <BriefingPanel />}
            {isCodingOverOpen && <CodingOverPanel onDismiss={() => setIsCodingOverDismissed(true)} />}
            {gameError && <ErrorPanel />}
            <div className={`flex h-screen flex-col bg-brand-black transition-all duration-300 ${isBriefing || isCodingOverOpen || gameError ? "pointer-events-none select-none" : ""}`}>
                <div className="px-5 pt-5 pb-3">
                    <div className="flex items-center justify-between">
                        <Logo />
                        <span className={`rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-widest ${isBriefing ? "border-purple-500/30 bg-purple-500/10 text-purple-200" : "border-gray-700 bg-brand-gray text-gray-300"}`}>
                            {phaseLabel}
                        </span>
                    </div>
                </div>

                <div className="min-h-0 flex-1 px-3 pb-3">
                    <div className={`flex min-h-0 h-full items-stretch gap-2 rounded-2xl border p-1.5 transition-all duration-300 ${isBriefing
                        ? "border-purple-500/15 bg-gradient-to-b from-[#14141c] via-brand-black to-[#13131b]/80 blur-[1px] saturate-50"
                        : "border-gray-800 bg-gradient-to-b from-brand-black via-brand-black to-[#13131b]/60"}`}>
                        {(phase === "coding" || isBriefing) &&
                            (<div className="flex min-h-0 flex-1 items-stretch gap-2">
                                <SideBar />
                                <ProblemPanel />
                                <EditorPanel />
                            </div>)}
                        {phase === "voting" &&
                            (<div className="flex min-h-0 flex-1 items-stretch gap-2">
                                <VoteSideBar voting={true} />
                                <ProblemPanel />
                                <CommitPanel />
                            </div>)}
                        {phase === "results" &&
                            (<div className="flex min-h-0 flex-1 items-stretch gap-2">
                                <VoteSideBar voting={false} />
                                <ResultsPanel />
                                <CommitPanel />
                            </div>)}
                    </div>
                </div>
            </div >
        </>
    );
}