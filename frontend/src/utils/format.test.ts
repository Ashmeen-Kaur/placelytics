import { describe, expect, it } from "vitest";
import { bandTone, cn, labelTone, num, pct, scoreColor } from "./format";

describe("format utils", () => {
  it("formats percentages and numbers", () => {
    expect(pct(0.756)).toBe("76%");
    expect(pct(null)).toBe("—");
    expect(num(3.14159, 2)).toBe("3.14");
    expect(num(undefined)).toBe("—");
  });
  it("maps readiness bands and labels to tones", () => {
    expect(bandTone("Placement Ready")).toBe("green");
    expect(bandTone("Needs Support")).toBe("red");
    expect(labelTone("High likelihood")).toBe("green");
    expect(labelTone("Low likelihood")).toBe("red");
  });
  it("colours scores and joins classes", () => {
    expect(scoreColor(80)).toBe("#10b981");
    expect(scoreColor(20)).toBe("#ef4444");
    expect(cn("a", false, "b")).toBe("a b");
  });
});
