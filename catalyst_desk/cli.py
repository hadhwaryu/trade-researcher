"""`catalyst`: the Catalyst Desk from the command line, with no prompts."""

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

from catalyst_desk.dataflows.date_window import get_current_date
from catalyst_desk.dataflows.sources import massive, social
from catalyst_desk.default_config import build_default_config
from catalyst_desk.desk.discover import discover
from catalyst_desk.desk.report import LEGEND, summary_rows, write_reports
from catalyst_desk.desk.runner import run_batch
from catalyst_desk.llm_clients.model_catalog import get_model_options

console = Console()
app = typer.Typer(name="catalyst", add_completion=False,
                  help="Catalyst Desk: social chatter, events and market reaction, synthesized into what might happen next.")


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
    mass = f"on ({pace} requests/min)" if massive.configured() else "off (set MASSIVE_API_KEY)"
    return (f"StockTwits: on · Reddit: {reddit} · X: {x} · Massive: {mass} · "
            "Consumer: Wikipedia pageviews + App Store chart")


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
    deep_model: str = typer.Option(None, "--deep-model", help="Model for the Catalyst Judge"),
    check: bool = typer.Option(False, "--check", help="Test every data source and model live, then exit"),
    watch: bool = typer.Option(False, "--watch", help="Run continuously: detect catalysts, cross-verify, report"),
    every: int = typer.Option(None, "--every", min=1, help="Minutes between watch passes (default 5 in market "
                                                            "hours, 30 outside)"),
    max_runs: int = typer.Option(10, "--max-runs", min=0, help="Full desk runs per hour at most, in watch mode"),
    once: bool = typer.Option(False, "--once", help="With --watch: one pass, wait for its desk runs, then exit"),
    deep: int = typer.Option(5, "--deep", min=1, help="With no tickers: how many of the scan's finds get a full "
                                                      "desk run"),
):
    """Analyze tickers for catalysts and say what might happen next."""
    if check:
        raise typer.Exit(code=0 if check_sources(provider, quick_model, deep_model) else 1)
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
    run(tickers, discover_n, date, parallel, rounds, save, provider, quick_model, deep_model)


def run(tickers: str | None, discover_n: int, date: str | None, parallel: int, rounds: int,
        save: bool, provider: str | None, quick: str | None, deep: str | None) -> None:
    as_of = date or get_current_date()
    names = split_tickers(tickers) if tickers else []
    config = run_config(provider, quick, deep)
    console.print(f"[bold]Catalyst Desk[/bold] · {as_of} · {config['llm_provider']} "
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
    if not names:
        console.print("[red]No tickers: pass them (e.g. NVDA,PLTR) and/or --discover N.[/red]")
        return

    lock, started = threading.Lock(), time.monotonic()

    def on_stage(ticker: str, stage: str) -> None:
        with lock:
            console.print(f"[dim]{time.monotonic() - started:6.0f}s  {ticker:<8} {stage}[/dim]")

    results = run_batch(names, as_of, config, parallel=parallel, debate_rounds=rounds, on_stage=on_stage)
    show(results)
    if save:
        folder = write_reports(results, as_of, config["results_dir"], discovered)
        console.print(f"\nReports: [bold]{folder}[/bold] (summary.md, one file per ticker, run.json)")


def scan(deep: int, parallel: int, rounds: int, save: bool, provider: str | None, quick: str | None,
         deep_model: str | None) -> None:
    """Fetch what is in play across every source, verify each find, then go deep on the best few."""
    from catalyst_desk.watch.loop import Watch

    config = run_config(provider, quick, deep_model)
    as_of = get_current_date()
    console.print(f"[bold]Catalyst Desk · scan[/bold] · {as_of} · {config['llm_provider']} "
                  f"(quick {config['quick_think_llm']}, deep {config['deep_think_llm']})")
    x = "X followed accounts" if social.x_configured() else "X off"
    console.print(f"[dim]1/3 Fetching: StockTwits trending, Reddit hot posts, Massive movers and news, SEC 8-K feed, "
                  f"Trump on Truth Social, {x}; consumer: App Store climbers, Wikipedia brand spikes[/dim]")
    w = Watch(config, lambda *a: None, lambda *a: None, debate_rounds=rounds)
    triaged = w.scan(deep)
    if not triaged:
        console.print("Nothing in play across the sources right now.")
        return

    console.print(f"[dim]2/3 Cross-verified {len(triaged)} ticker(s) against social, news, filings, price, "
                  f"options and float[/dim]")
    table = Table(title="In play now — best first", box=box.SIMPLE_HEAVY)
    for col, kw in (("Ticker", {"style": "bold"}), ("Verdict", {}), ("Score", {"justify": "right"}),
                    ("Flagged by", {"max_width": 28}), ("Why", {"max_width": 60}), ("Next", {})):
        table.add_column(col, **kw)
    for v, why in triaged:
        style = _VERDICT_STYLE.get(v.verdict, "white")
        table.add_row(v.ticker, f"[{style}]{v.verdict}[/{style}]", str(v.score), ", ".join(v.sources), v.reason,
                      "[bold green]deep run[/bold green]" if why == "deep" else f"[dim]{why}[/dim]")
    console.print(table)
    console.print(f"[dim]Alerts log: {w.log_folder() / 'alerts.md'}[/dim]")

    chosen = {v.ticker: v for v, why in triaged if why == "deep"}
    if not chosen:
        console.print("Nothing worth a deep run: no find has a hard source or a real move behind it.")
        return
    console.print(f"[dim]3/3 Deep runs (analysts, bull/bear debate, judge) on {', '.join(chosen)}[/dim]")
    lock, started = threading.Lock(), time.monotonic()

    def on_stage(ticker: str, stage: str) -> None:
        with lock:
            console.print(f"[dim]{time.monotonic() - started:6.0f}s  {ticker:<8} {stage}[/dim]")

    results = run_batch(list(chosen), as_of, config, parallel=parallel, debate_rounds=rounds, on_stage=on_stage)
    for r in results:
        r.verification = chosen.get(r.ticker)
    show(results)
    if save:
        why = {t: f"{v.verdict}: {v.reason}. Flagged by {', '.join(v.sources)}" for t, v in chosen.items()}
        folder = write_reports(results, as_of, config["results_dir"], why)
        console.print(f"\nReports: [bold]{folder}[/bold] (summary.md, one file per ticker, run.json)")


_VERDICT_STYLE = {"EARLY": "bold green", "CONSUMER": "bold cyan", "CONFIRMED": "green", "UNEXPLAINED_MOVE": "yellow", "RUMOR": "magenta",
                  "PRICED_IN": "dim", "NO_PRICE": "dim", "NOISE": "dim"}


def watch_loop(provider: str | None, quick: str | None, deep: str | None, every: int | None, max_runs: int,
               rounds: int, once: bool) -> None:
    """Detect, cross-verify and report, until stopped (Ctrl-C)."""
    from catalyst_desk.watch.loop import Watch, interval_minutes, market_open

    config = run_config(provider, quick, deep)
    console.print(f"[bold]Catalyst Desk · watch[/bold] · {config['llm_provider']} · market "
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


def check_sources(provider: str | None, quick: str | None, deep: str | None) -> bool:
    """Test every source live and print a table; True when nothing failed."""
    from catalyst_desk.desk.health import run_checks

    config = run_config(provider, quick, deep)
    console.print("[bold]Catalyst Desk source check[/bold] (one small live request each)")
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


_SKEW_STYLE = {"Bullish": "green", "Bearish": "red", "Two-sided": "yellow", "Neutral": "white"}
_RATING_STYLE = {"Strong setup": "bold green", "Good setup": "green", "Speculative": "magenta",
                 "Real catalyst, no clear edge": "yellow", "Weak": "dim"}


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
    rating = _RATING_STYLE.get(card.rating, "white")
    title = (f"[bold]{card.ticker}[/bold]" + (f" · {card.name}" if card.name and card.name != card.ticker else "")
             + f" · [{_SKEW_STYLE.get(card.direction, 'magenta')}]{card.direction.upper()}[/] · "
               f"[{rating}]{card.rating}[/] · Verified {card.verified} ({card.level}) · Edge {card.edge}")
    console.print(Panel(Group(*body[:-1]), title=title, title_align="left",
                        border_style=_SKEW_STYLE.get(card.direction, "magenta")))


def show(results) -> None:
    rows = summary_rows(results)
    table = Table(title="Catalyst Desk — best first", caption=LEGEND, box=box.SIMPLE_HEAVY)
    for col, kw in (("#", {"justify": "right"}), ("Ticker", {"style": "bold"}), ("Catalyst", {"max_width": 42}),
                    ("Rating", {}), ("Story real?", {}), ("Lean", {}), ("Next few days", {}),
                    ("Into catalyst", {}), ("By", {})):
        table.add_column(col, **kw)
    for r in rows:
        style = _SKEW_STYLE.get(r["skew"], "magenta")
        table.add_row(str(r["rank"]), r["ticker"], r["headline"],
                      f"[{_RATING_STYLE.get(r['rating'], 'white')}]{r['rating']}[/]", r["verified"], r["edge"],
                      r["next"], f"[{style}]{r['skew']}[/{style}] {r['odds']}", r["by"])
    console.print(table)
    for r in rows:
        if r["card"]:
            print_card(r["card"], r["blip"])
        elif r["blip"]:
            console.print(Panel(r["blip"], title=f"{r['ticker']} · {r['skew']}", title_align="left"))


if __name__ == "__main__":
    app()
