/**
 * View model: empty / ok / no invented tickers (R5); decisions from payload (R10).
 */
import { expect, it } from "vitest";

import { buildDeskView } from "../src/dashboard-view.ts";

const schedule = {
  date: "2026-11-21",
  slots: [
    { slot: "14:15", status: "pending", run_id: null },
    { slot: "07:00", status: "ran", run_id: "r1" },
    { slot: "09:00", status: "missed", run_id: null },
  ],
};

it("shows empty board with schedule when no desk (R5)", () => {
  const view = buildDeskView({ kind: "empty", day: "2026-11-21", schedule });
  expect(view.kind).toBe("empty");
  if (view.kind !== "empty") return;
  expect(view.message).toMatch(/No successful board/i);
  expect(view.slots.map((s) => s.slot)).toEqual(["07:00", "09:00", "14:15"]);
  expect(view.slots.find((s) => s.slot === "09:00")?.status).toBe("missed");
});

it("does not invent tickers from schedule alone (R5)", () => {
  const view = buildDeskView({ kind: "empty", day: "2026-11-21", schedule });
  expect(view.kind).toBe("empty");
  expect(JSON.stringify(view)).not.toMatch(/PCVX|NVDA/);
});

it("maps desk.json tickers without recomputing chance/bias/action (R10)", () => {
  const view = buildDeskView({
    kind: "ok",
    day: "2026-11-21",
    schedule,
    runId: "r1",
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
          earnings: "2026-11-03",
          trigger: "watch",
          massive: {
            available: true,
            tone: { head: "wire lean +", kind: "support" },
            shorts: { head: "SI quiet", kind: "mixed" },
            peers: { head: "lags peers", kind: "fight" },
          },
        },
      ],
    },
  });
  expect(view.kind).toBe("ok");
  if (view.kind !== "ok") return;
  expect(view.rows).toHaveLength(1);
  const row = view.rows[0];
  expect(row.ticker).toBe("PCVX");
  expect(row.decision).toBe("Setup · Up");
  expect(row.usable).toBe("42%");
  expect(row.bias).toBe("Up");
  expect(row.action).toBe("Setup");
  expect(row.chips.some((c) => c.label === "Tone" && c.head === "wire lean +")).toBe(true);
});

it("names a GitHub 403 as a Worker token Contents:Read problem", () => {
  const view = buildDeskView({
    kind: "fetch_error",
    reason: "HTTP 403",
    status: 403,
  });
  expect(view.kind).toBe("error");
  if (view.kind !== "error") return;
  expect(view.message).toMatch(/CATALYST_GITHUB_STATE_TOKEN/i);
  expect(view.message).toMatch(/Contents:\s*Read/i);
  expect(view.message).not.toMatch(/^Could not load state branch \(HTTP 403\)\.$/);
});
