/** Problem and role markup shared by the briefing modal and the problem panel. */
import type { ProblemView } from "../../protocol/messages.ts";

const DIFFICULTY_STYLES: Record<string, string> = {
    Easy: "bg-green-500/20 text-green-300 border-green-500/30",
    Medium: "bg-yellow-500/20 text-yellow-300 border-yellow-500/30",
};
const HARD_STYLE = "bg-red-500/20 text-red-300 border-red-500/30";

/** Title and difficulty badge. */
export function ProblemHeading({ problem }: { problem: ProblemView }) {
    return (
        <div className="space-y-2">
            <h1 className="text-2xl font-bold leading-tight text-gray-100">
                {problem.title}
            </h1>
            <span className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold ${DIFFICULTY_STYLES[problem.difficulty] ?? HARD_STYLE}`}>
                {problem.difficulty}
            </span>
        </div>
    );
}

/** Description, examples and constraints; the caller provides the scroll container. */
export function ProblemDetails({ problem }: { problem: ProblemView }) {
    return (
        <>
            <p className="leading-relaxed">{problem.description}</p>

            <div className="space-y-3">
                {problem.examples.map((example, index) => (
                    <div key={index}>
                        <p className="mb-1 text-sm font-semibold text-gray-300">Example {index + 1}</p>
                        <pre className="rounded-xl border border-gray-700 bg-brand-gray-light p-3 whitespace-pre-wrap text-sm font-mono text-gray-300">
                            {example}
                        </pre>
                    </div>
                ))}
            </div>

            <div className="rounded-xl border border-gray-700 bg-brand-gray-light/40 p-4">
                <p className="mb-2 text-xs uppercase tracking-widest font-semibold text-gray-500">Constraints</p>
                <ul className="list-disc space-y-1 pl-5">
                    {problem.constraints.map((constraint, index) => (
                        <li key={index} className="text-sm text-gray-400">
                            {constraint}
                        </li>
                    ))}
                </ul>
            </div>
        </>
    );
}

/** The red "You are the Imposter" card. */
export function ImposterRoleCard() {
    return (
        <div className="rounded-2xl border border-red-500/30 bg-red-500/10 px-5 py-6 text-center">
            <p className="text-xs uppercase tracking-widest font-semibold text-red-300">Role</p>
            <h2 className="mt-1 text-2xl font-bold text-red-200">You are the Imposter</h2>
            <p className="mt-2 text-sm text-gray-400">
                Blend in, gather clues, and avoid getting voted out.
            </p>
        </div>
    );
}

/** The imposter's topic hints. */
export function TopicChips({ topics }: { topics: string[] }) {
    return (
        <div className="flex flex-wrap gap-2">
            {topics.map((topic, index) => (
                <span
                    key={index}
                    className="rounded-full border border-red-500/30 bg-red-500/10 px-3 py-1.5 text-xs font-semibold text-red-200"
                >
                    {topic}
                </span>
            ))}
        </div>
    );
}
