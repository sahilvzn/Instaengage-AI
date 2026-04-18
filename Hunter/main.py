"""
main.py - Instagram Auto-Commenter Orchestrator
The Wellness Shop - Retention Marketing Bot

Usage:
    python main.py run          # Run full pipeline once
    python main.py scrape       # Only scrape reels + comments
    python main.py analyze      # Only analyze scraped comments
    python main.py comment      # Only post comments on analyzed reels
    python main.py replies      # Only check and respond to replies
    python main.py stats        # Show daily stats
    python main.py loop         # Run continuously on schedule
    python main.py login-test   # Test login for all accounts
"""

import sys
import os
import asyncio
import random
import yaml
from datetime import datetime
from rich.console import Console
from rich.table import Table

from database import (
    init_db,
    get_total_comments_today,
    save_our_comment,
)
from scraper import InstagramScraper
from analyzer import CommentAnalyzer
from commenter import InstagramCommenter
from account_manager import AccountManager
from reply_monitor import ReplyMonitor


console = Console()


def load_config():
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)


def build_components(config):
    """Initialize all components from config."""
    scraper = InstagramScraper(config["apify"])
    analyzer = CommentAnalyzer(
        config["claude"],
        config["product_context"],
        config["targets"]["comment_keywords"],
    )
    commenter = InstagramCommenter(config["browser"], config["safety"])
    account_mgr = AccountManager(config["accounts"], config["safety"])
    reply_monitor = ReplyMonitor(scraper, analyzer, commenter, account_mgr)

    return scraper, analyzer, commenter, account_mgr, reply_monitor


# ---- Pipeline Steps ----

def step_scrape(scraper, config):
    """Step 1: Scrape reels by hashtag."""
    console.print("\n[bold cyan]═══ STEP 1: SCRAPING REELS ═══[/bold cyan]")
    hashtags = config["targets"]["hashtags"]
    all_reels = scraper.scrape_all_hashtags(hashtags)
    console.print(f"[green]Found {len(all_reels)} new posts across {len(hashtags)} hashtags[/green]")
    return all_reels


def step_analyze(analyzer, reels):
    """Step 2: Analyze reel CAPTIONS for relevance using Claude."""
    console.print("\n[bold cyan]═══ STEP 2: ANALYZING CAPTIONS ═══[/bold cyan]")
    relevant = analyzer.analyze_reels_for_relevance(reels)
    for r in relevant:
        console.print(f"  [green]✓[/green] @{r.get('creator', '?')} ({r.get('relevance_score', 0):.1f}) - {r.get('relevance_reason', '')}")
    return relevant


async def step_comment(analyzer, commenter, account_mgr, relevant_reels, config):
    """Step 3: Generate AI comments and post on relevant reels."""
    console.print("\n[bold cyan]═══ STEP 3: POSTING COMMENTS ═══[/bold cyan]")

    safety = config["safety"]
    total_today = get_total_comments_today()
    remaining = config.get("_budget_override", safety["max_total_comments_per_day"] - total_today)
    console.print(f"[dim]Budget for reel comments: {remaining}[/dim]")

    if remaining <= 0:
        console.print("[red]Daily comment limit reached.[/red]")
        return

    posted = 0
    for reel in relevant_reels:
        if posted >= remaining:
            break

        account = account_mgr.get_available_account()
        if not account:
            console.print("[red]No available accounts.[/red]")
            break

        # Generate AI comment based on the caption
        comment_text = analyzer.generate_reel_comment(
            reel_caption=reel.get("caption", ""),
            creator=reel.get("creator", ""),
        )
        if not comment_text:
            console.print(f"[dim]Could not generate comment, skipping[/dim]")
            continue

        console.print(f"\n[dim]Post by @{reel.get('creator', '?')}: {reel.get('caption', '')[:80]}...[/dim]")
        console.print(f"[dim]Account: @{account['username']}[/dim]")
        console.print(f"[bold]Comment: {comment_text}[/bold]")

        success = await commenter.comment_on_reel(
            account, reel["reel_url"], comment_text, reel["reel_id"]
        )

        if success == "skip":
            account_mgr.mark_account_failed(account["username"])
            continue  # Try next reel with different account
        elif success:
            console.print("[green]✅ Posted![/green]")
            posted += 1
        else:
            console.print("[red]❌ Failed[/red]")

        # Random delay
        delay = random.randint(
            safety["min_delay_between_comments_seconds"],
            safety["max_delay_between_comments_seconds"],
        )
        console.print(f"[dim]Waiting {delay}s...[/dim]")
        await asyncio.sleep(delay)

    console.print(f"\n[bold]Posted {posted} comments this run[/bold]")


# ---- NEW: Comment Reply & Competitor Pipeline ----

async def step_engage_comments(smart_analyzer, commenter, account_mgr, relevant_reels, config):
    """Step 3b: Open relevant reels, read comments, reply to problem comments."""
    console.print("\n[bold cyan]═══ STEP 3b: REPLYING TO COMMENTS ═══[/bold cyan]")

    from browser_scraper import BrowserScraper
    safety = config["safety"]
    language = config.get("language", "hinglish")

    replied = 0
    max_replies = config.get("_budget_override", min(10, safety.get("max_total_comments_per_day", 50) - get_total_comments_today()))

    if max_replies <= 0:
        console.print("[dim]Daily limit reached, skipping comment replies[/dim]")
        return

    for reel in relevant_reels[:8]:
        if replied >= max_replies:
            break

        account = account_mgr.get_available_account()
        if not account:
            break

        console.print(f"\n[dim]Reading comments on @{reel.get('creator', '?')}'s post...[/dim]")

        # Launch browser, go to post, read comments
        p, browser, context, page = await commenter._launch_browser(account)
        try:
            logged_in = await commenter._check_logged_in(page)
            if not logged_in:
                continue

            post_url = commenter._ensure_post_url(reel["reel_url"])
            await page.goto(post_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(4)

            # Read comments from the page
            comments = await BrowserScraper.read_comments(page)
            if not comments:
                console.print(f"[dim]No comments found on this post[/dim]")
                continue

            console.print(f"[dim]Read {len(comments)} comments, analyzing...[/dim]")

            # Find problem comments worth replying to
            problem_comments = smart_analyzer.find_problem_comments(
                comments, post_caption=reel.get("caption", "")
            )

            for pc in problem_comments[:2]:  # Max 2 replies per post
                if replied >= max_replies:
                    break

                # Generate reply
                reply_text = smart_analyzer.generate_problem_reply(
                    comment_text=pc["text"],
                    commenter_username=pc["username"],
                    post_caption=reel.get("caption", ""),
                    language=language,
                )
                if not reply_text:
                    continue

                console.print(f"  [dim]@{pc['username']}: {pc['text'][:60]}...[/dim]")
                console.print(f"  [bold]Reply: {reply_text}[/bold]")

                # Find the reply button and reply
                success = await _reply_on_page(page, commenter, pc["username"], reply_text)

                if success:
                    from database import log_account_action, save_our_comment
                    log_account_action(account["username"], "reply", reel["reel_id"])
                    save_our_comment(reel["reel_id"], account["username"], reply_text, "reply")
                    console.print(f"  [green]✅ Replied![/green]")
                    replied += 1
                else:
                    console.print(f"  [red]❌ Could not reply[/red]")

                await asyncio.sleep(random.randint(30, 90))

        finally:
            await commenter._close_browser(p, browser, page)

        # Delay between posts
        delay = random.randint(
            safety["min_delay_between_comments_seconds"],
            safety["max_delay_between_comments_seconds"],
        )
        console.print(f"[dim]Waiting {delay}s...[/dim]")
        await asyncio.sleep(delay)

    console.print(f"\n[bold]Replied to {replied} problem comments[/bold]")


async def step_competitor(smart_analyzer, commenter, account_mgr, config):
    """Step 4: Visit competitor profiles via browser, find unhappy customers, reply."""
    console.print("\n[bold cyan]═══ STEP 4: COMPETITOR TARGETING ═══[/bold cyan]")

    competitors = config.get("competitors", {}).get("accounts", [])
    if not competitors:
        console.print("[dim]No competitors configured, skipping[/dim]")
        return

    from browser_scraper import BrowserScraper
    safety = config["safety"]
    language = config.get("language", "hinglish")
    max_posts_per_competitor = config.get("competitors", {}).get("max_posts_each", 5)

    replied = 0
    max_replies = config.get("_budget_override", min(10, safety.get("max_total_comments_per_day", 50) - get_total_comments_today()))

    if max_replies <= 0:
        console.print("[dim]Daily limit reached[/dim]")
        return

    for comp_username in competitors:
        if replied >= max_replies:
            break

        account = account_mgr.get_available_account()
        if not account:
            console.print("[red]No available accounts.[/red]")
            break

        console.print(f"\n[bold]Scanning @{comp_username}...[/bold]")

        # One browser session per competitor
        p, browser, context, page = await commenter._launch_browser(account)
        try:
            logged_in = await commenter._check_logged_in(page)
            if not logged_in:
                account_mgr.mark_account_failed(account["username"])
                continue

            # Step 1: Visit competitor profile, extract post URLs (FREE - no Apify)
            posts = await BrowserScraper.scrape_competitor_profile(
                page, comp_username, max_posts_per_competitor
            )

            if not posts:
                console.print(f"[dim]No posts found for @{comp_username}[/dim]")
                continue

            # Step 2: Visit each post, read comments, find negatives
            for post in posts:
                if replied >= max_replies:
                    break

                console.print(f"[dim]Checking post: {post['reel_url']}[/dim]")
                await page.goto(post["reel_url"], wait_until="domcontentloaded", timeout=20000)
                await asyncio.sleep(4)

                comments = await BrowserScraper.read_comments(page)
                if not comments:
                    console.print(f"[dim]No comments on this post[/dim]")
                    continue

                console.print(f"[dim]Read {len(comments)} comments on @{comp_username}'s post[/dim]")

                # Find negative/unhappy comments
                negatives = smart_analyzer.find_negative_competitor_comments(
                    comments, competitor_name=comp_username
                )

                if not negatives:
                    console.print(f"[dim]No unhappy customers found here[/dim]")
                    continue

                for neg in negatives[:2]:
                    if replied >= max_replies:
                        break

                    reply_text = smart_analyzer.generate_competitor_reply(
                        comment_text=neg["text"],
                        commenter_username=neg["username"],
                        competitor_name=comp_username,
                        language=language,
                    )
                    if not reply_text:
                        continue

                    console.print(f"  [dim]@{neg['username']}: {neg['text'][:60]}...[/dim]")
                    console.print(f"  [bold]Reply: {reply_text}[/bold]")

                    success = await _reply_on_page(page, commenter, neg["username"], reply_text)

                    if success:
                        from database import log_account_action, save_our_comment
                        log_account_action(account["username"], "reply", post["reel_id"])
                        save_our_comment(post["reel_id"], account["username"], reply_text, "reply")
                        console.print(f"  [green]✅ Replied on competitor post![/green]")
                        replied += 1
                    else:
                        console.print(f"  [red]❌ Could not reply[/red]")

                    await asyncio.sleep(random.randint(30, 90))

                await asyncio.sleep(random.randint(10, 30))

        finally:
            await commenter._close_browser(p, browser, page)

        delay = random.randint(
            safety["min_delay_between_comments_seconds"],
            safety["max_delay_between_comments_seconds"],
        )
        await asyncio.sleep(delay)

    console.print(f"\n[bold]Replied to {replied} competitor comments[/bold]")


async def _reply_on_page(page, commenter, target_username, reply_text):
    """Helper: Reply to a specific user's comment on the current page."""
    try:
        # Try to find and click Reply button near the target comment
        clicked_reply = False
        try:
            reply_buttons = await page.query_selector_all('button:has-text("Reply"), span:has-text("Reply")')
            for btn in reply_buttons:
                parent = await btn.evaluate_handle(
                    "el => el.closest('li') || el.closest('div')?.parentElement?.parentElement || el.parentElement"
                )
                parent_text = await parent.inner_text()
                if target_username.lower() in parent_text.lower():
                    await btn.click()
                    clicked_reply = True
                    await asyncio.sleep(2)
                    break
        except:
            pass

        # If couldn't find Reply button, just @mention
        final_text = reply_text if clicked_reply else f"@{target_username} {reply_text}"

        # Use the commenter's find and fill method
        success = await commenter._find_and_fill_comment(page, final_text)
        return success

    except Exception as e:
        print(f"[REPLY] Error: {e}")
        return False


async def step_replies(reply_monitor):
    """Step 4: Check for replies to our comments and respond."""
    console.print("\n[bold cyan]═══ STEP 4: MONITORING REPLIES ═══[/bold cyan]")

    new_replies = reply_monitor.check_for_replies()
    console.print(f"[yellow]Found {new_replies} new replies to our comments[/yellow]")

    if new_replies > 0:
        responded = await reply_monitor.respond_to_pending_replies()
        console.print(f"[green]Responded to {responded} replies[/green]")


async def step_switching_stories(smart_analyzer, commenter, account_mgr, config):
    """Post 'I switched to TWS' comments directly on competitor reels."""
    console.print("\n[bold cyan]═══ SWITCHING STORIES ON COMPETITOR POSTS ═══[/bold cyan]")

    from browser_scraper import BrowserScraper

    competitors = config.get("competitors", {}).get("accounts", [])
    if not competitors:
        console.print("[dim]No competitors configured, skipping[/dim]")
        return

    safety = config["safety"]
    language = config.get("language", "hinglish")
    max_posts_per_comp = config.get("competitors", {}).get("max_posts_each", 5)

    posted = 0
    max_posts = config.get("_budget_override", 10)

    if max_posts <= 0:
        console.print("[dim]Budget exhausted[/dim]")
        return

    for comp_username in competitors:
        if posted >= max_posts:
            break

        account = account_mgr.get_available_account()
        if not account:
            console.print("[red]No available accounts.[/red]")
            break

        console.print(f"\n[bold]Dropping switching stories on @{comp_username}...[/bold]")

        p, browser, context, page = await commenter._launch_browser(account)
        try:
            logged_in = await commenter._check_logged_in(page)
            if not logged_in:
                account_mgr.mark_account_failed(account["username"])
                continue

            # Get competitor posts via browser
            posts = await BrowserScraper.scrape_competitor_profile(
                page, comp_username, max_posts_per_comp
            )

            if not posts:
                console.print(f"[dim]No posts found for @{comp_username}[/dim]")
                continue

            for post in posts:
                if posted >= max_posts:
                    break

                # Read caption for context
                console.print(f"[dim]Opening: {post['reel_url']}[/dim]")
                await page.goto(post["reel_url"], wait_until="domcontentloaded", timeout=20000)
                await asyncio.sleep(4)

                caption = await BrowserScraper.read_post_caption(page)

                # Generate switching story comment
                comment_text = smart_analyzer.generate_switching_comment(
                    competitor_name=comp_username,
                    post_caption=caption,
                    language=language,
                )

                if not comment_text:
                    continue

                console.print(f"  [bold]Comment: {comment_text}[/bold]")

                # Post the comment
                success = await commenter._find_and_fill_comment(page, comment_text)

                if success:
                    from database import log_account_action, save_our_comment
                    log_account_action(account["username"], "comment", post["reel_id"])
                    save_our_comment(post["reel_id"], account["username"], comment_text, "reel_comment")
                    console.print(f"  [green]✅ Switching story posted on @{comp_username}![/green]")
                    posted += 1
                else:
                    console.print(f"  [red]❌ Failed to post[/red]")

                # Delay between comments
                delay = random.randint(
                    safety.get("min_delay_between_comments_seconds", 300),
                    safety.get("max_delay_between_comments_seconds", 900),
                )
                console.print(f"[dim]Waiting {delay}s...[/dim]")
                await asyncio.sleep(delay)

        finally:
            await commenter._close_browser(p, browser, page)

    console.print(f"\n[bold]Posted {posted} switching stories[/bold]")


async def login_test(commenter, config):
    """Test login for all accounts."""
    console.print("\n[bold cyan]═══ LOGIN TEST ═══[/bold cyan]")

    for account in config["accounts"]:
        console.print(f"\n[dim]Testing @{account['username']}...[/dim]")
        p, browser, context, page = await commenter._launch_browser(account)
        try:
            logged_in = await commenter._check_logged_in(page)
            if logged_in:
                console.print(f"[green]✅ @{account['username']} - Login OK[/green]")
            else:
                console.print(f"[red]❌ @{account['username']} - NOT logged in. Run: py -3.12 save_session.py[/red]")
        finally:
            await commenter._close_browser(p, browser, page)


async def manual_login(commenter, config):
    """Launch REAL Chrome (no automation banner), user logs in, save cookies."""
    console.print("\n[bold cyan]═══ MANUAL LOGIN ═══[/bold cyan]")
    console.print("[yellow]A real Chrome window will open. Login manually, then press ENTER here.[/yellow]\n")
    import subprocess
    import time
    import json
    from playwright.async_api import async_playwright

    for account in config["accounts"]:
        username = account["username"]
        console.print(f"[bold]Setting up @{username}...[/bold]")

        # Create a unique profile folder for this account
        profile_dir = os.path.join(os.path.abspath("./sessions"), f"chrome_{username}")
        os.makedirs(profile_dir, exist_ok=True)

        # Find Chrome path on Windows
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        chrome_path = None
        for cp in chrome_paths:
            if os.path.exists(cp):
                chrome_path = cp
                break

        if not chrome_path:
            console.print("[red]Chrome not found! Install Google Chrome first.[/red]")
            return

        # Launch Chrome with remote debugging (NO automation banner)
        debug_port = 9222
        chrome_cmd = [
            chrome_path,
            f"--user-data-dir={profile_dir}",
            f"--remote-debugging-port={debug_port}",
            "--no-first-run",
            "--no-default-browser-check",
            "https://www.instagram.com/accounts/login/"
        ]

        console.print(f"[dim]Launching Chrome...[/dim]")
        proc = subprocess.Popen(chrome_cmd)
        time.sleep(3)

        console.print(f"[yellow]>>> Chrome opened! Login as @{username}[/yellow]")
        console.print(f"[yellow]>>> Solve any CAPTCHA if needed[/yellow]")
        console.print(f"[yellow]>>> Once you see the home feed, come back and press ENTER[/yellow]")
        input(f"\n    Press ENTER after logging in @{username}... ")

        # Connect to Chrome and grab cookies
        try:
            p = await async_playwright().start()
            browser = await p.chromium.connect_over_cdp(f"http://localhost:{debug_port}")
            context = browser.contexts[0]

            # Save session
            session_path = commenter._get_session_path(username)
            await context.storage_state(path=session_path)
            console.print(f"[green]✅ Session saved for @{username}![/green]")

            await browser.close()
            await p.stop()
        except Exception as e:
            console.print(f"[red]Could not save session: {e}[/red]")
            console.print("[yellow]Try again - make sure Chrome is still open when you press ENTER[/yellow]")

        # Kill Chrome
        proc.terminate()
        time.sleep(1)

    console.print(f"\n[bold green]All sessions saved! Now run: py -3.12 main.py run[/bold green]")


def show_stats(account_mgr):
    """Show daily activity stats."""
    console.print("\n[bold cyan]═══ DAILY STATS ═══[/bold cyan]")

    table = Table(title=f"Account Activity - {datetime.now().strftime('%Y-%m-%d')}")
    table.add_column("Account", style="cyan")
    table.add_column("Status", justify="center")
    table.add_column("Comments Today", justify="center")
    table.add_column("Limit", justify="center")
    table.add_column("Last Action", style="dim")

    stats = account_mgr.get_daily_stats()
    for s in stats:
        color = "green" if s["comments_today"] < s["limit"] else "red"
        table.add_row(
            f"@{s['username']}",
            s.get("status", "✅ OK"),
            f"[{color}]{s['comments_today']}[/{color}]",
            str(s["limit"]),
            s["last_action"][:19] if s["last_action"] != "Never" else "Never",
        )

    total = get_total_comments_today()
    console.print(table)
    console.print(f"\n[bold]Total comments today: {total}[/bold]")


# ---- Main Entry ----

async def run_full_pipeline(config):
    """Run: browser scrape → analyze → comment."""
    from smart_analyzer import SmartAnalyzer
    from browser_scraper import BrowserScraper

    scraper, analyzer, commenter, account_mgr, reply_monitor = build_components(config)
    smart = SmartAnalyzer(config["claude"], config["product_context"])

    # Step 1: Scrape hashtags using browser
    account = account_mgr.get_available_account()
    if not account:
        console.print("[red]No accounts available.[/red]")
        return

    console.print("\n[bold cyan]═══ STEP 1: SCRAPING REELS (BROWSER) ═══[/bold cyan]")
    p, browser, context, page = await commenter._launch_browser(account)
    try:
        logged_in = await commenter._check_logged_in(page)
        if not logged_in:
            account_mgr.mark_account_failed(account["username"])
            console.print("[red]Login failed. Try another account.[/red]")
            return

        hashtags = config["targets"]["hashtags"]
        reels = await BrowserScraper.scrape_all_hashtags(page, hashtags, max_posts_per=10)
    finally:
        await commenter._close_browser(p, browser, page)

    # Step 2: Analyze captions
    relevant = step_analyze(smart, reels)

    # Step 3: Comment on relevant reels
    await step_comment(smart, commenter, account_mgr, relevant, config)

    console.print("\n[bold green]═══ PIPELINE COMPLETE ═══[/bold green]")
    show_stats(account_mgr)


async def run_full_engage_pipeline(config):
    """
    Full engage pipeline with 33:33:33 ratio. 100% browser-based, ZERO Apify.
    - 33% = switching story comments on competitor posts ("I tried this, no results, switched to TWS")
    - 33% = replies to problem comments on hashtag reels (solve their problem with our product)
    - 34% = replies to competitor's unhappy customers (empathy + our alternative)
    """
    from smart_analyzer import SmartAnalyzer
    from browser_scraper import BrowserScraper

    scraper, analyzer, commenter, account_mgr, reply_monitor = build_components(config)
    smart = SmartAnalyzer(config["claude"], config["product_context"])

    daily_budget = config["safety"]["max_total_comments_per_day"] - get_total_comments_today()
    if daily_budget <= 0:
        console.print("[red]Daily limit reached. Nothing to do.[/red]")
        return

    budget_switching = max(1, int(daily_budget * 0.33))
    budget_comment_replies = max(1, int(daily_budget * 0.33))
    budget_competitor_replies = max(1, int(daily_budget * 0.34))

    console.print(f"\n[bold]Budget: {daily_budget} total | Switching: {budget_switching} | Problem replies: {budget_comment_replies} | Competitor replies: {budget_competitor_replies}[/bold]")

    # ============================================
    # STEP 1: SCRAPE HASHTAGS VIA BROWSER
    # ============================================
    console.print("\n[bold cyan]═══ STEP 1: SCRAPING REELS (BROWSER) ═══[/bold cyan]")

    account = account_mgr.get_available_account()
    if not account:
        console.print("[red]No accounts available.[/red]")
        return

    p, browser, context, page = await commenter._launch_browser(account)
    reels = []
    try:
        logged_in = await commenter._check_logged_in(page)
        if not logged_in:
            account_mgr.mark_account_failed(account["username"])
            console.print("[red]Login failed.[/red]")
            return

        hashtags = config["targets"]["hashtags"]
        reels = await BrowserScraper.scrape_all_hashtags(page, hashtags, max_posts_per=10)
    finally:
        await commenter._close_browser(p, browser, page)

    # ============================================
    # STEP 2: ANALYZE CAPTIONS (CLAUDE)
    # ============================================
    relevant = step_analyze(smart, reels)

    # ============================================
    # STEP 3: SWITCHING STORIES ON COMPETITOR POSTS (33%)
    # ============================================
    config["_budget_override"] = budget_switching
    await step_switching_stories(smart, commenter, account_mgr, config)

    # ============================================
    # STEP 4: REPLY TO PROBLEM COMMENTS ON REELS (33%)
    # ============================================
    config["_budget_override"] = budget_comment_replies
    await step_engage_comments(smart, commenter, account_mgr, relevant, config)

    # ============================================
    # STEP 5: REPLY TO UNHAPPY COMPETITOR CUSTOMERS (34%)
    # ============================================
    config["_budget_override"] = budget_competitor_replies
    await step_competitor(smart, commenter, account_mgr, config)

    console.print("\n[bold green]═══ FULL ENGAGE PIPELINE COMPLETE ═══[/bold green]")
    show_stats(account_mgr)


async def run_loop(config):
    """Run FULL engage pipeline on a schedule. 24/7 autonomous mode."""
    console.print("[bold]Starting 24/7 autonomous mode...[/bold]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    while True:
        try:
            console.print(f"\n[bold]{'='*50}[/bold]")
            console.print(f"[bold]Pipeline run at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/bold]")
            await run_full_engage_pipeline(config)

            # Wait 2-4 hours before next run
            wait_hours = random.uniform(2, 4)
            wait_seconds = int(wait_hours * 3600)
            console.print(f"\n[dim]Next run in {wait_hours:.1f} hours...[/dim]")
            await asyncio.sleep(wait_seconds)

        except KeyboardInterrupt:
            console.print("\n[yellow]Stopped by user.[/yellow]")
            break
        except Exception as e:
            console.print(f"\n[red]Pipeline error: {e}[/red]")
            import traceback
            traceback.print_exc()
            console.print("[dim]Retrying in 30 minutes...[/dim]")
            await asyncio.sleep(1800)


def main():
    init_db()
    config = load_config()

    command = sys.argv[1] if len(sys.argv) > 1 else "run"
    scraper, analyzer, commenter, account_mgr, reply_monitor = build_components(config)

    if command == "run":
        asyncio.run(run_full_pipeline(config))

    elif command == "engage":
        asyncio.run(run_full_engage_pipeline(config))

    elif command == "setup":
        # Run setup_accounts.py
        import setup_accounts
        setup_accounts.main()

    elif command == "scrape":
        reels = step_scrape(scraper, config)

    elif command == "stats":
        show_stats(account_mgr)

    elif command == "loop":
        asyncio.run(run_loop(config))

    elif command == "login-test":
        asyncio.run(login_test(commenter, config))

    else:
        console.print(f"[red]Unknown command: {command}[/red]")
        console.print("\n[bold]Commands:[/bold]")
        console.print("  [cyan]setup[/cyan]    = One-time: login all accounts (do this FIRST)")
        console.print("  [cyan]run[/cyan]      = Single run: scrape + comment on reels")
        console.print("  [cyan]engage[/cyan]   = Single run: comments + replies + competitor targeting")
        console.print("  [cyan]loop[/cyan]     = 24/7 autonomous mode (runs engage every 2-4 hours)")
        console.print("  [cyan]stats[/cyan]    = Show account activity")


if __name__ == "__main__":
    main()