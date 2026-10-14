/** Seconds as m:ss, e.g. 75 → "1:15". */
export function formatClock(seconds: number): string {
    const safe = Math.max(0, Math.floor(seconds));
    return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, "0")}`;
}

/** The time shown next to a chat message, e.g. "10:42 AM". */
export function chatTimestamp(date: Date): string {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

/** "a", "a and b", "a, b and c". */
export function joinNames(names: string[]): string {
    if (names.length <= 1) return names.join("");
    return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}
