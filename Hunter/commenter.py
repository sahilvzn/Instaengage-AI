"""
commenter.py — Posts comments and replies using REAL Chrome via CDP.

Key design decisions:
  - Real Chrome launched via subprocess (no "controlled by automated software" banner)
  - Chrome profiles store sessions persistently (weeks without re-login)
  - All URLs converted to /p/ format so the comment input is always visible inline
  - Free port selected via OS socket binding — zero chance of port collision
  - Human-like typing speed (30–150ms per character), random scrolls, occasional likes
"""

import os
import socket
import random
import asyncio
import subprocess

from playwright.async_api import async_playwright
from database import log_account_action, save_our_comment


# ─────────────────────────────────────────────────────────────
# Chrome discovery
# ─────────────────────────────────────────────────────────────

_CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]


def _find_chrome():
    for path in _CHROME_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def _get_free_port():
    """Ask the OS for an available TCP port, then release it for Chrome to bind."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ─────────────────────────────────────────────────────────────
# Commenter
# ─────────────────────────────────────────────────────────────

class InstagramCommenter:
    def __init__(self, browser_config, safety_config):
        self.browser_config = browser_config
        self.safety = safety_config
        self.session_dir = browser_config.get("session_dir", "./sessions")
        os.makedirs(self.session_dir, exist_ok=True)
        self._chrome_path = _find_chrome()

    # ── Browser lifecycle ────────────────────────────────────

    async def _launch_browser(self, account):
        """
        Launch Chrome with the account's persistent profile and connect via CDP.
        Returns (playwright, browser, context, page).
        """
        if not self._chrome_path:
            raise RuntimeError(
                "Google Chrome not found. Install it from https://google.com/chrome"
            )

        username = account["username"]
        debug_port = _get_free_port()
        profile_dir = os.path.join(
            os.path.abspath(self.session_dir), f"chrome_{username}"
        )
        os.makedirs(profile_dir, exist_ok=True)

        chrome_cmd = [
            self._chrome_path,
            f"--user-data-dir={profile_dir}",
            f"--remote-debugging-port={debug_port}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-sync",
            "--disable-extensions",
        ]
        if self.browser_config.get("headless", False):
            chrome_cmd.append("--headless=new")

        proc = subprocess.Popen(
            chrome_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        await asyncio.sleep(2)

        p = await async_playwright().start()
        browser = None
        for attempt in range(6):
            try:
                browser = await p.chromium.connect_over_cdp(
                    f"http://localhost:{debug_port}"
                )
                break
            except Exception:
                if attempt < 5:
                    await asyncio.sleep(2)
                else:
                    proc.terminate()
                    await p.stop()
                    raise RuntimeError(
                        f"Could not connect to Chrome on port {debug_port}. "
                        "Make sure no other process is blocking that port."
                    )

        # Use existing context/page, or create new ones
        if browser.contexts:
            context = browser.contexts[0]
        else:
            context = await browser.new_context()

        page = context.pages[0] if context.pages else await context.new_page()

        # Attach proc so _close_browser can terminate it
        page._chrome_proc = proc
        return p, browser, context, page

    async def _close_browser(self, p, browser, page):
        """Close browser cleanly and terminate Chrome process."""
        proc = getattr(page, "_chrome_proc", None)
        try:
            await browser.close()
        except Exception:
            pass
        try:
            await p.stop()
        except Exception:
            pass
        if proc:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            except Exception:
                pass

    # ── Session check ────────────────────────────────────────

    async def _check_logged_in(self, page):
        """
        Navigate to instagram.com and verify the account is logged in.
        Returns False immediately if the session is gone — no retries.
        """
        try:
            await page.goto(
                "https://www.instagram.com/",
                wait_until="domcontentloaded",
                timeout=25000,
            )
            await asyncio.sleep(4)

            # Logged-in feed shows the Search icon or Explore link
            try:
                await page.wait_for_selector(
                    'svg[aria-label="Search"], a[href="/explore/"]',
                    timeout=8000,
                )
                return True
            except Exception:
                pass

            print("[COMMENTER] Session expired — skipping this account")
            return False

        except Exception as e:
            print(f"[COMMENTER] Login check error: {e}")
            return False

    # ── URL normalisation ────────────────────────────────────

    def _ensure_post_url(self, url):
        """
        Convert any Instagram URL to /p/ format.
        /reel/ABC/ → /p/ABC/   (same post, comment input visible inline)
        """
        url = url.rstrip("/")
        for part_type in ("p", "reel", "reels", "tv"):
            marker = f"/{part_type}/"
            if marker in url:
                shortcode = url.split(marker)[-1].split("/")[0]
                if shortcode:
                    return f"https://www.instagram.com/p/{shortcode}/"
        return url + "/"

    # ── Human-like interaction helpers ───────────────────────

    async def _human_type(self, page, text):
        """Type text with random per-character delays to mimic human speed."""
        for char in text:
            await page.keyboard.type(char, delay=random.randint(30, 150))
            if random.random() < 0.04:                 # occasional brief pause
                await asyncio.sleep(random.uniform(0.3, 1.0))

    async def _random_scroll(self, page):
        """Scroll the page a few times to look human before commenting."""
        for _ in range(random.randint(2, 4)):
            await page.mouse.wheel(0, random.randint(100, 400))
            await asyncio.sleep(random.uniform(0.5, 1.5))

    # ── Comment input finder + poster ───────────────────────

    async def _find_and_fill_comment(self, page, text):
        """
        Find the comment input on a /p/ post page, type text, fire React events
        so the Post button activates, then click it with multiple fallback strategies.

        Root cause of the common Instagram bug:
          Instagram's React app tracks textarea value via synthetic events.
          keyboard.type() fires keydown/keypress/keyup but NOT always a proper
          React 'input' event, so the Post button stays disabled.
          Fix: after typing, use the native HTMLTextAreaElement value setter +
          dispatch 'input'/'change' events to force React state update.

        Debug screenshots saved to ./sessions/ on any failure.
        """
        INPUT_SELECTORS = [
            'textarea[aria-label="Add a comment\u2026"]',
            'textarea[placeholder="Add a comment\u2026"]',
            'textarea[aria-label="Add a comment..."]',
            'textarea[placeholder="Add a comment..."]',
            'div[contenteditable="true"][aria-label="Add a comment\u2026"]',
            'div[contenteditable="true"][aria-label="Add a comment..."]',
            'div[role="textbox"][aria-label*="omment"]',
            'div[contenteditable="true"][role="textbox"]',
            'form textarea',
            'form div[contenteditable="true"]',
            '[contenteditable="true"]',
        ]

        # ── STEP 1: Find the comment input ──────────────────

        comment_input = None

        # Round 1: direct selector search
        for sel in INPUT_SELECTORS:
            try:
                el = await page.wait_for_selector(sel, timeout=1500)
                if el and await el.is_visible():
                    comment_input = el
                    print(f"[COMMENTER] Input found: {sel}")
                    break
            except Exception:
                continue

        # Round 2: click placeholder text to activate input, then retry
        if not comment_input:
            try:
                await page.evaluate("""
                    () => {
                        for (const ta of document.querySelectorAll('textarea')) {
                            if ((ta.placeholder || '').includes('comment')) {
                                ta.click(); ta.focus(); return;
                            }
                        }
                        for (const ce of document.querySelectorAll('[contenteditable="true"]')) {
                            if ((ce.getAttribute('aria-label') || '').toLowerCase().includes('comment')) {
                                ce.click(); ce.focus(); return;
                            }
                        }
                        for (const form of document.querySelectorAll('form')) {
                            const ta = form.querySelector('textarea');
                            if (ta) { ta.click(); ta.focus(); return; }
                            const ce = form.querySelector('[contenteditable]');
                            if (ce) { ce.click(); ce.focus(); return; }
                        }
                    }
                """)
                await asyncio.sleep(1.5)
                for sel in INPUT_SELECTORS:
                    try:
                        el = await page.wait_for_selector(sel, timeout=2000)
                        if el and await el.is_visible():
                            comment_input = el
                            print(f"[COMMENTER] Input found after activation: {sel}")
                            break
                    except Exception:
                        continue
            except Exception:
                pass

        if not comment_input:
            try:
                ss = os.path.join(self.session_dir, "debug_no_input.png")
                await page.screenshot(path=ss)
                print(f"[COMMENTER] No input found. URL={page.url}  SS={ss}")
            except Exception:
                pass
            return False

        # ── STEP 2: Click, clear, and type ──────────────────

        await comment_input.click()
        await asyncio.sleep(random.uniform(0.4, 0.8))
        await page.keyboard.press("Control+a")
        await asyncio.sleep(0.1)
        await page.keyboard.press("Delete")
        await asyncio.sleep(0.2)

        await self._human_type(page, text)
        await asyncio.sleep(random.uniform(0.5, 1.0))

        # ── STEP 3: Fire React-compatible events ────────────
        # Instagram's React tracks value via synthetic events.
        # keyboard.type() doesn't always trigger React's onChange.
        # Use the native HTMLTextAreaElement value setter so React
        # detects the change, then dispatch input/change events.

        await comment_input.evaluate("""
            (el) => {
                if (el.tagName === 'TEXTAREA') {
                    const nativeSetter = Object.getOwnPropertyDescriptor(
                        window.HTMLTextAreaElement.prototype, 'value'
                    ).set;
                    nativeSetter.call(el, el.value);
                }
                el.dispatchEvent(new Event('input',  { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }
        """)
        await asyncio.sleep(1.5)   # Let React re-render and enable Post button

        # Debug screenshot — state just before posting
        try:
            ss = os.path.join(self.session_dir, "debug_before_post.png")
            await page.screenshot(path=ss)
            print(f"[COMMENTER] Before-post screenshot: {ss}")
        except Exception:
            pass

        # ── STEP 4: Find and click Post button ──────────────

        # Strategy A: JavaScript click — most reliable for React apps.
        # Avoids Playwright's action-ability checks which can block on
        # elements that are technically clickable but not "ready" per Playwright.
        click_result = await page.evaluate("""
            () => {
                // Search buttons and role="button" elements for text "Post"
                for (const el of [
                    ...document.querySelectorAll('button'),
                    ...document.querySelectorAll('[role="button"]'),
                ]) {
                    const t = (el.textContent || el.innerText || '').trim();
                    if (t !== 'Post') continue;
                    const s = window.getComputedStyle(el);
                    if (s.display === 'none' || s.visibility === 'hidden') continue;
                    el.click();
                    return 'clicked';
                }
                // Fallback: submit button inside the comment form
                for (const form of document.querySelectorAll('form')) {
                    if (!form.querySelector('textarea, [contenteditable]')) continue;
                    const sub = form.querySelector('[type="submit"], button');
                    if (sub) { sub.click(); return 'form_submit'; }
                }
                return 'not_found';
            }
        """)
        print(f"[COMMENTER] Post click (JS): {click_result}")

        if click_result in ("clicked", "form_submit"):
            await asyncio.sleep(random.uniform(3, 5))
            try:
                ss = os.path.join(self.session_dir, "debug_after_post.png")
                await page.screenshot(path=ss)
            except Exception:
                pass
            return True

        # Strategy B: Playwright text locator
        try:
            btn = page.locator("text=Post").last
            if await btn.is_visible(timeout=3000):
                await btn.click()
                await asyncio.sleep(random.uniform(3, 5))
                print("[COMMENTER] Post click (Playwright locator): ok")
                return True
        except Exception:
            pass

        # Strategy C: Enter key — safe for textarea, risky for contenteditable
        try:
            tag = await comment_input.evaluate("el => el.tagName")
            if tag == "TEXTAREA":
                await comment_input.press("Enter")
            else:
                await page.keyboard.press("Control+Enter")
            await asyncio.sleep(random.uniform(3, 5))
            # Verify: input should be empty after successful post
            is_empty = await comment_input.evaluate(
                "el => (el.value || el.textContent || '').trim() === ''"
            )
            if is_empty:
                print("[COMMENTER] Post via Enter key: ok (input cleared)")
                return True
        except Exception:
            pass

        # All strategies failed
        try:
            ss = os.path.join(self.session_dir, "debug_post_failed.png")
            await page.screenshot(path=ss)
            print(f"[COMMENTER] All post strategies failed. URL={page.url}  SS={ss}")
        except Exception:
            pass
        return False

    # ── Public actions ───────────────────────────────────────

    async def comment_on_reel(self, account, reel_url, comment_text, reel_id=None):
        """
        Open a post in a fresh Chrome window and post a comment.
        Returns True on success, False on failure, "skip" if session expired.
        """
        p, browser, context, page = await self._launch_browser(account)

        try:
            if not await self._check_logged_in(page):
                print(f"[COMMENTER] @{account['username']} session expired — skip")
                return "skip"

            post_url = self._ensure_post_url(reel_url)
            print(f"[COMMENTER] @{account['username']} → {post_url}")

            await page.goto(post_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(random.uniform(4, 7))

            # Scroll before commenting (looks human)
            if self.safety.get("scroll_before_comment"):
                await self._random_scroll(page)
                await asyncio.sleep(random.uniform(1, 3))

            # Occasionally like the post first
            if random.random() < self.safety.get("like_reel_probability", 0.3):
                try:
                    like_btn = await page.wait_for_selector(
                        'svg[aria-label="Like"]', timeout=2000
                    )
                    if like_btn:
                        await like_btn.click()
                        log_account_action(account["username"], "like", reel_id)
                        await asyncio.sleep(random.uniform(1, 2))
                except Exception:
                    pass

            success = await self._find_and_fill_comment(page, comment_text)

            if success:
                log_account_action(account["username"], "comment", reel_id)
                save_our_comment(reel_id, account["username"], comment_text, "reel_comment")
                print(f"[COMMENTER] ✓ @{account['username']} commented")
                return True
            else:
                print(f"[COMMENTER] ✗ @{account['username']} failed to comment")
                return False

        except Exception as e:
            print(f"[COMMENTER] Error in comment_on_reel: {e}")
            return False
        finally:
            await self._close_browser(p, browser, page)

    async def reply_to_comment(
        self, account, reel_url, target_username, reply_text,
        reel_id=None, reply_to_comment_id=None
    ):
        """
        Reply to a specific user's comment on a post.
        Tries to click the Reply button; falls back to @mention in a new comment.
        Returns True / False / "skip".
        """
        p, browser, context, page = await self._launch_browser(account)

        try:
            if not await self._check_logged_in(page):
                print(f"[COMMENTER] @{account['username']} session expired — skip")
                return "skip"

            post_url = self._ensure_post_url(reel_url)
            await page.goto(post_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(random.uniform(4, 7))

            # Attempt to click Reply on the target comment
            clicked_reply = False
            try:
                reply_buttons = await page.query_selector_all(
                    'button:has-text("Reply")'
                )
                for btn in reply_buttons:
                    parent = await btn.evaluate_handle(
                        "el => el.closest('li') "
                        "|| el.closest('div[role=\"button\"]')?.parentElement?.parentElement "
                        "|| el.parentElement"
                    )
                    parent_text = await parent.inner_text()
                    if target_username.lower() in parent_text.lower():
                        await btn.click()
                        clicked_reply = True
                        await asyncio.sleep(random.uniform(1, 2))
                        break
            except Exception:
                pass

            if not clicked_reply:
                reply_text = f"@{target_username} {reply_text}"

            success = await self._find_and_fill_comment(page, reply_text)

            if success:
                log_account_action(account["username"], "reply", reel_id)
                save_our_comment(
                    reel_id, account["username"], reply_text,
                    "reply", reply_to_comment_id
                )
                print(f"[COMMENTER] ✓ @{account['username']} replied to @{target_username}")
                return True
            else:
                print(f"[COMMENTER] ✗ @{account['username']} failed to reply")
                return False

        except Exception as e:
            print(f"[COMMENTER] Error in reply_to_comment: {e}")
            return False
        finally:
            await self._close_browser(p, browser, page)
