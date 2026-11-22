/**
 * Pure view model from published schedule + desk.json (no recomputation of chance/bias/action).
 */

export type CueChip = { label: string; head: string; gap: boolean };

export type BoardRowView = {
  rank: string;
  ticker: string;
  price: string;
  today: string;
  decision: string;
  usable: string;
  bias: string;
  action: string;
  why: string;
  chips: CueChip[];
};

export type SlotView = { slot: string; status: string };

export type DeskView =
  | {
      kind: "ok";
      day: string;
      runId: string | null;
      slots: SlotView[];
      rows: BoardRowView[];
    }
  | {
      kind: "empty";
      day: string;
      slots: SlotView[];
      message: string;
    }
  | {
      kind: "error";
      day: string;
      slots: SlotView[];
      message: string;
    };

export type DeskFetchInput =
  | { kind: "ok"; day: string; schedule: unknown; desk: Record<string, unknown>; runId: string | null }
  | { kind: "empty"; day: string; schedule: unknown }
  | { kind: "invalid"; day: string; schedule: unknown }
  | { kind: "fetch_error"; reason: string; status?: number }
  | { kind: "misconfigured"; reason: string };

function asString(value: unknown, fallback = "—"): string {
  if (value === null || value === undefined) {
    return fallback;
  }
  const s = String(value).trim();
  return s.length === 0 ? fallback : s;
}

function cueHead(cue: unknown): string {
  if (!cue || typeof cue !== "object") {
    return "—";
  }
  const head = (cue as { head?: unknown }).head;
  return asString(head, "—");
}

function parseSlots(schedule: unknown): SlotView[] {
  if (!schedule || typeof schedule !== "object") {
    return [];
  }
  const slots = (schedule as { slots?: unknown }).slots;
  if (!Array.isArray(slots)) {
    return [];
  }
  const out: SlotView[] = [];
  for (const row of slots) {
    if (!row || typeof row !== "object") {
      continue;
    }
    const slot = asString((row as { slot?: unknown }).slot, "");
    const status = asString((row as { status?: unknown }).status, "pending");
    if (!slot) {
      continue;
    }
    if (!["ran", "missed", "failed", "pending"].includes(status)) {
      continue;
    }
    out.push({ slot, status });
  }
  out.sort((a, b) => a.slot.localeCompare(b.slot));
  return out;
}

function rowFromTicker(raw: Record<string, unknown>): BoardRowView {
  const massive = (raw.massive && typeof raw.massive === "object"
    ? (raw.massive as Record<string, unknown>)
    : {}) as Record<string, unknown>;
  const available = Boolean(massive.available);
  const rel = asString(raw.rel_volume, "—");
  const ret5 = asString(raw.ret_5d, "—");
  const ret20 = asString(raw.ret_20d, "—");
  const earn = asString(raw.earnings, "—");
  const trigger = asString(raw.trigger, "—");
  const chips: CueChip[] = [
    { label: "Rel vol", head: rel, gap: rel === "—" },
    { label: "5D", head: ret5, gap: ret5 === "—" },
    { label: "20D", head: ret20, gap: ret20 === "—" },
    { label: "Earn", head: earn, gap: earn === "—" },
    { label: "Trigger", head: trigger, gap: trigger === "—" },
    { label: "Tone", head: cueHead(massive.tone), gap: !available || cueHead(massive.tone) === "—" },
    { label: "Shorts", head: cueHead(massive.shorts), gap: !available || cueHead(massive.shorts) === "—" },
    { label: "Peers", head: cueHead(massive.peers), gap: !available || cueHead(massive.peers) === "—" },
  ];
  return {
    rank: asString(raw.rank, "—"),
    ticker: asString(raw.ticker, "—"),
    price: asString(raw.price, "—"),
    today: asString(raw.today, "—"),
    decision: asString(raw.decision, "—"),
    usable: asString(raw.usable, "—"),
    bias: asString(raw.bias, "—"),
    action: asString(raw.action, "—"),
    why: asString(raw.why, "—"),
    chips,
  };
}

export function buildDeskView(input: DeskFetchInput): DeskView {
  if (input.kind === "misconfigured") {
    return {
      kind: "error",
      day: "",
      slots: [],
      message: "Dashboard misconfigured (missing GitHub token).",
    };
  }
  if (input.kind === "fetch_error") {
    const status = input.status;
    if (status === 401 || status === 403) {
      return {
        kind: "error",
        day: "",
        slots: [],
        message:
          "GitHub blocked reading the state branch (HTTP " +
          String(status) +
          "). Re-put Worker secret CATALYST_GITHUB_STATE_TOKEN with a PAT that has Contents: Read on this repo (no quotes, no Bearer), then hard-refresh.",
      };
    }
    const detail = status ? `HTTP ${status}` : input.reason;
    return {
      kind: "error",
      day: "",
      slots: [],
      message: `Could not load state branch (${detail}).`,
    };
  }

  const slots = parseSlots(input.schedule);
  if (input.kind === "empty" || input.kind === "invalid") {
    return {
      kind: "empty",
      day: input.day,
      slots,
      message:
        input.kind === "invalid"
          ? "Published board JSON was invalid."
          : "No successful board yet for this session.",
    };
  }

  const tickers = Array.isArray(input.desk.tickers) ? input.desk.tickers : [];
  const rows: BoardRowView[] = [];
  for (const t of tickers) {
    if (!t || typeof t !== "object") {
      continue;
    }
    rows.push(rowFromTicker(t as Record<string, unknown>));
  }

  if (rows.length === 0) {
    return {
      kind: "empty",
      day: input.day,
      slots,
      message: "No successful board yet for this session.",
    };
  }

  return {
    kind: "ok",
    day: input.day,
    runId: input.runId,
    slots,
    rows,
  };
}
