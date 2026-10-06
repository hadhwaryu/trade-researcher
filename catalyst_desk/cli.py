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
from catalyst_desk.desk.report import summary_rows, write_reports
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
    return f"StockTwits: on · Reddit: {reddit} · X: {x} · Massive: {mass}"


@app.command()
def main(
    tickers: str = typer.Argument(None, help="Comma-separated tickers, e.g. NVDA,PLTR; optional with --discover"),
    discover_n: int = typer.Option(0, "--discover", min=0, help="Also analyze the N stocks with the most social momentum now"),
    date: str = typer.Option(None, "--date", help="Analysis date, YYYY-MM-DD (default today)"),
    parallel: int = typer.Option(3, "--parallel", min=1, help="Tickers analyzed at the same time"),
    rounds: int = typer.Option(1, "--rounds", min=1, help="Bull/bear debate rounds"),
    save: bool = typer.Option(True, "--save/--no-save", help="Write the reports under results_dir"),
    provider: str = typer.Option(None, "--provider", help="LLM provider (default CATALYST_LLM_PROVIDER, else deepseek)"),
    quick_model: str = typer.Option(None, "--quick-model", help="Model for the analysts and debaters"),
    deep_model: str = typer.Option(None, "--deep-model", help="Model for the Catalyst Judge"),
    check: bool = typer.Option(False, "--check", help="Test every data source and model live, then exit"),
):
    """Analyze tickers for catalysts and say what might happen next."""
    if check:
        raise typer.Exit(code=0 if check_sources(provider, quick_model, deep_model) else 1)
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


def show(results) -> None:
    rows = summary_rows(results)
    table = Table(title="Catalyst Desk — ranked by confidence-weighted expected move", box=box.SIMPLE_HEAVY)
    for col, kw in (("#", {"justify": "right"}), ("Ticker", {"style": "bold"}), ("Skew", {}),
                    ("Exp. move", {"justify": "right"}), ("P up/down", {"justify": "right"}),
                    ("Conf.", {"justify": "right"}), ("Horizon", {"justify": "right"}),
                    ("Primary catalyst", {"max_width": 40}), ("Attn", {"justify": "right"}),
                    ("Events", {"justify": "right"}), ("Flags", {"max_width": 34})):
        table.add_column(col, **kw)
    for r in rows:
        style = _SKEW_STYLE.get(r["skew"], "magenta")
        table.add_row(str(r["rank"]), r["ticker"], f"[{style}]{r['skew']}[/{style}]", r["expected_move"],
                      r["p_up_down"], str(r["confidence"]), r["horizon"], r["catalyst"], str(r["attention"]),
                      str(r["events"]), r["flags"])
    console.print(table)
    for r in rows:
        if r["blip"]:
            console.print(Panel(r["blip"], title=f"{r['ticker']} · {r['skew']}", title_align="left",
                                border_style=_SKEW_STYLE.get(r["skew"], "magenta")))


if __name__ == "__main__":
    app()
