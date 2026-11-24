/**
 * Remote desk auth + web hardening (docs/features/remote-desk-board.md R6, R8, R9, R11).
 *
 * Routes:
 *   GET  /dashboard         — HTML board (or login form)
 *   POST /dashboard/login   — form → session cookie
 *   GET  /api/board         — JSON board (Bearer or cookie)
 */
import { readFileSync } from "node:fs";

import { afterEach, expect, it, vi } from "vitest";

import { DASHBOARD_COOKIE } from "../src/dashboard.ts";
import worker from "../src/index.ts";

const DASHBOARD_SECRET = "test-catalyst-dashboard-access-secret";
const GH_TOKEN = "test-github-state-token-canary";
const MASSIVE = "massive-key-canary-not-for-worker";

type Env = {
  CATALYST_DASHBOARD_ACCESS_SECRET?: string;
  TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET?: string;
  CATALYST_GITHUB_STATE_TOKEN?: string;
  TRADE_RESEARCHER_GITHUB_STATE_TOKEN?: string;
  GITHUB_REPOSITORY: string;
};

const handler = worker as {
  fetch: (request: Request, env: Env, ctx?: ExecutionContext) => Promise<Response>;
};

function env(overrides: Partial<Env> = {}): Env {
  return {
    CATALYST_DASHBOARD_ACCESS_SECRET: DASHBOARD_SECRET,
    CATALYST_GITHUB_STATE_TOKEN: GH_TOKEN,
    GITHUB_REPOSITORY: "hadhwaryu/catalyst-desk",
    ...overrides,
  };
}

function req(path: string, headers: Record<string, string> = {}, init: RequestInit = {}): Request {
  return new Request(`https://worker.example${path}`, {
    method: "GET",
    ...init,
    headers: { ...headers, ...(init.headers as Record<string, string> | undefined) },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it("shows login form on GET /dashboard without Authorization (R11 browser path)", async () => {
  const response = await handler.fetch(req("/dashboard"), env());
  expect(response.status).toBe(200);
  const body = await response.text();
  expect(body).toMatch(/Access secret/i);
  expect(body).toMatch(/<form/i);
  expect(body).not.toMatch(/PCVX|usable|07:00/i);
});

it("rejects GET /api/board with wrong Bearer token (R6)", async () => {
  const response = await handler.fetch(
    req("/api/board", { Authorization: "Bearer wrong-token" }),
    env(),
  );
  expect(response.status).toBeGreaterThanOrEqual(401);
  expect(response.status).toBeLessThan(500);
  const body = await response.text();
  expect(body).not.toMatch(/tickers|schedule|PCVX/i);
});

it("rejects GET /api/board with no Authorization header (R6)", async () => {
  const response = await handler.fetch(req("/api/board"), env());
  expect(response.status).toBeGreaterThanOrEqual(401);
  expect(response.status).toBeLessThan(500);
  const body = await response.text();
  expect(body).not.toMatch(/tickers|schedule|PCVX/i);
});

it("never echoes env secrets in dashboard responses (R8)", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ message: "Not Found" }), { status: 404 })),
  );
  const response = await handler.fetch(
    req("/dashboard", { Authorization: `Bearer ${DASHBOARD_SECRET}` }),
    env(),
  );
  const body = await response.text();
  for (const secret of [DASHBOARD_SECRET, GH_TOKEN, MASSIVE]) {
    expect(body).not.toContain(secret);
  }
});

it("never echoes GitHub tokens on Contents auth failure (R8)", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("nope", { status: 401 })));
  const response = await handler.fetch(
    req("/dashboard", { Authorization: `Bearer ${DASHBOARD_SECRET}` }),
    env(),
  );
  expect(response.status).toBe(200);
  const body = await response.text();
  expect(body).toMatch(/HTTP 401|unavailable|error/i);
  expect(body).not.toContain(GH_TOKEN);
  expect(body).not.toContain(DASHBOARD_SECRET);
});

it("sends CSP and does not allow wide-open CORS on /dashboard (R9)", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ message: "Not Found" }), { status: 404 })),
  );
  const response = await handler.fetch(
    req("/dashboard", { Authorization: `Bearer ${DASHBOARD_SECRET}` }),
    env(),
  );
  expect(response.status).toBeLessThan(500);
  const csp = response.headers.get("Content-Security-Policy");
  expect(csp).toBeTruthy();
  expect(csp).toMatch(/default-src/i);
  expect(csp).not.toMatch(/script-src[^;]*\*/i);
  const acao = response.headers.get("Access-Control-Allow-Origin");
  expect(acao === null || acao !== "*").toBe(true);
});

it("keeps the worker name, repository, and session cookie", () => {
  const wrangler = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
  expect(wrangler).toMatch(/^name = "catalyst-desk-worker"/m);
  expect(wrangler).toContain('GITHUB_REPOSITORY = "hadhwaryu/catalyst-desk"');
  expect(DASHBOARD_COOKIE).toBe("catalyst_desk");
});

it("prefers TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET when both names are set", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ message: "Not Found" }), { status: 404 })),
  );
  const both = env({
    TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET: "new-board-secret",
    CATALYST_DASHBOARD_ACCESS_SECRET: DASHBOARD_SECRET,
  });
  const accepted = await handler.fetch(
    req("/api/board", { Authorization: "Bearer new-board-secret" }),
    both,
  );
  expect(accepted.status).not.toBe(401);
  const rejected = await handler.fetch(
    req("/api/board", { Authorization: `Bearer ${DASHBOARD_SECRET}` }),
    both,
  );
  expect(rejected.status).toBe(401);
});

it("fails closed when CATALYST_DASHBOARD_ACCESS_SECRET is missing (R11)", async () => {
  const response = await handler.fetch(
    req("/dashboard", { Authorization: "Bearer anything" }),
    env({ CATALYST_DASHBOARD_ACCESS_SECRET: "" }),
  );
  expect(response.status).toBeGreaterThanOrEqual(401);
  const body = await response.text();
  expect(body).not.toMatch(/tickers|PCVX/i);
});

it("rejects POST on /dashboard (not login) with 405", async () => {
  const response = await handler.fetch(
    req("/dashboard", { Authorization: `Bearer ${DASHBOARD_SECRET}` }, { method: "POST", body: "{}" }),
    env(),
  );
  expect(response.status).toBe(405);
  expect(response.headers.get("Content-Security-Policy")).toBeTruthy();
});

it("accepts login form POST and sets session cookie (R11)", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ message: "Not Found" }), { status: 404 })),
  );
  const login = await handler.fetch(
    new Request("https://worker.example/dashboard/login", {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: `password=${encodeURIComponent(DASHBOARD_SECRET)}`,
    }),
    env(),
  );
  expect(login.status).toBe(303);
  expect(login.headers.get("Location")).toBe("/dashboard");
  const setCookie = login.headers.get("Set-Cookie") ?? "";
  expect(setCookie).toMatch(/catalyst_desk=/);
  expect(setCookie).toMatch(/HttpOnly/i);
  expect(setCookie).toMatch(/Secure/i);
  expect(setCookie).not.toContain(DASHBOARD_SECRET);

  const cookie = setCookie.split(";")[0] ?? "";
  const desk = await handler.fetch(req("/dashboard", { Cookie: cookie }), env());
  expect(desk.status).toBe(200);
  const body = await desk.text();
  expect(body).toMatch(/Catalyst|Remote desk|Signal board/i);
  expect(body).not.toContain(DASHBOARD_SECRET);
});

it("rejects wrong password on login form", async () => {
  const response = await handler.fetch(
    new Request("https://worker.example/dashboard/login", {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: "password=wrong",
    }),
    env(),
  );
  expect(response.status).toBe(401);
  const body = await response.text();
  expect(body).toMatch(/Wrong secret/i);
  expect(response.headers.get("Set-Cookie")).toBeNull();
});
