import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

afterEach(() => {
    cleanup();
});

// Monaco loads its editor from a CDN, which jsdom can't do. A textarea stands in.
vi.mock("@monaco-editor/react", async () => {
    const { createElement } = await import("react");
    type EditorProps = {
        value?: string;
        onChange?: (value: string | undefined) => void;
        options?: { readOnly?: boolean };
    };
    const Editor = ({ value, onChange, options }: EditorProps) =>
        createElement("textarea", {
            "aria-label": "code editor",
            value: value ?? "",
            readOnly: options?.readOnly ?? false,
            onChange: (e: { target: { value: string } }) => onChange?.(e.target.value),
        });
    const DiffEditor = ({ modified }: { modified?: string }) =>
        createElement("pre", { "aria-label": "diff editor" }, modified);
    return { default: Editor, DiffEditor };
});
