"""One pass through the localhost desk: open it and read the latest report."""

import socket
import threading
from http.server import ThreadingHTTPServer

import pytest
from playwright.sync_api import expect, sync_playwright

from trade_researcher.desk import dashboard


@pytest.mark.e2e
def test_dashboard_shows_the_latest_report(tmp_path):
    root = tmp_path / "reports"
    run = root / "catalyst" / "2026-10-08_120000"
    run.mkdir(parents=True)
    (run / "report.html").write_text(
        "<html><body><h1 id='lead'>Sample desk report</h1></body></html>", encoding="utf-8")
    (run / "run.json").write_text("[]", encoding="utf-8")

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    dashboard.DashboardHandler.root = root / "catalyst"
    server = ThreadingHTTPServer(("127.0.0.1", port), dashboard.DashboardHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{port}/trade-researcher", wait_until="domcontentloaded")
            expect(page.frame_locator("iframe").locator("#lead")).to_have_text("Sample desk report")
            browser.close()
    finally:
        server.shutdown()
