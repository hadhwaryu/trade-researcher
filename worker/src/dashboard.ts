/**
 * Authenticated remote desk shell (docs/features/remote-desk-board.md R6, R8, R9, R11).
 * Browser: password form → HttpOnly cookie. API/curl: Bearer token.
 * No Massive/LLM — only GitHub state-branch JSON via fetch helpers.
 */

import { fetchRemoteDesk, denverDateForNow, workerSetting } from "./dashboard-fetch.ts";
import { renderBoardHtml, renderBoardJson, renderLoginHtml } from "./dashboard-render.ts";
import { buildDeskView } from "./dashboard-view.ts";

export const DASHBOARD_CSP =
  "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'";

export const DASHBOARD_COOKIE = "catalyst_desk";
const SESSION_PAYLOAD = "catalyst-dashboard-session-v1";

export type DashboardEnv = {
  CATALYST_DASHBOARD_ACCESS_SECRET?: string;
  TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET?: string;
  CATALYST_GITHUB_STATE_TOKEN?: string;
  TRADE_RESEARCHER_GITHUB_STATE_TOKEN?: string;
  GITHUB_REPOSITORY: string;
};

export function isDashboardPath(pathname: string): boolean {
  return (
    pathname === "/" ||
    pathname === "/dashboard" ||
    pathname === "/dashboard/login" ||
    pathname === "/api/board"
  );
}

/** Constant-time-ish compare for equal-length strings (Worker-safe). */
export function timingSafeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) {
    return false;
  }
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

export function bearerMatches(header: string | null, secret: string): boolean {
  if (header === null || secret.length === 0) {
    return false;
  }
  const prefix = "Bearer ";
  if (!header.startsWith(prefix)) {
    return false;
  }
  return timingSafeEqual(header.slice(prefix.length), secret);
}

export async function sessionToken(secret: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = await crypto.subtle.sign(
    "HMAC",
    key,
    new TextEncoder().encode(SESSION_PAYLOAD),
  );
  return [...new Uint8Array(signature)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export function readCookie(header: string | null, name: string): string | null {
  if (header === null || header.length === 0) {
    return null;
  }
  for (const part of header.split(";")) {
    const trimmed = part.trim();
    const eq = trimmed.indexOf("=");
    if (eq <= 0) {
      continue;
    }
    if (trimmed.slice(0, eq) === name) {
      return trimmed.slice(eq + 1);
    }
  }
  return null;
}

export async function cookieMatches(cookieHeader: string | null, secret: string): Promise<boolean> {
  const value = readCookie(cookieHeader, DASHBOARD_COOKIE);
  if (value === null || secret.length === 0) {
    return false;
  }
  const expected = await sessionToken(secret);
  return timingSafeEqual(value, expected);
}

export async function isDashboardAuthorized(request: Request, secret: string): Promise<boolean> {
  if (bearerMatches(request.headers.get("Authorization"), secret)) {
    return true;
  }
  return cookieMatches(request.headers.get("Cookie"), secret);
}

export function dashboardSecurityHeaders(): Headers {
  const headers = new Headers();
  headers.set("Content-Security-Policy", DASHBOARD_CSP);
  headers.set("X-Content-Type-Options", "nosniff");
  headers.set("Referrer-Policy", "no-referrer");
  headers.set("X-Frame-Options", "DENY");
  headers.set("Cache-Control", "no-store");
  return headers;
}

export function dashboardUnauthorized(): Response {
  const headers = dashboardSecurityHeaders();
  headers.set("content-type", "text/plain; charset=utf-8");
  return new Response("forbidden", { status: 401, headers });
}

export function dashboardMisconfigured(): Response {
  const headers = dashboardSecurityHeaders();
  headers.set("content-type", "text/plain; charset=utf-8");
  return new Response("dashboard unavailable", { status: 503, headers });
}

export function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function loginPage(error: string | null = null, status = 200): Response {
  const headers = dashboardSecurityHeaders();
  headers.set("content-type", "text/html; charset=utf-8");
  return new Response(renderLoginHtml(error), { status, headers });
}

function passwordAccepted(password: string, secret: string): boolean {
  if (password.length !== secret.length) {
    return false;
  }
  return timingSafeEqual(password, secret);
}

export async function handleDashboardLogin(
  request: Request,
  env: DashboardEnv,
): Promise<Response> {
  const secret = workerSetting(env, "DASHBOARD_ACCESS_SECRET");
  if (secret.length === 0) {
    return dashboardMisconfigured();
  }
  let password = "";
  try {
    const form = await request.formData();
    const raw = form.get("password");
    password = typeof raw === "string" ? raw : "";
  } catch {
    return loginPage("Could not read form", 400);
  }
  if (!passwordAccepted(password, secret)) {
    return loginPage("Wrong secret", 401);
  }
  const token = await sessionToken(secret);
  const headers = dashboardSecurityHeaders();
  headers.set(
    "Set-Cookie",
    `${DASHBOARD_COOKIE}=${token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=604800`,
  );
  headers.set("Location", "/dashboard");
  return new Response(null, { status: 303, headers });
}

export async function handleDashboardRequest(
  request: Request,
  env: DashboardEnv,
  pathname: string,
): Promise<Response> {
  const secret = workerSetting(env, "DASHBOARD_ACCESS_SECRET");
  if (secret.length === 0) {
    return dashboardMisconfigured();
  }
  const authorized = await isDashboardAuthorized(request, secret);
  if (!authorized) {
    if (pathname === "/api/board") {
      return dashboardUnauthorized();
    }
    return loginPage(null, 200);
  }

  const day = denverDateForNow();
  const input = await fetchRemoteDesk(env, day);
  const view = buildDeskView(input);
  const headers = dashboardSecurityHeaders();
  if (pathname === "/api/board") {
    headers.set("content-type", "application/json; charset=utf-8");
    return new Response(renderBoardJson(view), { status: 200, headers });
  }
  headers.set("content-type", "text/html; charset=utf-8");
  return new Response(renderBoardHtml(view), { status: 200, headers });
}
