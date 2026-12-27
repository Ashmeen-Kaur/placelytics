export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

export function pct(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export function num(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toFixed(digits);
}

export function shortDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export type Tone = "green" | "amber" | "red" | "blue" | "slate";

export function bandTone(band: string | null | undefined): Tone {
  if (band === "Placement Ready") return "green";
  if (band === "Developing") return "amber";
  if (band === "Needs Support") return "red";
  return "slate";
}

export function labelTone(label: string | null | undefined): Tone {
  if (!label) return "slate";
  if (label.startsWith("High")) return "green";
  if (label.startsWith("Medium")) return "amber";
  return "red";
}

export function scoreColor(score: number): string {
  if (score >= 75) return "#10b981";
  if (score >= 50) return "#f59e0b";
  return "#ef4444";
}
