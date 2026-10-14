import { useEffect, useState } from "react";

import { GripHorizontal } from "lucide-react";

import { useGame } from "../session/sessionContext.ts";
import TestCard from "./TestCard.tsx";

type ConsolePanelProps = {
    height: number;
    isOpen: boolean;
    onResize: (newHeight: number) => void;
};

const HIDDEN = "Hidden from the imposter";

/** Error output (tracebacks, time limits) as trimmed, non-empty lines. */
function formatOutput(value: unknown): string {
    return String(value ?? "")
        .replace(/\\r\\n/g, "\n")
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean)
        .join("\n");
}

export default function ConsolePanel({ height, isOpen, onResize }: ConsolePanelProps) {
    const { testCycle, testResults } = useGame();

    const [isResizing, setIsResizing] = useState<boolean>(false);
    const [highlightedCard, setHighlightedCard] = useState<number>(0);

    const error = testResults?.error ?? false;
    const timeLimitExceeded = testResults?.timeLimitExceeded ?? false;
    const outputs = testResults?.outputList ?? [];
    const passed = testResults?.passedList ?? [];

    // The imposter gets no test cases, so only results tell them how many there are.
    const caseCount = testCycle.length || passed.length;
    const testCase = testCycle[highlightedCard];

    const handleCardClick = (index: number) => {
        setHighlightedCard(index);
    };

    const handleMouseDown = () => {
        setIsResizing(true);
    };

    const handleMouseUp = () => {
        setIsResizing(false);
    };

    useEffect(() => {
        if (!isResizing) return;

        const handleMouseMove = (e: MouseEvent) => {
            const deltaVh = (e.movementY / window.innerHeight) * 100;
            onResize(Math.min(45, Math.max(5, height - deltaVh)));
        };
        const stopResizing = () => setIsResizing(false);

        window.addEventListener("mousemove", handleMouseMove);
        window.addEventListener("mouseup", stopResizing);
        return () => {
            window.removeEventListener("mousemove", handleMouseMove);
            window.removeEventListener("mouseup", stopResizing);
        };
    }, [isResizing, height, onResize]);

    return (
        <>
            <div
                className={`bg-brand-gray text-gray-200 border-gray-700 overflow-y-auto custom-scrollbar ${isOpen ? "border-t" : "border-0"}`}
                style={{ height: `${height}vh` }}
            >
                <div
                    className="flex items-center justify-center cursor-row-resize h-5 text-gray-500 hover:text-gray-300 transition-colors duration-200"
                    onMouseDown={handleMouseDown}
                    onMouseUp={handleMouseUp}
                >
                    <GripHorizontal size={16} />
                </div>
                <div className="px-4 pb-4 space-y-4">
                    <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                            <div className="w-1 h-5 bg-purple-600 rounded-full" />
                            <h3 className="text-sm font-bold uppercase tracking-widest text-gray-100">Test Console</h3>
                        </div>
                        <span className={`text-xs font-semibold rounded-full px-2.5 py-1 ${error ? "bg-red-500/10 text-red-400" : passed.length > 0 ? "bg-green-500/10 text-green-400" : "bg-gray-800 text-gray-400"}`}>
                            {error ? (timeLimitExceeded ? "Time Limit Exceeded" : "Runtime Error") : passed.length > 0 ? `${passed.filter(Boolean).length}/${passed.length} Passed` : "Not Run"}
                        </span>
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                        {Array.from({ length: caseCount }).map((_, index) => (
                            <div key={index}>
                                {passed.length > 0 ?
                                    <TestCard index={index} passed={passed[index]} highlight={index === highlightedCard} handleCardClick={handleCardClick} /> :
                                    <TestCard index={index} highlight={index === highlightedCard} handleCardClick={handleCardClick} />}
                            </div>
                        ))}
                    </div>

                    <div className="rounded-xl border border-gray-700 bg-brand-gray-light/40 p-4">
                        <p className="text-xs uppercase tracking-widest font-semibold text-gray-500 mb-2">Input</p>
                        <pre className="bg-brand-gray-light text-gray-300 p-3 rounded-xl min-h-10 font-mono text-sm whitespace-pre-wrap break-words border border-gray-700">
                            {testCase
                                ? Object.entries(testCase.input)
                                    .map(([key, value]) => `${key}: ${JSON.stringify(value, null, 2)}`)
                                    .join(", ")
                                : HIDDEN}
                        </pre>
                    </div>

                    <div className="rounded-xl border border-gray-700 bg-brand-gray-light/40 p-4">
                        <p className="text-xs uppercase tracking-widest font-semibold text-gray-500 mb-2">Output</p>
                        {error ?
                            <pre className="p-3 rounded-xl min-h-10 whitespace-pre-wrap break-words text-sm font-mono bg-red-950/40 text-red-300 border border-red-900/60">{formatOutput(outputs[highlightedCard])}</pre> :
                            <pre className="bg-brand-gray-light text-gray-300 p-3 rounded-xl min-h-10 font-mono text-sm whitespace-pre-wrap break-words border border-gray-700">
                                {JSON.stringify(outputs[highlightedCard], null, 2)}
                            </pre>}
                    </div>

                    <div className="rounded-xl border border-gray-700 bg-brand-gray-light/40 p-4">
                        <p className="text-xs uppercase tracking-widest font-semibold text-gray-500 mb-2">Expected Result</p>
                        <pre className="bg-brand-gray-light text-gray-300 p-3 rounded-xl min-h-10 font-mono text-sm whitespace-pre-wrap break-words border border-gray-700">
                            {testCase ? JSON.stringify(testCase.expected, null, 2) : HIDDEN}
                        </pre>
                    </div>
                </div>
            </div>
        </>
    );
}