import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AnalyticsCharts } from "../components/AnalyticsCharts";
import { EvidenceDrawer } from "../components/EvidenceDrawer";
import { StoryDeckModal } from "../components/StoryDeckModal";

describe("EvidenceDrawer accessibility & behavior", () => {
  it("renders cited evidence and closes on Escape", () => {
    const onClose = vi.fn();
    render(
      <EvidenceDrawer
        evidenceIds={["ev_abc12345"]}
        allEvidence={[
          {
            id: "ev_abc12345",
            workspace_id: "ws_1",
            source_name: "journal.md",
            source_type: "journal",
            date: "2026-08-05",
            month: "2026-08",
            text: "Deleted 4 recurring meetings.",
            numeric_value: null,
            unit: null,
            category: "habits",
            tags: ["habits"],
            is_private: false,
          },
        ]}
        onClose={onClose}
      />
    );

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("ev_abc12345")).toBeInTheDocument();
    expect(screen.getByText("Deleted 4 recurring meetings.")).toBeInTheDocument();
    expect(screen.getByLabelText("Close evidence drawer")).toHaveFocus();

    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

describe("StoryDeckModal keyboard navigation", () => {
  it("navigates slides with ArrowRight/ArrowLeft and closes with Escape", () => {
    const onClose = vi.fn();
    render(
      <StoryDeckModal
        open={true}
        title="2026 in Review"
        subtitle="Verified privacy-safe deck"
        slides={[
          {
            slide_number: 1,
            kicker: "Overview",
            headline: "Slide One Headline",
            body: "First body",
            stat_label: "Items",
            stat_value: "38",
            theme: "ink",
          },
          {
            slide_number: 2,
            kicker: "Turning Point",
            headline: "Slide Two Headline",
            body: "Second body",
            stat_label: "Hours",
            stat_value: "11h",
            theme: "sage",
          },
        ]}
        onClose={onClose}
      />
    );

    expect(screen.getByText("Slide One Headline")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.getByText("Slide Two Headline")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(screen.getByText("Slide One Headline")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

describe("AnalyticsCharts month coverage filtering & sr-only summary", () => {
  it("calls onSelectMonth when clicking a coverage month and renders accessible table", () => {
    const onSelectMonth = vi.fn();
    render(
      <AnalyticsCharts
        stats={[
          {
            month: "2026-03",
            month_label: "Mar",
            total_items: 5,
            journal_count: 2,
            calendar_hours: 34,
            expense_total: 285,
            project_count: 1,
            drain_mentions: 3,
            energy_mentions: 0,
            net_energy: -3,
            is_gap: false,
            gap_reason: null,
          },
          {
            month: "2026-07",
            month_label: "Jul",
            total_items: 0,
            journal_count: 0,
            calendar_hours: 0,
            expense_total: 0,
            project_count: 0,
            drain_mentions: 0,
            energy_mentions: 0,
            net_energy: 0,
            is_gap: true,
            gap_reason: "No entries recorded at all.",
          },
        ]}
        breakdown={[{ category: "takeout", count: 1, amount: 285, hours: 0 }]}
        selectedMonth={null}
        onSelectMonth={onSelectMonth}
      />
    );

    // Accessible screen-reader summary table exists
    expect(screen.getByText("2026-07")).toBeInTheDocument();
    expect(screen.getByText("Gap or thin")).toBeInTheDocument();

    // Clicking a month button triggers filter
    fireEvent.click(screen.getByRole("button", { name: /Jul/i }));
    expect(onSelectMonth).toHaveBeenCalledWith("2026-07");
  });
});
