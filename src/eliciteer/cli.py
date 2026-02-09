"""Click CLI commands for the Eliciteer CLI."""

from __future__ import annotations

import json
import sys
from typing import Any

import click
from rich.console import Console

from eliciteer.client import EliciteerClient
from eliciteer.config import Config, save_config
from eliciteer.exceptions import (
    EliciteerError,
    NotFoundError,
)

# Rich console for human-friendly output (stderr when piping JSON)
_console: Console | None = None


def _get_console(output_format: str) -> Console:
    global _console
    if _console is None:
        _console = Console(stderr=(output_format == "json"))
    return _console


def _print_json(data: Any) -> None:
    """Print JSON to stdout for machine consumption."""
    click.echo(json.dumps(data, indent=2))


def _handle_error(err: EliciteerError, output_format: str) -> None:
    """Print a user-friendly error message and exit."""
    if output_format == "json":
        _print_json({"error": str(err)})
    else:
        console = _get_console(output_format)
        console.print(f"[bold red]Error:[/bold red] {err}")
    sys.exit(1)


@click.group()
@click.option("--api-key", envvar="ELICITEER_API_KEY", default=None, help="API key for authentication.")
@click.option("--base-url", envvar="ELICITEER_BASE_URL", default=None, help="API base URL.")
@click.option("-o", "--output", "output_format", type=click.Choice(["text", "json"]), default="text", help="Output format.")
@click.pass_context
def main(ctx: click.Context, api_key: str | None, base_url: str | None, output_format: str) -> None:
    """eliciteer — Ask a Human. Create AI-powered interviews from the CLI."""
    ctx.ensure_object(dict)
    config = Config.load(api_key=api_key, base_url=base_url)
    ctx.obj["config"] = config
    ctx.obj["output"] = output_format


def _make_client(ctx: click.Context) -> EliciteerClient:
    config: Config = ctx.obj["config"]
    return EliciteerClient(base_url=config.base_url, api_key=config.api_key)


# ------------------------------------------------------------------
# create
# ------------------------------------------------------------------


@main.command()
@click.argument("briefing")
@click.option("--name", default=None, help="Client name.")
@click.option("--email", default=None, help="Client email.")
@click.option("--notify", is_flag=True, default=False, help="Notify on interview completion.")
@click.option("--webhook", default=None, help="Webhook URL for completion events.")
@click.option("--system-prompt", default=None, help="Override the AI-generated system prompt.")
@click.pass_context
def create(
    ctx: click.Context,
    briefing: str,
    name: str | None,
    email: str | None,
    notify: bool,
    webhook: str | None,
    system_prompt: str | None,
) -> None:
    """Create a new interview topic from a briefing."""
    output_format: str = ctx.obj["output"]
    try:
        with _make_client(ctx) as client:
            result = client.create_topic(
                briefing,
                client_name=name,
                client_email=email,
                notify_on_complete=notify,
                webhook_url=webhook,
                system_prompt=system_prompt,
            )
    except EliciteerError as err:
        _handle_error(err, output_format)

    if output_format == "json":
        _print_json(result)
        return

    console = _get_console(output_format)
    topic_id = result["topic_id"]
    link = result["link"]

    console.print()
    console.print("[bold green]\u2713[/bold green] [bold]Interview topic created![/bold]")
    console.print()
    console.print(f"  Topic ID:  [cyan]{topic_id}[/cyan]")
    console.print(f"  Link:      [underline]{link}[/underline]")
    console.print()
    console.print("  [bold]Share this link[/bold] with the person you want to interview:")
    console.print("    \u2022 Send it via email, Slack, Teams, or any messenger")
    console.print("    \u2022 The interviewee opens the link in their browser — no login needed")
    console.print("    \u2022 You'll get the results once they're done")
    console.print()
    console.print(f"  Run [bold]eliciteer status {topic_id[:8]}[/bold] to check progress.")
    console.print(f"  Run [bold]eliciteer results {topic_id[:8]}[/bold] to get answers.")
    console.print()


# ------------------------------------------------------------------
# status
# ------------------------------------------------------------------


@main.command()
@click.argument("interview_id")
@click.pass_context
def status(ctx: click.Context, interview_id: str) -> None:
    """Check the status of an interview."""
    output_format: str = ctx.obj["output"]
    try:
        with _make_client(ctx) as client:
            data = client.get_interview(interview_id)
    except NotFoundError:
        _handle_error(NotFoundError(f"Interview/topic not found: {interview_id}"), output_format)
    except EliciteerError as err:
        _handle_error(err, output_format)

    if output_format == "json":
        _print_json(data)
        return

    console = _get_console(output_format)
    interview_status = data.get("status", "unknown")
    plan = data.get("plan", [])
    current_idx = data.get("current_topic_index", 0)
    created = data.get("created_at", "")

    # Status indicator
    if interview_status == "completed":
        status_display = "[bold green]\u2713 completed[/bold green]"
    else:
        status_display = f"[bold yellow]\u25cf {interview_status}[/bold yellow]"

    completed_count = sum(1 for t in plan if t.get("status") == "completed")
    total_count = len(plan)

    console.print()
    console.print("[bold]Interview Status[/bold]")
    console.print()
    console.print(f"  ID:        [cyan]{data.get('interview_id', interview_id)}[/cyan]")
    console.print(f"  Topic:     [dim]{data.get('topic_id', '')}[/dim]")
    console.print(f"  Status:    {status_display}")
    if total_count > 0:
        console.print(f"  Progress:  {completed_count}/{total_count} topics completed")
    if created:
        console.print(f"  Created:   {created}")
    console.print()

    if plan:
        console.print("  [bold]Topics:[/bold]")
        for i, topic in enumerate(plan):
            topic_status = topic.get("status", "pending")
            topic_name = topic.get("topic", "")
            topic_desc = topic.get("description", "")

            if topic_status == "completed":
                icon = "[green]\u2713[/green]"
                suffix = ""
            elif i == current_idx and interview_status != "completed":
                icon = "[yellow]\u2192[/yellow]"
                suffix = "  [dim](current)[/dim]"
            else:
                icon = "[dim]\u25cb[/dim]"
                suffix = ""

            console.print(f"    {icon} {topic_name} \u2014 {topic_desc}{suffix}")
        console.print()


# ------------------------------------------------------------------
# results
# ------------------------------------------------------------------


@main.command()
@click.argument("interview_id")
@click.pass_context
def results(ctx: click.Context, interview_id: str) -> None:
    """Get the results of a completed interview."""
    output_format: str = ctx.obj["output"]
    try:
        with _make_client(ctx) as client:
            data = client.get_collected_info(interview_id)
    except NotFoundError:
        _handle_error(NotFoundError(f"Interview/topic not found: {interview_id}"), output_format)
    except EliciteerError as err:
        _handle_error(err, output_format)

    if output_format == "json":
        _print_json(data)
        return

    console = _get_console(output_format)
    interview_status = data.get("status", "unknown")
    summary = data.get("interview_summary")
    collected = data.get("collected_info")

    if interview_status == "completed":
        status_display = "[bold green]\u2713 completed[/bold green]"
    else:
        status_display = f"[bold yellow]\u25cf {interview_status}[/bold yellow]"

    console.print()
    console.print("[bold]Interview Results[/bold]")
    console.print()
    console.print(f"  ID:       [cyan]{data.get('interview_id', interview_id)}[/cyan]")
    console.print(f"  Status:   {status_display}")
    console.print()

    if summary:
        console.print("  [bold]Summary:[/bold]")
        for line in summary.splitlines():
            console.print(f"  {line}")
        console.print()

    if collected:
        console.print("  [bold]Collected Information:[/bold]")
        for line in collected.splitlines():
            console.print(f"  {line}")
        console.print()

    if not summary and not collected:
        console.print("  [dim]No results available yet.[/dim]")
        console.print()


# ------------------------------------------------------------------
# health
# ------------------------------------------------------------------


@main.command()
@click.pass_context
def health(ctx: click.Context) -> None:
    """Check if the Eliciteer API is reachable."""
    output_format: str = ctx.obj["output"]
    config: Config = ctx.obj["config"]
    try:
        with _make_client(ctx) as client:
            data = client.health()
    except EliciteerError as err:
        _handle_error(err, output_format)

    if output_format == "json":
        _print_json(data)
        return

    console = _get_console(output_format)
    console.print()
    console.print("[bold green]\u2713[/bold green] [bold]Eliciteer API is healthy[/bold]")
    console.print(f"  URL:      {config.base_url}")
    db_status = data.get("database", "unknown")
    console.print(f"  Database: {db_status}")
    console.print()


# ------------------------------------------------------------------
# configure
# ------------------------------------------------------------------


@main.command()
@click.option("--api-key", default=None, help="API key to save.")
@click.option("--base-url", default=None, help="Base URL to save.")
@click.pass_context
def configure(ctx: click.Context, api_key: str | None, base_url: str | None) -> None:
    """Save default configuration (API key, base URL)."""
    output_format: str = ctx.obj["output"]

    if api_key is None and base_url is None:
        if output_format == "json":
            _print_json({"error": "Provide at least --api-key or --base-url."})
        else:
            console = _get_console(output_format)
            console.print("[bold red]Error:[/bold red] Provide at least --api-key or --base-url.")
        sys.exit(1)

    path = save_config(api_key=api_key, base_url=base_url)

    if output_format == "json":
        _print_json({"config_path": str(path)})
        return

    console = _get_console(output_format)
    console.print()
    console.print("[bold green]\u2713[/bold green] [bold]Configuration saved![/bold]")
    console.print(f"  File: {path}")
    console.print()
