import { describe, expect, it } from "vitest";

import { formatClock, joinNames } from "./format.ts";

describe("formatClock", () => {
    it.each([
        [0, "0:00"],
        [9, "0:09"],
        [75, "1:15"],
        [300, "5:00"],
        [-3, "0:00"],
    ])("%i seconds → %s", (seconds, expected) => {
        expect(formatClock(seconds)).toBe(expected);
    });
});

describe("joinNames", () => {
    it.each([
        [[], ""],
        [["a"], "a"],
        [["a", "b"], "a and b"],
        [["a", "b", "c"], "a, b and c"],
    ])("%j → %s", (names, expected) => {
        expect(joinNames(names)).toBe(expected);
    });
});
