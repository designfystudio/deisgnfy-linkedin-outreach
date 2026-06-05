#!/usr/bin/env python3
"""
Designfy Studio — LinkedIn Lead Generator
CLI entry point. Run: python main.py --help
"""
import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box
from rich.text import Text

console = Console()


def _banner():
    console.print(Panel(
        "[bold cyan]Designfy Studio[/bold cyan] [white]— LinkedIn Lead Generator[/white]",
        border_style="cyan",
        padding=(0, 2),
    ))


@click.group()
def cli():
    """Designfy Studio LinkedIn Lead Generator."""
    pass


@cli.command()
@click.option("--limit", "-n", default=None, type=int, help="Max leads to find (overrides .env setting)")
def find(limit):
    """Find new LinkedIn profile URLs via DuckDuckGo."""
    _banner()
    from tools.find_leads import find_leads
    console.print("[bold]Searching LinkedIn via DuckDuckGo...[/bold]")
    try:
        urls = find_leads(limit=limit)
        for url in urls:
            console.print(f"  [green]+[/green] {url}")
        console.print(f"\n[bold green]{len(urls)} new leads added to database.[/bold green]")
    except EnvironmentError as e:
        console.print(f"[bold red]Config error:[/bold red] {e}")


@cli.command()
@click.option("--limit", "-n", default=None, type=int, help="Max leads to enrich")
def enrich(limit):
    """Enrich found leads by parsing DuckDuckGo snippet data."""
    _banner()
    from tools.enrich_leads import enrich_leads
    console.print("[bold]Enriching leads from DuckDuckGo snippets...[/bold]")
    try:
        n = enrich_leads(limit=limit)
        console.print(f"[bold green]{n} leads enriched.[/bold green]")
    except EnvironmentError as e:
        console.print(f"[bold red]Config error:[/bold red] {e}")


@cli.command()
def brand():
    """Score company websites for brand quality via BeautifulSoup + Groq."""
    _banner()
    from tools.scrape_brand import scrape_brands_for_leads
    console.print("[bold]Analysing brand quality...[/bold]")
    n = scrape_brands_for_leads()
    console.print(f"[bold green]{n} brands scored.[/bold green]")


@cli.command()
@click.option("--rescore", "-r", is_flag=True, help="Re-score leads already scored (resets un-engaged leads first)")
def score(rescore):
    """Score all enriched leads 0-100 based on fit signals."""
    _banner()
    from tools.score_leads import score_all_leads
    if rescore:
        from tools.db import reset_scoring
        n_reset = reset_scoring()
        console.print(f"[dim]Reset {n_reset} leads for re-scoring.[/dim]")
    console.print("[bold]Scoring leads...[/bold]")
    n = score_all_leads()
    console.print(f"[bold green]{n} leads scored.[/bold green]")


@cli.command()
@click.option("--yes", "-y", is_flag=True, help="Skip the confirmation prompt")
def purge(yes):
    """Delete off-ICP leads (status 'skipped') from the database."""
    _banner()
    from tools.db import delete_leads_by_status
    if not yes:
        if not click.confirm("Delete all leads with status 'skipped'?", default=True):
            console.print("[yellow]Aborted.[/yellow]")
            return
    n = delete_leads_by_status("skipped")
    console.print(f"[bold green]{n} off-ICP leads purged.[/bold green]")


@cli.command()
@click.option("--limit", "-n", default=None, type=int, help="Max leads to write messages for")
def messages(limit):
    """Generate personalised outreach messages using Groq."""
    _banner()
    from tools.generate_messages import generate_messages_for_all
    console.print("[bold]Generating outreach messages with Groq...[/bold]")
    try:
        n = generate_messages_for_all(limit=limit)
        console.print(f"[bold green]{n} leads now have outreach messages.[/bold green]")
    except EnvironmentError as e:
        console.print(f"[bold red]Config error:[/bold red] {e}")


@cli.command()
@click.option("--rebuild", is_flag=True, help="Wipe the sheet and rewrite it from the DB (drops stale/off-ICP rows)")
def sync(rebuild):
    """Push new leads to Google Sheets (or --rebuild to clean stale rows)."""
    _banner()
    try:
        if rebuild:
            from tools.sheets_sync import rebuild_sheet
            console.print("[bold]Rebuilding Google Sheet from DB (excluding skipped leads)...[/bold]")
            url, count = rebuild_sheet()
            console.print(f"[bold green]Sheet rebuilt with {count} in-ICP leads.[/bold green]")
        else:
            from tools.sheets_sync import push_new_leads
            console.print("[bold]Syncing new leads to Google Sheets...[/bold]")
            url, count = push_new_leads()
            if count == 0:
                console.print("[yellow]No new leads to sync.[/yellow]")
            else:
                console.print(f"[bold green]{count} leads pushed to Google Sheets.[/bold green]")
        console.print(f"[bold]Sheet URL:[/bold] {url}")
    except EnvironmentError as e:
        console.print(f"[bold red]Setup required:[/bold red] {e}")


@cli.command()
@click.argument("linkedin_url")
@click.option("--status", "-s",
              type=click.Choice(["new", "messaged", "replied", "converted"]),
              default="replied")
def mark(linkedin_url, status):
    """Mark a lead's status (e.g. replied, converted)."""
    from tools.db import update_lead, url_exists
    if not url_exists(linkedin_url):
        console.print(f"[red]Lead not found:[/red] {linkedin_url}")
        return
    update_lead(linkedin_url, status=status)
    console.print(f"[green]Marked[/green] {linkedin_url} as [bold]{status}[/bold]")


@cli.command()
def status():
    """Show pipeline stats and today's top leads."""
    _banner()
    from tools.db import get_stats, get_leads

    stats = get_stats()
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    table.add_column("Metric", style="bold white")
    table.add_column("Value", style="cyan")
    table.add_row("Total leads", str(stats["total"]))
    table.add_row("Enriched", str(stats["enriched"]))
    table.add_row("Scored", str(stats["scored"]))
    table.add_row("Messages generated", str(stats["messaged"]))
    table.add_row("Replied", str(stats["replied"]))
    table.add_row("Converted", str(stats["converted"]))
    table.add_row("Avg score", f"{stats['avg_score']}/100")
    console.print(table)

    top = get_leads(scored=True, limit=5)
    if top:
        console.print("\n[bold]Top 5 leads:[/bold]")
        lead_table = Table(box=box.SIMPLE, padding=(0, 1))
        lead_table.add_column("Score", style="bold cyan", width=6)
        lead_table.add_column("Name", style="white")
        lead_table.add_column("Title", style="dim")
        lead_table.add_column("Company", style="white")
        lead_table.add_column("Status", style="yellow")
        for lead in top:
            score_val = lead.get("score", 0)
            color = "green" if score_val >= 70 else ("yellow" if score_val >= 40 else "red")
            lead_table.add_row(
                f"[{color}]{score_val}[/{color}]",
                lead.get("full_name") or "—",
                (lead.get("title") or "—")[:35],
                (lead.get("company") or "—")[:25],
                lead.get("status") or "new",
            )
        console.print(lead_table)


@cli.command()
@click.option("--limit", "-n", default=None, type=int, help="Max leads per stage")
@click.pass_context
def run(ctx, limit):
    """Run the full pipeline: find → enrich → brand → score → messages → sync."""
    _banner()
    console.print("[bold cyan]Running full pipeline...[/bold cyan]\n")

    ctx.invoke(find, limit=limit)
    console.print()
    ctx.invoke(enrich, limit=limit)
    console.print()
    ctx.invoke(brand)
    console.print()
    ctx.invoke(score)
    console.print()
    ctx.invoke(messages, limit=limit)
    console.print()
    ctx.invoke(sync)
    console.print()
    ctx.invoke(status)


if __name__ == "__main__":
    cli()
