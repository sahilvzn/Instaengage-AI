"""
main.py — The Wellness Shop Instagram Self-Engagement Bot
Posts positive customer-style comments on @thewellnessshopindia's own posts.

Usage:
    python main.py setup     # One-time: open Chrome, login each account
    python main.py engage    # Single run (visit brand profile → comment on posts)
    python main.py loop      # 24/7 autonomous mode (every 2-4 hours)
    python main.py stats     # Show today's account activity
"""

import sys
import os
import asyncio
import random
from datetime import datetime

import yaml
from rich.console import Console
from rich.table import Table

from database import (
    init_db,
    get_total_comments_today,
    log_account_action,
    save_our_comment,
    mark_posts_seen,
    filter_unseen_posts,
    cleanup_old_seen_posts,
)
from browser_scraper import BrowserScraper
from smart_analyzer import SmartAnalyzer
from commenter import InstagramCommenter
from account_manager import AccountManager

console = Console()


# ─────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────

def load_config():
    config_path = os.path.join(os.path.dirname(__file__), "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# ─────────────────────────────────────────────────────────────
# FULL PIPELINE
# ─────────────────────────────────────────────────────────────

async def run_engage(config):
    """
    Single pipeline run:
      1. Visit brand profile → scrape recent post URLs
      2. Filter to only posts we haven't commented on yet
      3. For each fresh post: open it, read caption + existing comments,
         generate a positive comment, post it, rotate account
    """
    commenter = InstagramCommenter(config["browser"], config["safety"])
    account_mgr = AccountManager(config["accounts"], config["safety"])
    smart = SmartAnalyzer(config["claude"], config["product_context"])

    brand = config["brand_handle"]
    max_posts = config.get("brand_posts_to_comment", 10)
    safety = config["safety"]
    language = config.get("language", "mix")

    daily_budget = safety["max_total_comments_per_day"] - get_total_comments_today()
    if daily_budget <= 0:
        console.print("[red]Daily comment limit already reached. Nothing to do.[/red]")
        _show_stats(account_mgr)
        return

    # Prune seen_posts older than 7 days at the start of every run
    cleanup_old_seen_posts(days=7)

    console.print(
        f"\n[bold]Run started — @{brand} | budget: {daily_budget} comments[/bold]"
    )

    # ── Step 1: Scrape brand profile ─────────────────────────────────────
    console.print(f"\n[bold cyan]━━━ STEP 1: Fetching posts from @{brand} ━━━[/bold cyan]")

    scrape_account = account_mgr.get_available_account()
    if not scrape_account:
        console.print("[red]No accounts available.[/red]")
        return

    posts = []
    p, browser, _ctx, page = await commenter._launch_browser(scrape_account)
    try:
        if not await commenter._check_logged_in(page):
            account_mgr.mark_account_failed(scrape_account["username"])
            console.print("[red]Account session expired — run: python main.py setup[/red]")
            return

        posts = await BrowserScraper.scrape_brand_profile(page, brand, max_posts=max_posts)
    except Exception as e:
        console.print(f"[red]Profile scrape error: {e}[/red]")
    finally:
        await commenter._close_browser(p, browser, page)

    if not posts:
        console.print("[yellow]No posts found on brand profile.[/yellow]")
        return

    # Filter first (check against PREVIOUS runs), THEN mark as seen for NEXT run.
    # Important: don't swap this order — marking before filtering causes run-1 to process nothing.
    fresh = filter_unseen_posts(posts)
    mark_posts_seen([(p_["shortcode"], f"brand:{brand}") for p_ in posts])

    console.print(
        f"[green]{len(posts)} posts scraped → {len(fresh)} fresh "
        f"({len(posts) - len(fresh)} already commented).[/green]"
    )

    if not fresh:
        console.print(
            "[yellow]Nothing new to comment on — all recent posts already covered.[/yellow]"
        )
        _show_stats(account_mgr)
        return

    # ── Step 2: Comment on each fresh post ──────────────────────────────
    console.print(
        f"\n[bold cyan]━━━ STEP 2: Commenting on {min(len(fresh), daily_budget)} posts ━━━[/bold cyan]"
    )

    commented = 0
    for post in fresh:
        if commented >= daily_budget:
            break

        account = account_mgr.get_available_account()
        if not account:
            console.print("[yellow]No accounts available.[/yellow]")
            break

        p, browser, _ctx, page = await commenter._launch_browser(account)
        try:
            if not await commenter._check_logged_in(page):
                account_mgr.mark_account_failed(account["username"])
                continue

            post_url = commenter._ensure_post_url(post["reel_url"])
            await page.goto(post_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(random.uniform(4, 7))

            # Read caption and existing comments for context
            caption = await BrowserScraper.read_post_caption(page)
            existing = await BrowserScraper.read_comments(page, max_comments=20)
            existing_texts = [c["text"] for c in existing]

            console.print(
                f"  [dim]Post {post['shortcode']} | "
                f"{caption[:80] + '...' if len(caption) > 80 else caption or '(no caption)'}[/dim]"
            )

            comment_text = smart.generate_positive_comment(
                post_caption=caption,
                existing_comments=existing_texts,
                language=language,
            )
            if not comment_text:
                console.print("  [red]AI returned empty comment — skipping.[/red]")
                continue

            console.print(f"  [dim]→ {comment_text[:100]}[/dim]")

            # Human-like: scroll before commenting, occasionally like
            if safety.get("scroll_before_comment"):
                await commenter._random_scroll(page)
                await asyncio.sleep(random.uniform(1, 3))

            if random.random() < safety.get("like_reel_probability", 0.3):
                try:
                    like_btn = await page.wait_for_selector(
                        'svg[aria-label="Like"]', timeout=2000
                    )
                    if like_btn:
                        await like_btn.click()
                        log_account_action(account["username"], "like", post["shortcode"])
                        await asyncio.sleep(random.uniform(1, 2))
                except Exception:
                    pass

            success = await commenter._find_and_fill_comment(page, comment_text)

            if success:
                log_account_action(account["username"], "comment", post["shortcode"])
                save_our_comment(
                    post["shortcode"], account["username"], comment_text, "reel_comment"
                )
                console.print(f"  [green]✓ @{account['username']} commented[/green]")
                commented += 1
            else:
                console.print(f"  [red]✗ Failed[/red]")

        except Exception as e:
            console.print(f"  [red]Error on {post.get('shortcode', '?')}: {e}[/red]")
        finally:
            await commenter._close_browser(p, browser, page)

        delay = random.randint(
            safety["min_delay_between_comments_seconds"],
            safety["max_delay_between_comments_seconds"],
        )
        console.print(f"  [dim]Waiting {delay}s...[/dim]")
        await asyncio.sleep(delay)

    console.print(f"\n[bold green]━━━ Done: {commented} comment(s) posted ━━━[/bold green]")
    _show_stats(account_mgr)


# ─────────────────────────────────────────────────────────────
# LOOP MODE
# ─────────────────────────────────────────────────────────────

async def run_loop(config):
    """24/7 autonomous mode — runs engage every 2-4 hours."""
    console.print("[bold]Starting 24/7 autonomous mode... (Ctrl+C to stop)[/bold]\n")

    while True:
        try:
            console.print(f"\n{'━'*60}")
            console.print(
                f"[bold]Run started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/bold]"
            )
            await run_engage(config)

            wait_hours = random.uniform(2, 4)
            wait_seconds = int(wait_hours * 3600)
            next_run = datetime.fromtimestamp(
                datetime.now().timestamp() + wait_seconds
            ).strftime("%H:%M:%S")
            console.print(
                f"\n[dim]Next run in {wait_hours:.1f}h (at {next_run})...[/dim]"
            )
            await asyncio.sleep(wait_seconds)

        except KeyboardInterrupt:
            console.print("\n[yellow]Stopped by user.[/yellow]")
            break
        except Exception as e:
            import traceback
            console.print(f"\n[red]Pipeline error: {e}[/red]")
            traceback.print_exc()
            console.print("[dim]Retrying in 30 minutes...[/dim]")
            await asyncio.sleep(1800)


# ─────────────────────────────────────────────────────────────
# STATS
# ─────────────────────────────────────────────────────────────

def _show_stats(account_mgr):
    """Print a Rich table showing today's activity per account."""
    console.print("\n[bold cyan]━━━ DAILY STATS ━━━[/bold cyan]")
    table = Table(title=datetime.now().strftime("%Y-%m-%d"))
    table.add_column("Account", style="cyan")
    table.add_column("Status", justify="center")
    table.add_column("Comments", justify="center")
    table.add_column("Limit", justify="center")
    table.add_column("Last Action", style="dim")

    for s in account_mgr.get_daily_stats():
        color = "green" if s["comments_today"] < s["limit"] else "red"
        last = s["last_action"][:19] if s["last_action"] != "Never" else "Never"
        table.add_row(
            f"@{s['username']}",
            s.get("status", "✓ OK"),
            f"[{color}]{s['comments_today']}[/{color}]",
            str(s["limit"]),
            last,
        )

    console.print(table)
    console.print(f"[bold]Total today: {get_total_comments_today()}[/bold]")


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def _print_help():
    console.print("\n[bold]The Wellness Shop — Instagram Self-Engagement Bot[/bold]")
    console.print(f"[dim]Posts positive customer comments on @thewellnessshopindia[/dim]\n")
    console.print("[bold]Commands:[/bold]")
    console.print("  [cyan]setup[/cyan]    — One-time: open Chrome and login each account")
    console.print("  [cyan]engage[/cyan]   — Single run (visit profile → comment on posts)")
    console.print("  [cyan]loop[/cyan]     — 24/7 autonomous mode (runs every 2-4 hours)")
    console.print("  [cyan]stats[/cyan]    — Show today's account activity")
    console.print("\n[bold]Quick start:[/bold]")
    console.print("  1. pip install -r requirements.txt && playwright install chromium")
    console.print("  2. python main.py setup")
    console.print("  3. python main.py engage     ← single test run")
    console.print("  4. python main.py loop       ← run forever\n")


def main():
    init_db()
    command = sys.argv[1] if len(sys.argv) > 1 else "help"

    if command == "setup":
        import setup_accounts
        setup_accounts.main()
        return

    if command in ("help", "--help", "-h"):
        _print_help()
        return

    config = load_config()

    if command == "engage":
        asyncio.run(run_engage(config))
    elif command == "loop":
        asyncio.run(run_loop(config))
    elif command == "stats":
        account_mgr = AccountManager(config["accounts"], config["safety"])
        _show_stats(account_mgr)
    else:
        console.print(f"[red]Unknown command: {command}[/red]")
        _print_help()


if __name__ == "__main__":
    main()
