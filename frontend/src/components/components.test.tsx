import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ScoreGauge } from "./ScoreGauge";
import { Badge, EmptyState, ErrorState } from "./ui";

describe("components", () => {
  it("renders the readiness gauge with its score", () => {
    render(<ScoreGauge score={72.4} />);
    expect(screen.getByText("72")).toBeTruthy();
    expect(screen.getByRole("img").getAttribute("aria-label")).toContain("72");
  });
  it("renders badges, empty and error states", () => {
    render(<div><Badge tone="green">Ready</Badge><EmptyState title="Nothing here" /><ErrorState message="Boom" /></div>);
    expect(screen.getByText("Ready")).toBeTruthy();
    expect(screen.getByText("Nothing here")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("Boom");
  });
});
