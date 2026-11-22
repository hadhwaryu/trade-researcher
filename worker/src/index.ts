/**
 * Trade Researcher remote Worker: authenticated read-only board from the `state` branch.
 */

import {
  dashboardSecurityHeaders,
  handleDashboardLogin,
  handleDashboardRequest,
  isDashboardPath,
  type DashboardEnv,
} from "./dashboard.ts";

export type Env = DashboardEnv;

const worker = {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const pathname = url.pathname.replace(/\/+$/, "") || "/";

    if (!isDashboardPath(pathname) && pathname !== "/") {
      const headers = dashboardSecurityHeaders();
      headers.set("content-type", "text/plain; charset=utf-8");
      return new Response("not found", { status: 404, headers });
    }

    if (pathname === "/dashboard/login") {
      if (request.method !== "POST") {
        const headers = dashboardSecurityHeaders();
        headers.set("content-type", "text/plain; charset=utf-8");
        return new Response("method not allowed", { status: 405, headers });
      }
      return handleDashboardLogin(request, env);
    }

    const boardPath = pathname === "/" ? "/dashboard" : pathname;
    if (boardPath === "/dashboard" || boardPath === "/api/board") {
      if (request.method !== "GET") {
        const headers = dashboardSecurityHeaders();
        headers.set("content-type", "text/plain; charset=utf-8");
        return new Response("method not allowed", { status: 405, headers });
      }
      return handleDashboardRequest(request, env, boardPath);
    }

    const headers = dashboardSecurityHeaders();
    headers.set("content-type", "text/plain; charset=utf-8");
    return new Response("not found", { status: 404, headers });
  },
};

export default worker;
