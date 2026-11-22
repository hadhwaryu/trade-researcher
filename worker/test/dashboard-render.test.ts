/**
 * HTML render: schedule strip + board columns + mosaic chips (R4); escape (R8); frozen fields (R10).
 */
import { expect, it } from "vitest";

import { renderBoardHtml } from "../src/dashboard-render.ts";
import { buildDeskView } from "../src/dashboard-view.ts";

it("renders schedule strip and board with Massive chips (R4)", () => {
  const view = buildDeskView({
    kind: "ok",
    day: "2026-11-21",
    runId: "2026-11-21_0700",
    schedule: {
      date: "2026-11-21",
      slots: [
        { slot: "07:00", status: "ran", run_id: "2026-11-21_0700" },
        { slot: "09:00", status: "failed", run_id: null },
        { slot: "14:15", status: "pending", run_id: null },
      ],
    },
    desk: {
      tickers: [
        {
          rank: 1,
          ticker: "PCVX",
          price: "$66.70",
          today: "-9.6%",
          decision: "Setup · Up",
          usable: "42%",
          bias: "Up",
          action: "Setup",
          why: "Phase 3",
          rel_volume: "4.6×",
          ret_5d: "+18%",
          ret_20d: "+25%",
          earnings: "Nov 3",
          trigger: "—",
          massive: {
            available: true,
            tone: { head: "wire lean +" },
            shorts: { head: "SI quiet" },
            peers: { head: "lags peers" },
          },
        },
      ],
    },
  });
  const html = renderBoardHtml(view);
  expect(html).toMatch(/07:00/);
  expect(html).toMatch(/ran/);
  expect(html).toMatch(/09:00/);
  expect(html).toMatch(/failed/);
  expect(html).toMatch(/PCVX/);
  expect(html).toMatch(/Setup · Up/);
  expect(html).toMatch(/42%/);
  expect(html).toMatch(/Tone/);
  expect(html).toMatch(/wire lean \+/);
  expect(html).toMatch(/Rel vol/);
  expect(html).toMatch(/4\.6×/);
});

it("escapes markup in ticker and cue text (R8)", () => {
  const view = buildDeskView({
    kind: "ok",
    day: "2026-11-21",
    runId: "r1",
    schedule: { slots: [] },
    desk: {
      tickers: [
        {
          ticker: "<img src=x onerror=alert(1)>",
          decision: "Wait · <b>hack</b>",
          usable: "10%",
          bias: "Flat",
          action: "Wait",
          massive: { available: true, tone: { head: "<script>x</script>" } },
        },
      ],
    },
  });
  const html = renderBoardHtml(view);
  expect(html).not.toContain("<script>");
  expect(html).not.toContain("<img src=x");
  expect(html).toContain("&lt;script&gt;");
  expect(html).toContain("&lt;b&gt;hack&lt;/b&gt;");
});

it("empty state still shows schedule and invents no tickers (R5)", () => {
  const view = buildDeskView({
    kind: "empty",
    day: "2026-11-21",
    schedule: {
      slots: [{ slot: "07:00", status: "pending", run_id: null }],
    },
  });
  const html = renderBoardHtml(view);
  expect(html).toMatch(/07:00/);
  expect(html).toMatch(/pending/);
  expect(html).toMatch(/No successful board/i);
  expect(html).not.toMatch(/PCVX|NVDA/);
});
