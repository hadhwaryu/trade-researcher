/**
 * GitHub state-branch fetch only (R7) — never Massive/LLM hosts.
 */
import { afterEach, expect, it, vi } from "vitest";

import { fetchRemoteDesk, normalizeGithubToken } from "../src/dashboard-fetch.ts";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function b64(obj: unknown): string {
  return btoa(JSON.stringify(obj));
}

it("normalizes pasted Bearer and quotes on the GitHub token", () => {
  expect(normalizeGithubToken('  Bearer "abc"  ')).toBe("abc");
  expect(normalizeGithubToken("'xyz'")).toBe("xyz");
});

it("loads schedule + latest board from api.github.com state branch only (R7)", async () => {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      calls.push(url);
      if (url.includes("/contents/schedule/2026-11-21.json")) {
        return new Response(
          JSON.stringify({
            encoding: "base64",
            content: b64({
              date: "2026-11-21",
              slots: [{ slot: "07:00", status: "ran", run_id: "2026-11-21_0700" }],
              latest_run_id: "2026-11-21_0700",
            }),
            size: 80,
          }),
          { status: 200 },
        );
      }
      if (url.includes("/contents/boards/latest.json")) {
        return new Response(
          JSON.stringify({
            encoding: "base64",
            content: b64({
              date: "2026-11-21",
              slot: "07:00",
              run_id: "2026-11-21_0700",
              path: "boards/2026-11-21_0700/desk.json",
            }),
            size: 40,
          }),
          { status: 200 },
        );
      }
      if (url.includes("/contents/boards/2026-11-21_0700/desk.json")) {
        return new Response(
          JSON.stringify({
            encoding: "base64",
            content: b64({ as_of: "2026-11-21", tickers: [{ ticker: "PCVX", decision: "Setup · Up", usable: "42%" }] }),
            size: 60,
          }),
          { status: 200 },
        );
      }
      return new Response("nope", { status: 404 });
    }),
  );

  const input = await fetchRemoteDesk(
    {
      CATALYST_GITHUB_STATE_TOKEN: "gh-token",
      GITHUB_REPOSITORY: "hadhwaryu/catalyst-desk",
    },
    "2026-11-21",
  );
  expect(input.kind).toBe("ok");
  if (input.kind === "ok") {
    expect(input.desk.tickers).toHaveLength(1);
  }
  expect(calls.length).toBe(3);
  for (const url of calls) {
    expect(url).toMatch(/^https:\/\/api\.github\.com\/repos\/hadhwaryu\/catalyst-desk\/contents\//);
    expect(url).toMatch(/ref=state/);
    expect(url).not.toMatch(/massive|polygon|deepseek|openai|anthropic/i);
  }
});

it("returns empty when latest board is missing (404)", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/schedule/")) {
        return new Response(
          JSON.stringify({
            encoding: "base64",
            content: b64({ date: "2026-11-21", slots: [{ slot: "07:00", status: "pending", run_id: null }] }),
            size: 40,
          }),
          { status: 200 },
        );
      }
      return new Response(JSON.stringify({ message: "Not Found" }), { status: 404 });
    }),
  );
  const input = await fetchRemoteDesk(
    { CATALYST_GITHUB_STATE_TOKEN: "gh-token", GITHUB_REPOSITORY: "hadhwaryu/catalyst-desk" },
    "2026-11-21",
  );
  expect(input.kind).toBe("empty");
});

it("prefers TRADE_RESEARCHER_GITHUB_STATE_TOKEN and still reads the old name", async () => {
  const headers: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (_input: RequestInfo | URL, init?: RequestInit) => {
      const auth = new Headers(init?.headers).get("authorization") ?? "";
      headers.push(auth);
      return new Response(JSON.stringify({ message: "Not Found" }), { status: 404 });
    }),
  );
  await fetchRemoteDesk(
    {
      TRADE_RESEARCHER_GITHUB_STATE_TOKEN: "new-gh-token",
      CATALYST_GITHUB_STATE_TOKEN: "old-gh-token",
      GITHUB_REPOSITORY: "hadhwaryu/catalyst-desk",
    },
    "2026-11-21",
  );
  expect(headers[0]).toBe("Bearer new-gh-token");

  headers.length = 0;
  await fetchRemoteDesk(
    {
      TRADE_RESEARCHER_GITHUB_STATE_TOKEN: "",
      CATALYST_GITHUB_STATE_TOKEN: "old-gh-token",
      GITHUB_REPOSITORY: "hadhwaryu/catalyst-desk",
    },
    "2026-11-21",
  );
  expect(headers[0]).toBe("Bearer old-gh-token");
});

it("fails closed when GitHub token is missing", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  const input = await fetchRemoteDesk(
    { CATALYST_GITHUB_STATE_TOKEN: "", GITHUB_REPOSITORY: "hadhwaryu/catalyst-desk" },
    "2026-11-21",
  );
  expect(input.kind).toBe("misconfigured");
  expect(fetchMock).not.toHaveBeenCalled();
});
