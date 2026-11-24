/**
 * Load schedule + desk.json from the GitHub `state` branch (Contents API only).
 * Never calls Massive, LLMs, or other vendors.
 */

import type { DeskFetchInput } from "./dashboard-view.ts";

export const DESK_JSON_MAX_BYTES = 512 * 1024;
export const DESK_FETCH_TIMEOUT_MS = 8_000;

export type DeskFetchEnv = {
  CATALYST_GITHUB_STATE_TOKEN?: string;
  TRADE_RESEARCHER_GITHUB_STATE_TOKEN?: string;
  GITHUB_REPOSITORY: string;
};

/** Non-empty TRADE_RESEARCHER_<suffix>, else CATALYST_<suffix>. Empty counts as unset. */
export function workerSetting(env: object, suffix: string): string {
  const bag = env as Record<string, string | undefined>;
  const preferred = bag[`TRADE_RESEARCHER_${suffix}`];
  if (preferred) {
    return preferred;
  }
  return bag[`CATALYST_${suffix}`] ?? "";
}

/** Strip paste accidents: Bearer prefix, quotes, whitespace. Never log the value. */
export function normalizeGithubToken(raw: string): string {
  let token = raw.trim();
  if (token.length >= 7 && token.slice(0, 7).toLowerCase() === "bearer ") {
    token = token.slice(7).trim();
  }
  if (
    (token.startsWith('"') && token.endsWith('"')) ||
    (token.startsWith("'") && token.endsWith("'"))
  ) {
    token = token.slice(1, -1).trim();
  }
  return token;
}

/** America/Denver calendar date YYYY-MM-DD for "today" on the remote board. */
export function denverDateForNow(nowMs: number = Date.now()): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Denver",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(nowMs));
}

function contentsUrl(repo: string, path: string): string {
  return `https://api.github.com/repos/${repo}/contents/${path}?ref=state`;
}

async function fetchContentsJson(
  env: DeskFetchEnv,
  path: string,
  token: string,
): Promise<{ ok: true; json: unknown } | { ok: false; status: number; reason: string }> {
  const url = contentsUrl(env.GITHUB_REPOSITORY, path);
  if (!url.startsWith("https://api.github.com/repos/")) {
    return { ok: false, status: 0, reason: "bad_host" };
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), DESK_FETCH_TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(url, {
      headers: {
        authorization: `Bearer ${token}`,
        accept: "application/vnd.github+json",
      },
      signal: controller.signal,
    });
  } catch {
    clearTimeout(timer);
    return { ok: false, status: 0, reason: "network" };
  }
  clearTimeout(timer);
  if (response.status === 404) {
    return { ok: false, status: 404, reason: "not_found" };
  }
  if (!response.ok) {
    return { ok: false, status: response.status, reason: `HTTP ${response.status}` };
  }
  let payload: { content?: string; encoding?: string; size?: number };
  try {
    payload = (await response.json()) as { content?: string; encoding?: string; size?: number };
  } catch {
    return { ok: false, status: response.status, reason: "bad_json" };
  }
  if (typeof payload.size === "number" && payload.size > DESK_JSON_MAX_BYTES) {
    return { ok: false, status: 413, reason: "too_large" };
  }
  const encoding = payload.encoding ?? "base64";
  if (encoding !== "base64" || typeof payload.content !== "string") {
    return { ok: false, status: response.status, reason: "bad_encoding" };
  }
  let text: string;
  try {
    text = atob(payload.content.replaceAll("\n", ""));
  } catch {
    return { ok: false, status: response.status, reason: "bad_base64" };
  }
  if (text.length > DESK_JSON_MAX_BYTES) {
    return { ok: false, status: 413, reason: "too_large" };
  }
  try {
    return { ok: true, json: JSON.parse(text) };
  } catch {
    return { ok: false, status: response.status, reason: "bad_json" };
  }
}

export async function fetchRemoteDesk(env: DeskFetchEnv, day: string): Promise<DeskFetchInput> {
  const token = normalizeGithubToken(workerSetting(env, "GITHUB_STATE_TOKEN"));
  if (token.length === 0) {
    return { kind: "misconfigured", reason: "missing_github_token" };
  }

  const scheduleRes = await fetchContentsJson(env, `schedule/${day}.json`, token);
  let schedule: unknown = null;
  if (scheduleRes.ok) {
    schedule = scheduleRes.json;
  } else if (scheduleRes.status !== 404 && scheduleRes.reason !== "not_found") {
    return { kind: "fetch_error", reason: scheduleRes.reason, status: scheduleRes.status };
  }

  const latestRes = await fetchContentsJson(env, "boards/latest.json", token);
  if (!latestRes.ok) {
    if (latestRes.status === 404 || latestRes.reason === "not_found") {
      return { kind: "empty", day, schedule };
    }
    return { kind: "fetch_error", reason: latestRes.reason, status: latestRes.status };
  }

  const latest = latestRes.json as { path?: string; run_id?: string; date?: string };
  const boardPath =
    typeof latest.path === "string" && latest.path.startsWith("boards/")
      ? latest.path
      : latest.run_id
        ? `boards/${latest.run_id}/desk.json`
        : null;
  if (!boardPath || boardPath.includes("..") || !boardPath.endsWith("desk.json")) {
    return { kind: "empty", day, schedule };
  }

  const deskRes = await fetchContentsJson(env, boardPath, token);
  if (!deskRes.ok) {
    if (deskRes.status === 404 || deskRes.reason === "not_found") {
      return { kind: "empty", day, schedule };
    }
    return { kind: "fetch_error", reason: deskRes.reason, status: deskRes.status };
  }
  if (typeof deskRes.json !== "object" || deskRes.json === null || Array.isArray(deskRes.json)) {
    return { kind: "invalid", day, schedule };
  }

  return {
    kind: "ok",
    day,
    schedule,
    desk: deskRes.json as Record<string, unknown>,
    runId: typeof latest.run_id === "string" ? latest.run_id : null,
  };
}
