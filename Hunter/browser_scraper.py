"""
browser_scraper.py — Scrapes Instagram using the logged-in Chrome browser.

Zero external APIs. Uses the same CDP-connected Chrome session that's already
logged in to Instagram to:
  1. Search hashtag explore pages → extract post URLs
  2. Visit competitor profiles → extract post URLs
  3. Open posts → read comments from the DOM
  4. Read post captions

All methods are static — no state, no instantiation needed.
"""

import asyncio
import random


class BrowserScraper:

    # ─────────────────────────────────────────────────────────
    # Hashtag scraping
    # ─────────────────────────────────────────────────────────

    @staticmethod
    async def scrape_hashtag(page, hashtag, max_posts=15):
        """
        Visit /explore/tags/{hashtag}/ and extract post URLs.
        Returns list of post dicts: {reel_id, reel_url, shortcode, creator, caption, hashtag}
        """
        print(f"[SCRAPER] #{hashtag}...")
        try:
            await page.goto(
                f"https://www.instagram.com/explore/tags/{hashtag}/",
                wait_until="domcontentloaded",
                timeout=20000,
            )
            await asyncio.sleep(random.uniform(3, 5))

            # Try clicking the "Recent" tab — gives fresh posts instead of the
            # same viral "Top" posts that Instagram repeats every visit.
            try:
                recent = await page.query_selector(
                    'span:has-text("Recent"), a:has-text("Recent"), '
                    '[role="tab"]:has-text("Recent")'
                )
                if recent and await recent.is_visible():
                    await recent.click()
                    await asyncio.sleep(random.uniform(2, 3))
                    print(f"[SCRAPER] Clicked 'Recent' tab for #{hashtag}")
            except Exception:
                pass

            # Aggressive scrolling — 6 passes to surface deeper posts
            for _ in range(6):
                await page.mouse.wheel(0, random.randint(600, 1200))
                await asyncio.sleep(random.uniform(1.5, 3))

            posts = await page.evaluate(
                """
                (maxPosts) => {
                    const results = [];
                    const seen = new Set();
                    const links = document.querySelectorAll(
                        'a[href*="/p/"], a[href*="/reel/"]'
                    );
                    for (const link of links) {
                        if (results.length >= maxPosts) break;
                        const href = link.getAttribute('href');
                        if (!href || seen.has(href)) continue;
                        seen.add(href);
                        const m = href.match(/\\/(p|reel|reels)\\/([^/]+)/);
                        if (!m) continue;
                        const img = link.querySelector('img');
                        const alt = img ? (img.getAttribute('alt') || '') : '';
                        results.push({
                            shortcode: m[2],
                            url: 'https://www.instagram.com/p/' + m[2] + '/',
                            caption_preview: alt.substring(0, 300)
                        });
                    }
                    return results;
                }
                """,
                max_posts,
            )

            result = [
                {
                    "reel_id": p["shortcode"],
                    "reel_url": p["url"],
                    "shortcode": p["shortcode"],
                    "creator": "",
                    "caption": p.get("caption_preview", ""),
                    "hashtag": hashtag,
                }
                for p in posts
            ]
            print(f"[SCRAPER] #{hashtag} → {len(result)} posts")
            return result

        except Exception as e:
            print(f"[SCRAPER] #{hashtag} error: {e}")
            return []

    @staticmethod
    async def scrape_all_hashtags(page, hashtags, max_posts_per=15):
        """Scrape multiple hashtags, deduplicating across them."""
        all_posts = []
        seen = set()

        for hashtag in hashtags:
            posts = await BrowserScraper.scrape_hashtag(page, hashtag, max_posts_per)
            for p in posts:
                if p["shortcode"] not in seen:
                    seen.add(p["shortcode"])
                    all_posts.append(p)
            await asyncio.sleep(random.uniform(2, 4))

        print(f"[SCRAPER] Total: {len(all_posts)} unique posts from {len(hashtags)} hashtags")
        return all_posts

    # ─────────────────────────────────────────────────────────
    # Competitor profile scraping
    # ─────────────────────────────────────────────────────────

    @staticmethod
    async def scrape_competitor_profile(page, username, max_posts=5):
        """
        Visit a competitor's profile and return their recent post URLs.
        Returns list of post dicts.
        """
        print(f"[SCRAPER] @{username} profile...")
        try:
            await page.goto(
                f"https://www.instagram.com/{username}/",
                wait_until="domcontentloaded",
                timeout=20000,
            )
            await asyncio.sleep(random.uniform(3, 5))

            # More scrolling to surface posts beyond the initial viewport
            for _ in range(5):
                await page.mouse.wheel(0, random.randint(500, 1000))
                await asyncio.sleep(random.uniform(1, 2.5))

            posts = await page.evaluate(
                """
                (maxPosts) => {
                    const results = [];
                    const seen = new Set();
                    const links = document.querySelectorAll(
                        'a[href*="/p/"], a[href*="/reel/"]'
                    );
                    for (const link of links) {
                        if (results.length >= maxPosts) break;
                        const href = link.getAttribute('href');
                        if (!href || seen.has(href)) continue;
                        seen.add(href);
                        const m = href.match(/\\/(p|reel|reels)\\/([^/]+)/);
                        if (!m) continue;
                        results.push({
                            shortcode: m[2],
                            url: 'https://www.instagram.com/p/' + m[2] + '/'
                        });
                    }
                    return results;
                }
                """,
                max_posts,
            )

            result = [
                {
                    "reel_id": p["shortcode"],
                    "reel_url": p["url"],
                    "shortcode": p["shortcode"],
                    "creator": username,
                    "caption": "",
                    "hashtag": f"competitor:{username}",
                }
                for p in posts
            ]
            print(f"[SCRAPER] @{username} → {len(result)} posts")
            return result

        except Exception as e:
            print(f"[SCRAPER] @{username} error: {e}")
            return []

    # ─────────────────────────────────────────────────────────
    # Comment reading
    # ─────────────────────────────────────────────────────────

    @staticmethod
    async def read_comments(page, max_comments=30):
        """
        Read visible comments from the currently open /p/ post page.
        Scrolls to load more comments first.
        Returns list of {username, text} dicts.
        """
        await asyncio.sleep(2)

        # Try to expand comment threads
        for _ in range(3):
            try:
                load_more = await page.query_selector(
                    'button:has-text("View all"), '
                    'span:has-text("View all"), '
                    'button:has-text("Load more")'
                )
                if load_more and await load_more.is_visible():
                    await load_more.click()
                    await asyncio.sleep(2)
            except Exception:
                pass
            try:
                await page.evaluate("""
                    () => {
                        for (const s of document.querySelectorAll(
                            'ul, div[style*="overflow"]'
                        )) {
                            if (s.scrollHeight > s.clientHeight) {
                                s.scrollTop += 500;
                            }
                        }
                    }
                """)
                await asyncio.sleep(1)
            except Exception:
                pass

        # Extract comments by walking username links
        comments = await page.evaluate(
            """
            (maxComments) => {
                const results = [];
                const seen = new Set();

                for (const link of document.querySelectorAll(
                    'a[role="link"][href^="/"]'
                )) {
                    if (results.length >= maxComments) break;

                    const href = link.getAttribute('href') || '';
                    // Username links look like /someuser/ — skip navigation links
                    if (
                        !href.match(/^\\/[a-zA-Z0-9._]+\\/$/) ||
                        href.includes('/p/') ||
                        href.includes('/explore/') ||
                        href.includes('/accounts/') ||
                        href.includes('/reels/')
                    ) continue;

                    const username = href.replace(/\\//g, '');

                    const container =
                        link.closest('li') ||
                        link.closest('div[role="button"]')?.parentElement?.parentElement ||
                        link.parentElement?.parentElement;
                    if (!container) continue;

                    let commentText = '';
                    for (const span of container.querySelectorAll(
                        'span[dir="auto"], span'
                    )) {
                        const t = (span.textContent || '').trim();
                        if (
                            !t || t === username || t.length < 3 || t.length > 1000
                        ) continue;
                        if (
                            t === 'Reply' || t === 'Like' ||
                            t === 'See translation' ||
                            t.includes('View replies') ||
                            /^\\d+[wdhms]$/.test(t)
                        ) continue;
                        if (t.length > commentText.length) commentText = t;
                    }

                    if (!commentText || commentText.length < 3) continue;

                    const key = username + ':' + commentText.substring(0, 60);
                    if (seen.has(key)) continue;
                    seen.add(key);

                    results.push({
                        username: username,
                        text: commentText.substring(0, 500)
                    });
                }
                return results;
            }
            """,
            max_comments,
        )

        filtered = [
            c for c in comments
            if len(c.get("text", "")) >= 5
            and c.get("username", "") not in ("", "Instagram", "Meta")
        ]
        print(f"[SCRAPER] Read {len(filtered)} comments from page")
        return filtered

    # ─────────────────────────────────────────────────────────
    # Caption reading
    # ─────────────────────────────────────────────────────────

    @staticmethod
    async def read_post_caption(page):
        """Read the caption of the currently open post."""
        try:
            caption = await page.evaluate("""
                () => {
                    const spans = document.querySelectorAll('span[dir="auto"]');
                    let longest = '';
                    for (const span of spans) {
                        const t = span.textContent || '';
                        if (
                            t.length > longest.length &&
                            t.length > 20 &&
                            t.length < 2000
                        ) {
                            const parent = span.closest(
                                'li, div[role="button"]'
                            );
                            if (parent) {
                                longest = t;
                                break;
                            }
                        }
                    }
                    return longest;
                }
            """)
            return caption or ""
        except Exception:
            return ""
