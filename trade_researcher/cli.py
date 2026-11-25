"""`trade-researcher`: Trade Researcher from the command line, with no prompts."""

from __future__ import annotations

import os
import threading
import time
from datetime import date as Date, datetime

import typer
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from trade_researcher.dataflows.date_window import get_current_date
from trade_researcher.dataflows.sources import massive, social
from trade_researcher.default_config import build_default_config, setting
from trade_researcher.desk.discover import discover
from trade_researcher.desk.outlook import _REAL
from trade_researcher.desk.report import COLUMNS, LEGEND, row_cells, summary_rows, write_reports
from trade_researcher.desk.runner import run_batch
from trade_researcher.desk.watchlist import load as load_watchlist, merge_into as merge_watchlist
from trade_researcher.llm_clients.model_catalog import get_model_options

console = Console()
app = typer.Typer(name="trade-researcher", add_completion=False,
                  help="Trade Researcher: social chatter, events and market reaction, synthesized into what might happen next.")


def split_tickers(value: str) -> list[str]:
    return list(dict.fromkeys(t.strip().upper() for t in value.split(",") if t.strip()))


def run_config(provider: str | None, quick: str | None, deep: str | None) -> dict:
    """The run's config: defaults, then CATALYST_* variables, then flags.

    A provider named by flag without models gets its catalog's first quick and deep model.
    """
    config = build_default_config()
    if provider:
        config["llm_provider"] = provider.lower()
        for tier, flag in (("quick", quick), ("deep", deep)):
            if not flag:
                options = [m for _, m in get_model_options(provider, tier) if m != "custom"]
                config[f"{tier}_think_llm"] = options[0]
    if quick:
        config["quick_think_llm"] = quick
    if deep:
        config["deep_think_llm"] = deep
    return config


def _sources_line() -> str:
    reddit = "API (search, scores, comment threads)" if social.reddit_api_configured() else \
        "keyless (today's hot posts only; set REDDIT_CLIENT_ID/REDDIT_CLIENT_SECRET for more)"
    x = "on" if social.x_configured() else "off (set X_BEARER_TOKEN)"
    pace = os.getenv("MASSIVE_CALLS_PER_MINUTE") or "5"
    if massive.configured():
        hint = " — raise MASSIVE_CALLS_PER_MINUTE on a paid plan" if pace == "5" else ""
        mass = f"on ({pace} requests/min){hint}"
    else:
        mass = "off (set MASSIVE_API_KEY)"
    return (f"StockTwits: on · Reddit: {reddit} · X: {x} · Massive: {mass} · "
            "Consumer: Wikipedia pageviews + App Store chart")


def _run_slot(deep: int, parallel: int, rounds: int, save: bool, provider: str | None, quick: str | None,
              deep_model: str | None) -> None:
    from trade_researcher.desk.schedule import MT, run_due

    config = run_config(provider, quick, deep_model)

    def _scan() -> None:
        scan(deep, parallel, rounds, save, provider, quick, deep_model)

    status = run_due(datetime.now(MT), _scan, config["results_dir"])
    if status == "missed":
        console.print("[yellow]Slot missed (more than 20 minutes late). No scan.[/yellow]")
    elif status == "failed":
        console.print("[red]Scheduled scan failed. The next slot can still run.[/red]")
    elif status == "skip":
        console.print("[dim]No weekday slot is due.[/dim]")


def _install_schedule() -> None:
    import sys
    from pathlib import Path

    from trade_researcher.desk.schedule import LABEL, install_schedule

    dest = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    removed = install_schedule(dest, [sys.argv[0], "--slot"], os.getcwd())
    console.print(str(dest))
    uid = os.getuid()
    for path in removed:
        console.print(f"launchctl bootout gui/{uid}/{path.stem}")
    console.print(f"launchctl bootstrap gui/{uid} {dest}")


def _install_dashboard() -> None:
    import sys
    from pathlib import Path

    from trade_researcher.desk.schedule import DASHBOARD_LABEL, install_dashboard

    dest = Path.home() / "Library" / "LaunchAgents" / f"{DASHBOARD_LABEL}.plist"
    install_dashboard(dest, [sys.argv[0], "--dashboard"], os.getcwd())
    console.print(str(dest))
    uid = os.getuid()
    console.print(f"launchctl bootstrap gui/{uid} {dest}")
    console.print("[dim]Full detail: http://127.0.0.1:8787/detail "
                  "(also /dashboard?tab=detail). Reports stay on disk if this stops.[/dim]")


@app.command()
def main(
    tickers: str = typer.Argument(None, help="Comma-separated tickers, e.g. NVDA,PLTR; none: scan what is in play "
                                             "now and go deep on the best"),
    discover_n: int = typer.Option(0, "--discover", min=0, help="Also analyze the N stocks with the most social momentum now"),
    date: str = typer.Option(None, "--date", help="Analysis date, YYYY-MM-DD (default today)"),
    parallel: int = typer.Option(3, "--parallel", min=1, help="Tickers analyzed at the same time"),
    rounds: int = typer.Option(1, "--rounds", min=1, help="Bull/bear debate rounds"),
    save: bool = typer.Option(True, "--save/--no-save", help="Write the reports under results_dir"),
    provider: str = typer.Option(None, "--provider", help="LLM provider (default CATALYST_LLM_PROVIDER, else deepseek)"),
    quick_model: str = typer.Option(None, "--quick-model", help="Model for the analysts and debaters"),
    deep_model: str = typer.Option(None, "--deep-model", help="Model for the judge"),
    check: bool = typer.Option(False, "--check", help="Test every data source and model live, then exit"),
    watch: bool = typer.Option(False, "--watch", help="Run continuously: detect catalysts, cross-verify, report"),
    every: int = typer.Option(None, "--every", min=1, help="Minutes between watch passes (default 5 in market "
                                                            "hours, 30 outside)"),
    max_runs: int = typer.Option(10, "--max-runs", min=0, help="Full desk runs per hour at most, in watch mode"),
    once: bool = typer.Option(False, "--once", help="With --watch: one pass, wait for its desk runs, then exit"),
    review: bool = typer.Option(False, "--review", help="Check saved calls against what the stocks did, then exit"),
    dashboard: bool = typer.Option(False, "--dashboard", help="Open Trade Researcher on localhost "
                                                              "(http://127.0.0.1:8787/dashboard)"),
    deep: int = typer.Option(5, "--top", "--deep", min=1,
                             help="With no tickers: how many of the scan's best finds get a full "
                                  "desk run (default 5; --deep is an alias; the rest land in Also checked)"),
    slot: bool = typer.Option(False, "--slot", help="Run the weekday slot for now, or record it missed"),
    install_schedule: bool = typer.Option(False, "--install-schedule",
                                           help="Write the weekday LaunchAgent and print how to load it"),
    install_dashboard: bool = typer.Option(
        False, "--install-dashboard",
        help="Write a KeepAlive LaunchAgent so --dashboard starts at login"),
    temporal: bool = typer.Option(
        False, "--temporal",
        help="Run named tickers via DeskRunWorkflow (needs temporal server + worker)"),
):
    """Analyze tickers for catalysts and say what might happen next."""
    if check:
        raise typer.Exit(code=0 if check_sources(provider, quick_model, deep_model) else 1)
    if review:
        show_review()
        return
    if dashboard:
        from trade_researcher.desk.dashboard import serve

        serve()
        return
    if install_schedule:
        _install_schedule()
        return
    if install_dashboard:
        _install_dashboard()
        return
    if slot:
        _run_slot(deep, parallel, rounds, save, provider, quick_model, deep_model)
        return
    if watch:
        watch_loop(provider, quick_model, deep_model, every, max_runs, rounds, once)
        return
    if date:
        try:
            day = datetime.strptime(date.strip(), "%Y-%m-%d").date()
        except ValueError:
            console.print(f"[red]not a date: {date!r}; use YYYY-MM-DD[/red]")
            raise typer.Exit(code=1) from None
        if day > Date.today():
            console.print(f"[red]{date} is in the future[/red]")
            raise typer.Exit(code=1)
        date = day.isoformat()
    if not tickers and not discover_n:
        if date and date != get_current_date():
            console.print("[red]A scan reads what is in play now; pass tickers for a past date.[/red]")
            raise typer.Exit(code=1)
        scan(deep, parallel, rounds, save, provider, quick_model, deep_model)
        return
    run(tickers, discover_n, date, parallel, rounds, save, provider, quick_model, deep_model,
        temporal=temporal)


def run(tickers: str | None, discover_n: int, date: str | None, parallel: int, rounds: int,
        save: bool, provider: str | None, quick: str | None, deep: str | None,
        *, temporal: bool = False) -> None:
    as_of = date or get_current_date()
    names = split_tickers(tickers) if tickers else []
    config = run_config(provider, quick, deep)
    console.print(f"[bold]Trade Researcher[/bold] · {as_of} · {config['llm_provider']} "
                  f"(quick {config['quick_think_llm']}, deep {config['deep_think_llm']})")
    console.print(f"[dim]{_sources_line()}[/dim]")

    discovered = {}
    if discover_n:
        if as_of != get_current_date():
            console.print("[yellow]Discovery reads what is trending now; skipped for a past date.[/yellow]")
        else:
            for c in discover(discover_n, exclude=set(names)):
                discovered[c.ticker] = c.why
                names.append(c.ticker)
            listing = ", ".join(f"{t} ({why})" for t, why in discovered.items()) or "nothing found"
            console.print(f"Discovered: {listing}")
    watch = load_watchlist(config.get("watchlist_file"))
    if watch:
        names = merge_watchlist(names, watch)
        console.print(f"[dim]Watchlist: {', '.join(watch)}[/dim]")
    if not names:
        console.print("[red]No tickers: pass them (e.g. NVDA,PLTR) and/or --discover N.[/red]")
        return

    if temporal:
        from trade_researcher.temporal.client import start_desk_run_sync
        from trade_researcher.temporal.models import DeskRunInput

        console.print("[dim]Temporal path: DeskRunWorkflow per ticker "
                      "(server + worker must be running)[/dim]")
        for name in names:
            folder = start_desk_run_sync(
                DeskRunInput(ticker=name, as_of=as_of, results_dir=config["results_dir"]))
            console.print(f"[bold]{name}[/bold] → {folder}")
        return

    lock, started = threading.Lock(), time.monotonic()

    def on_stage(ticker: str, stage: str) -> None:
        with lock:
            console.print(f"[dim]{time.monotonic() - started:6.0f}s  {ticker:<8} {stage}[/dim]")

    results = run_batch(names, as_of, config, parallel=parallel, debate_rounds=rounds, on_stage=on_stage)
    show(results)
    if save:
        folder = write_reports(
            results, as_of, config["results_dir"], discovered, watchlist=set(watch),
            config=config, debate_rounds=rounds)
        _open(folder)
        console.print(f"\nReports: [bold]{folder}[/bold] "
                      "(summary.md, report.html, one HTML and Markdown file per ticker, run.json)")


def scan(deep: int, parallel: int, rounds: int, save: bool, provider: str | None, quick: str | None,
         deep_model: str | None) -> None:
    """Fetch what is in play across every source, verify each find, then go deep on the best few."""
    from trade_researcher.watch.loop import PLAIN, Watch

    config = run_config(provider, quick, deep_model)
    as_of = get_current_date()
    console.print(f"[bold]Trade Researcher · scan[/bold] · {as_of} · {config['llm_provider']} "
                  f"(quick {config['quick_think_llm']}, deep {config['deep_think_llm']})")
    x = "X followed accounts" if social.x_configured() else "X off"
    console.print(f"[dim]1/3 Fetching: StockTwits trending, Reddit hot posts, Massive movers and news, SEC 8-K feed, "
                  f"Trump on Truth Social, {x}; consumer: App Store climbers, Wikipedia brand spikes[/dim]")
    from trade_researcher.dataflows.sources import flow
    from trade_researcher.desk import track

    console.print(f"[dim]Track record: {track.review(config['results_dir'], as_of, flow.prices).summary()} "
                  "(trade-researcher --review for the detail)[/dim]")
    w = Watch(config, lambda *a: None, lambda *a: None, debate_rounds=rounds)
    triaged, cheap = w.scan(deep)
    if not triaged:
        console.print("Nothing in play across the sources right now" + (f" ({cheap} under $5 left out)." if cheap else "."))
        return

    deep_n = sum(why == "deep" for _, why in triaged)
    console.print(f"[dim]2/3 Checked {len(triaged) + cheap} ticker(s) against social posts, news, SEC filings, the price, "
                  f"option bets and float; {cheap} under $5 left out.[/dim]")
    console.print("[dim]A ticker gets the full analysis when something real is behind it (a filing, news, a consumer "
                  f"trend, or the price moving) and it has not already run 10%+ today. {deep_n} qualify for it below; "
                  "each takes a few minutes of model time, so at most --top of them run.[/dim]")
    table = Table(title="What's in play now — best first", box=box.SIMPLE_HEAVY)
    for col, kw in (("Ticker", {"style": "bold"}), ("Price", {"justify": "right"}), ("Today", {"justify": "right"}),
                    ("What it is", {"max_width": 26}), ("Flagged by", {"max_width": 24}),
                    ("Evidence", {"max_width": 56}), ("Decision", {"max_width": 30})):
        table.add_column(col, **kw)
    for v, why in triaged:
        style = _VERDICT_STYLE.get(v.verdict, "white")
        m = v.checks["price"].metrics
        price = f"${m['price']:,.2f}" if m.get("price") else "—"
        today = f"{m['change_pct']:+.1f}%" if m.get("change_pct") is not None else "—"
        table.add_row(v.ticker, price, today, f"[{style}]{PLAIN.get(v.verdict, v.verdict)}[/{style}]",
                      ", ".join(v.sources), v.reason,
                      "[bold green]full analysis[/bold green]" if why == "deep" else f"[dim]{why}[/dim]")
    console.print(table)
    console.print(f"[dim]Alerts log: {w.log_folder() / 'alerts.md'}[/dim]")

    chosen = {v.ticker: v for v, why in triaged if why == "deep"}
    verified = {v.ticker: v for v, _ in triaged}
    watch = load_watchlist(config.get("watchlist_file"))
    deep_names = merge_watchlist(list(chosen), watch)
    if not deep_names:
        console.print("Nothing worth a deep run: no find has a hard source or a real move behind it.")
        return
    if watch:
        console.print(f"[dim]Watchlist: {', '.join(watch)}[/dim]")
    console.print(f"[dim]3/3 Deep runs (analysts, bull/bear debate, judge) on {', '.join(deep_names)}[/dim]")
    lock, started = threading.Lock(), time.monotonic()

    def on_stage(ticker: str, stage: str) -> None:
        with lock:
            console.print(f"[dim]{time.monotonic() - started:6.0f}s  {ticker:<8} {stage}[/dim]")

    results = run_batch(deep_names, as_of, config, parallel=parallel, debate_rounds=rounds, on_stage=on_stage)
    for r in results:
        r.verification = verified.get(r.ticker)
    show(results)
    if save:
        why = {t: f"{v.verdict}: {v.reason}. Flagged by {', '.join(v.sources)}" for t, v in chosen.items()}
        for t in watch:
            why.setdefault(t, "watchlist")
        screened = [(v.ticker, PLAIN.get(v.verdict, v.verdict), reason) for v, reason in triaged if reason != "deep"]
        folder = write_reports(
            results, as_of, config["results_dir"], why, screened, watchlist=set(watch),
            config=config, debate_rounds=rounds)
        _open(folder)
        console.print(f"\nReports: [bold]{folder}[/bold] "
                      "(summary.md, report.html, one HTML and Markdown file per ticker, run.json)")


_VERDICT_STYLE = {"EARLY": "bold green", "CONSUMER": "bold cyan", "CONFIRMED": "green", "UNEXPLAINED_MOVE": "yellow", "RUMOR": "magenta",
                  "PRICED_IN": "dim", "NO_PRICE": "dim", "NOISE": "dim"}


def watch_loop(provider: str | None, quick: str | None, deep: str | None, every: int | None, max_runs: int,
               rounds: int, once: bool) -> None:
    """Detect, cross-verify and report, until stopped (Ctrl-C)."""
    from trade_researcher.watch.loop import Watch, interval_minutes, market_open

    config = run_config(provider, quick, deep)
    console.print(f"[bold]Trade Researcher · watch[/bold] · {config['llm_provider']} · market "
                  f"{'open' if market_open() else 'closed'} · every {every or interval_minutes()} min · "
                  f"up to {max_runs} desk runs/hour")
    x = "X followed accounts on" if social.x_configured() else "X off (set X_BEARER_TOKEN to follow accounts)"
    console.print(f"[dim]Detectors: StockTwits trending, Reddit hot posts, Massive movers and news, SEC 8-K feed, "
                  f"Trump on Truth Social, {x}, App Store climbers, Wikipedia brand spikes. Ctrl-C to stop.[/dim]")
    lock = threading.Lock()

    def on_alert(v, queued: bool) -> None:
        style = _VERDICT_STYLE.get(v.verdict, "white")
        with lock:
            console.print(f"[{style}]{datetime.now():%H:%M} {v.ticker:<6} {v.verdict:<16}[/{style}] "
                          f"score {v.score} · {', '.join(v.sources)} · {v.reason}")
            if queued:
                console.print(f"[dim]       → desk run queued for {v.ticker}[/dim]")
            elif v.worth_a_desk_run:
                console.print(f"[dim]       → no desk run: {max_runs} an hour already used[/dim]")

    def on_report(ticker, result, folder) -> None:
        with lock:
            card = result.outlook if result is not None else None
            if card is None:
                console.print(f"[red]       desk run for {ticker} gave no call[/red]"
                              + (f" ({result.error})" if result is not None and result.error else ""))
                return
            print_card(card, result.call.get("blip", ""))
            console.print(f"[dim]       report: {folder}[/dim]")

    def on_pass(n: int, minutes: int) -> None:
        with lock:
            console.print(f"[dim]{datetime.now():%H:%M} pass done: {n} ticker(s) checked; next in {minutes} min[/dim]")

    w = Watch(config, on_alert, on_report, max_runs_per_hour=max_runs, debate_rounds=rounds)
    console.print(f"[dim]Alerts log: {w.log_folder() / 'alerts.md'}[/dim]")
    if once:
        found = w.run_once()
        on_pass(len(found), every or interval_minutes())
        w.wait_for_runs()
        return
    try:
        w.forever(every, on_pass)
    except KeyboardInterrupt:
        console.print("\nStopped; waiting for desk runs in progress.")
        w.wait_for_runs()


def show_review() -> None:
    """The track record: how the saved calls turned out two weeks later."""
    from trade_researcher.dataflows.sources import flow
    from trade_researcher.desk import track

    config = run_config(None, None, None)
    result = track.review(config["results_dir"], get_current_date(), flow.prices)
    console.print(f"[bold]Track record[/bold] ({track.path(config['results_dir'])})")
    console.print(result.summary())
    if not result.scored:
        return
    for title, head, rows in (("By decision", ("Decision", "Calls", "Went its way %"), result.by("setup")),
                              ("By catalyst type", ("Type", "Calls", "Went its way %"), result.by("catalyst_type")),
                              ("By what flagged it", ("Source", "Calls", "Went its way %"), result.by("sources")),
                              ("Were the chances right?", ("Stated chance higher", "Calls", "Average stated",
                                                           "Actually rose %"), result.calibration())):
        table = Table(title=title, box=box.SIMPLE_HEAVY)
        for h in head:
            table.add_column(h)
        for row in rows:
            table.add_row(*(str(v) for v in row))
        console.print(table)


def check_sources(provider: str | None, quick: str | None, deep: str | None) -> bool:
    """Test every source live and print a table; True when nothing failed."""
    from trade_researcher.desk.health import run_checks

    config = run_config(provider, quick, deep)
    console.print("[bold]Trade Researcher source check[/bold] (one small live request each)")
    results = run_checks(config)
    table = Table(box=box.SIMPLE_HEAVY)
    table.add_column("Source", style="bold")
    table.add_column("Status")
    table.add_column("Detail", max_width=90)
    style = {"ok": "green", "failed": "red", "off": "yellow"}
    for c in results:
        table.add_row(c.source, f"[{style[c.status]}]{c.status}[/{style[c.status]}]", c.detail)
    console.print(table)
    failed = [c.source for c in results if c.status == "failed"]
    console.print(f"[red]Failed: {', '.join(failed)}[/red]" if failed else "[green]Every configured source answered.[/green]")
    return not failed


def print_card(card, blip: str = "") -> None:
    """One ticker's catalyst brief, section by section."""
    from rich.console import Group
    from rich.text import Text

    body = []
    for heading, lines in card.sections():
        body.append(Text(heading, style="bold cyan"))
        for line in lines:
            style = "green" if line.startswith("✔") else "dim" if line.startswith("✘") else ""
            body.append(Text(f"  {line}", style=style))
        body.append(Text(""))
    dec = card.decision
    style = _SETUP_STYLE.get(dec.setup, "yellow") if dec else "white"
    if dec:
        hype = f"hype {dec.hype_short}" + (f" {dec.velocity}×" if dec.velocity is not None else "")
        tgt = f" · target {dec.target_text()}" if dec.target is not None else ""
        usable = getattr(dec, "usable_text", None)
        chance = usable() if callable(usable) else dec.chance_text()
        raw = f" · raw {dec.p_up}%" if getattr(dec, "usable_up", None) is not None and dec.usable_up != dec.p_up else ""
        conv = f" · conv {dec.conviction}" if getattr(dec, "conviction", None) else ""
        call = f"{getattr(dec, 'display_setup', None) or dec.setup} · {chance}{raw}{conv}{tgt} · {hype}"
    else:
        call = card.signal
    title = (f"[bold]{card.ticker}[/bold]" + (f" · {card.name}" if card.name and card.name != card.ticker else "")
             + f" · [{style}]{call}[/] · evidence {_REAL[card.level].lower()} ({card.verified})")
    console.print(Panel(Group(*body[:-1]), title=title, title_align="left", border_style=style))


def _open(folder) -> None:
    """Print dashboard + folder paths; open the report page (NO_BROWSER skips the browser)."""
    from trade_researcher.desk.dashboard import home_url

    page = folder / "report.html"
    console.print(f"[bold]Folder:[/bold] {folder.resolve()}")
    console.print(f"[bold]Dashboard:[/bold] {home_url()} "
                  f"(run [bold]trade-researcher --dashboard[/bold]; "
                  f"Full detail tab lists summary.md and the other run files)")
    console.print(f"[dim]Report page:[/dim] {page}")
    if not setting("NO_BROWSER"):
        import webbrowser

        webbrowser.open(page.resolve().as_uri())


_SETUP_STYLE = {
    "Up / Setup": "bold green", "Down / Setup": "bold red",
    "Up / Wait": "yellow", "Down / Wait": "yellow", "Mixed / Wait": "yellow",
    "Up / Crowded": "bold yellow", "Down / Crowded": "bold yellow",
    "Up / No edge": "dim", "Down / No edge": "dim",
    "Flat / No edge": "dim",
    # Legacy middle-dot labels (older track / pasted text)
    "Up · Setup": "bold green", "Down · Setup": "bold red",
    "Up · Wait": "yellow", "Down · Wait": "yellow", "Mixed · Wait": "yellow",
    "Up · Crowded": "bold yellow", "Down · Crowded": "bold yellow",
    "Up · No edge": "dim", "Down · No edge": "dim",
    "Flat · No edge": "dim",
    "Bullish setup": "bold green", "Bearish setup": "bold red",
    "Wait for confirmation": "yellow", "No edge": "dim",
}


def show(results) -> None:
    rows = summary_rows(results)
    table = Table(title="Trade Researcher — strongest decision first", caption=LEGEND, box=box.SIMPLE_HEAVY)
    widths = {"#": {"justify": "right"}, "Ticker": {"style": "bold"}, "Price": {"justify": "right"},
              "Decision": {"max_width": 28}, "Usable ~2w": {}, "Raw ~2w": {},
              "Target": {"justify": "right"},
              "Hype": {}, "Talk vs usual": {}, "Hot platforms": {"justify": "right"}}
    for col in COLUMNS:
        table.add_column(col, **widths.get(col, {}))
    group = None
    for r in rows:
        dec = r["card"].decision if r["card"] else None
        setup = dec.setup if dec else "—"
        if group is not None and setup != group:
            table.add_section()
        group = setup
        cells = row_cells(r)
        style = _SETUP_STYLE.get(setup, "white")
        cells[3] = f"[{style}]{cells[3]}[/{style}]"
        table.add_row(*cells)
    console.print(table)
    console.print("[bold]In plain words[/bold]")
    for r in rows:
        if r["card"]:
            console.print(f"  [bold]{r['rank']}. {r['ticker']}[/bold] — {r['card'].plain}\n")
    for r in rows:
        if r["card"]:
            print_card(r["card"], r["blip"])
        elif r["blip"]:
            console.print(Panel(r["blip"], title=f"{r['ticker']} · {r['skew']}", title_align="left"))


if __name__ == "__main__":
    app()
