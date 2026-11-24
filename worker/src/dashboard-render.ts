/**
 * Escaped HTML / JSON for the remote command board (R4, R5, R8, R10).
 */

import { escapeHtml } from "./dashboard.ts";
import type { BoardRowView, DeskView, SlotView } from "./dashboard-view.ts";

const STYLES = `
:root {
  --bg: #f3f2ee;
  --paper: #fffcf8;
  --ink: #141413;
  --muted: #3c3c39;
  --line: #d4d3cd;
  --brand: #c62828;
  --accent: var(--brand);
  --chip: #e7e6e0;
  --gap: #5c5b56;
  --on-accent: #f7f4ee;
}
* { box-sizing: border-box; }
html, body { overflow-x: clip; }
body {
  margin: 0; min-height: 100vh; color: var(--ink);
  font-family: "Source Serif 4", "Iowan Old Style", Georgia, serif;
  background: var(--bg);
}
main { max-width: 56rem; margin: 0 auto; padding: 2.5rem 1.25rem 3.5rem; }
.brand { font-size: 0.72rem; color: var(--accent); margin: 0; }
h1 { font-weight: 500; font-size: 1.85rem; margin: 0.55rem 0 1rem; }
.muted { color: var(--muted); }
.schedule {
  display: flex; flex-wrap: wrap; gap: 0.55rem 1rem;
  border-top: 1px solid var(--line); border-bottom: 1px solid var(--line);
  padding: 0.75rem 0; margin: 0 0 1.25rem; font-variant-numeric: tabular-nums;
}
.schedule span { color: var(--muted); }
.schedule strong { color: var(--ink); font-weight: 560; }
h2 { font-size: 0.78rem; color: var(--muted); font-weight: 560; margin: 1.5rem 0 0.65rem; }
table { width: 100%; border-collapse: collapse; font-size: 0.92rem; font-variant-numeric: tabular-nums; }
th { text-align: left; color: var(--muted); font-weight: 500; padding: 0.35rem 0.4rem 0.45rem 0; border-bottom: 1px solid var(--line); }
td { padding: 0.55rem 0.4rem 0.55rem 0; border-bottom: 1px solid var(--line); vertical-align: top; }
.ticker { font-weight: 600; letter-spacing: 0.02em; }
.chips { display: flex; flex-wrap: wrap; gap: 0.3rem; }
.chip {
  display: inline-block; background: var(--chip); border: 1px solid var(--line);
  border-radius: 3px; padding: 0.12rem 0.35rem; font-size: 0.78rem; color: var(--ink);
}
.chip.gap { color: var(--gap); }
.empty { margin: 1rem 0; color: var(--muted); }
label { display: block; font-size: 0.85rem; color: var(--muted); margin-bottom: 0.35rem; }
input[type=password] {
  width: 100%; max-width: 22rem; padding: 0.65rem 0.7rem; border-radius: 4px;
  border: 1px solid var(--line); background: var(--paper); color: var(--ink); font-size: 1rem; margin-bottom: 0.85rem;
}
input[type=password]:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
button {
  padding: 0.65rem 1rem; border: 0; border-radius: 4px;
  background: var(--accent); color: var(--on-accent); font-size: 0.95rem; cursor: pointer;
}
button:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
`;

function shell(title: string, body: string): string {
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>${escapeHtml(title)}</title>
<style>${STYLES}</style>
</head>
<body>
<main>
<p class="brand">Trade Researcher</p>
${body}
</main>
</body>
</html>`;
}

function renderSchedule(slots: SlotView[]): string {
  if (slots.length === 0) {
    return `<div class="schedule"><span>Schedule · no slots published yet</span></div>`;
  }
  return `<div class="schedule">${slots
    .map(
      (s) =>
        `<span><strong>${escapeHtml(s.slot)}</strong> · ${escapeHtml(s.status)}</span>`,
    )
    .join("")}</div>`;
}

function renderChips(row: BoardRowView): string {
  return `<div class="chips">${row.chips
    .map(
      (c) =>
        `<span class="chip${c.gap ? " gap" : ""}">${escapeHtml(c.label)} ${escapeHtml(c.head)}</span>`,
    )
    .join("")}</div>`;
}

function renderRows(rows: BoardRowView[]): string {
  const body = rows
    .map(
      (r) => `<tr>
  <td>${escapeHtml(r.rank)}</td>
  <td class="ticker">${escapeHtml(r.ticker)}</td>
  <td>${escapeHtml(r.price)}</td>
  <td>${escapeHtml(r.today)}</td>
  <td>${escapeHtml(r.decision)}</td>
  <td>${escapeHtml(r.usable)}</td>
  <td>${escapeHtml(r.bias)}</td>
  <td>${escapeHtml(r.action)}</td>
  <td>${renderChips(r)}</td>
</tr>`,
    )
    .join("");
  return `<table>
<thead><tr>
<th>#</th><th>Ticker</th><th>Price</th><th>Today</th><th>Decision</th><th>Usable</th><th>Bias</th><th>Action</th><th>Massive</th>
</tr></thead>
<tbody>${body}</tbody>
</table>`;
}

export function renderLoginHtml(error: string | null = null): string {
  const err =
    error === null
      ? ""
      : `<p class="muted" data-state="error">${escapeHtml(error)}</p>`;
  return shell(
    "Trade Researcher · Remote desk",
    `<h1>Remote desk</h1>
<p class="muted">Enter your dashboard access secret to view today’s schedule and signal board.</p>
${err}
<form method="post" action="/dashboard/login" autocomplete="current-password">
  <label for="password">Access secret</label>
  <input id="password" name="password" type="password" required autofocus />
  <button type="submit">Open board</button>
</form>`,
  );
}

export function renderBoardHtml(view: DeskView): string {
  if (view.kind === "error") {
    return shell(
      "Trade Researcher · Remote desk",
      `<h1>Remote desk</h1>
${renderSchedule(view.slots)}
<p class="empty">${escapeHtml(view.message)}</p>`,
    );
  }
  if (view.kind === "empty") {
    return shell(
      "Trade Researcher · Remote desk",
      `<h1>Remote desk</h1>
<p class="muted">${escapeHtml(view.day || "—")}</p>
${renderSchedule(view.slots)}
<h2>Signal board</h2>
<p class="empty">${escapeHtml(view.message)}</p>`,
    );
  }
  const run = view.runId ? ` · run ${escapeHtml(view.runId)}` : "";
  return shell(
    "Trade Researcher · Remote desk",
    `<h1>Remote desk</h1>
<p class="muted">${escapeHtml(view.day)}${run}</p>
${renderSchedule(view.slots)}
<h2>Signal board</h2>
${renderRows(view.rows)}`,
  );
}

export function renderBoardJson(view: DeskView): string {
  return JSON.stringify(view);
}
