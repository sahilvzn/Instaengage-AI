"""
smart_analyzer.py - Production-grade AI analysis
Uses product_brain for ultra-fast keyword pre-filtering (saves Claude credits)
then Claude for nuanced analysis and reply generation.

Optimization: keyword filter catches 90% of irrelevant content FREE.
Claude only processes pre-filtered relevant content.
"""

import json
import random
import anthropic
from product_brain import (
    PRODUCT_CATALOG,
    is_potentially_relevant,
    find_matching_categories,
    get_best_products_for_problem,
    get_product_recommendation_text,
)


class SmartAnalyzer:
    def __init__(self, claude_config, product_context):
        self.client = anthropic.Anthropic(api_key=claude_config["api_key"])
        self.model = claude_config["model"]
        self.max_tokens = claude_config["max_tokens"]
        self.product_context = product_context

    # =============================================
    # CAPTION ANALYSIS (for finding reels to comment on)
    # =============================================

    def analyze_reels_for_relevance(self, reels):
        """
        Two-pass analysis:
        Pass 1: Fast keyword filter (FREE - no API call)
        Pass 2: Claude confirms + ranks (only for keyword-matched reels)
        """
        if not reels:
            print("[SMART] No reels to analyze.")
            return []

        # PASS 1: Free keyword pre-filter
        keyword_matched = []
        for reel in reels:
            text = f"{reel.get('caption', '')} {reel.get('hashtag', '')}"
            if is_potentially_relevant(text, threshold=1):
                matches = find_matching_categories(text)
                reel["_matched_categories"] = matches
                keyword_matched.append(reel)

        print(f"[SMART] Keyword filter: {len(keyword_matched)}/{len(reels)} reels passed (saved {len(reels) - len(keyword_matched)} API calls)")

        if not keyword_matched:
            # If keyword filter too strict, send top 15 to Claude anyway
            keyword_matched = reels[:15]
            print(f"[SMART] Keyword filter found nothing, sending {len(keyword_matched)} to Claude as fallback")

        # PASS 2: Claude confirmation + ranking (batch call)
        return self._claude_rank_reels(keyword_matched)

    def _claude_rank_reels(self, reels):
        """Send pre-filtered reels to Claude for final ranking."""
        captions_text = ""
        for i, reel in enumerate(reels[:25]):
            caption = reel.get("caption", "")[:200]
            cats = reel.get("_matched_categories", [])
            cat_hint = cats[0]["category"] if cats else "unknown"
            captions_text += f"[{i}] #{reel.get('hashtag', '')} | @{reel.get('creator', '?')} | {caption} | hint:{cat_hint}\n"

        prompt = f"""Analyze Instagram posts for a wellness brand (thewellnessshop.in).

Products: hair regrowth, hair oil, herbal shampoo, natural hair colour, painless herbal wax, skin serums, collagen, sea buckthorn, PCOS kits, weight loss juice, shilajit, etc.

Posts:
{captions_text}

Pick posts where a helpful comment would look natural. Return JSON:
[{{"index": 0, "score": 0.8, "reason": "hair fall advice post"}}]

Rules:
- Score 0.5-1.0 only
- YES: personal stories, asking advice, showing problems, discussing remedies, before/after
- NO: competitor brand promotions, celebrity posts, irrelevant content, memes
- Max 10 best picks

ONLY valid JSON array."""

        try:
            response = self.client.messages.create(
                model=self.model, max_tokens=1000,
                messages=[{"role": "user", "content": prompt}]
            )
            result_text = response.content[0].text.strip()
            if result_text.startswith("```"):
                result_text = result_text.split("\n", 1)[1].rsplit("```", 1)[0]

            results = json.loads(result_text)
            relevant = []
            for r in results:
                idx = r.get("index", -1)
                if 0 <= idx < len(reels) and r.get("score", 0) >= 0.5:
                    reel = reels[idx]
                    reel["relevance_score"] = r["score"]
                    reel["relevance_reason"] = r.get("reason", "")
                    relevant.append(reel)

            print(f"[SMART] Claude confirmed {len(relevant)} relevant reels")
            return relevant
        except Exception as e:
            print(f"[SMART] Claude error: {e}")
            return []

    # =============================================
    # COMMENT ANALYSIS (for finding problem comments to reply to)
    # =============================================

    def find_problem_comments(self, comments, post_caption=""):
        """
        Two-pass: keyword filter → Claude analysis.
        Only sends keyword-matched comments to Claude.
        """
        if not comments:
            return []

        # PASS 1: Keyword pre-filter
        filtered = []
        for c in comments:
            if is_potentially_relevant(c.get("text", ""), threshold=1):
                context = get_product_recommendation_text(c["text"])
                c["_product_context"] = context
                filtered.append(c)

        print(f"[SMART] Comment keyword filter: {len(filtered)}/{len(comments)} passed")

        if not filtered:
            return []

        # PASS 2: Claude picks the best ones
        return self._claude_rank_comments(filtered, post_caption)

    def _claude_rank_comments(self, comments, post_caption=""):
        """Claude ranks pre-filtered problem comments."""
        comments_text = ""
        for i, c in enumerate(comments[:20]):
            ctx = c.get("_product_context", "general advice")
            products_hint = ctx[:80] if ctx else "general"
            comments_text += f"[{i}] @{c['username']}: {c['text']} | suggest:{products_hint}\n"

        prompt = f"""Post: {post_caption[:150]}

Ye comments me se kaunse log ko genuinely problem hai jisme hum help kar sakte hain?

{comments_text}

Return JSON: [{{"index": 0, "problem": "hair fall", "reply_worthy": true, "urgency": 0.8}}]

Rules:
- Only REAL problems (not just emojis, "nice", promos)
- urgency 0.5-1.0 (1.0 = desperate)
- Max 5 best
- reply_worthy = true only if we can genuinely help

ONLY JSON array."""

        try:
            response = self.client.messages.create(
                model=self.model, max_tokens=800,
                messages=[{"role": "user", "content": prompt}]
            )
            result_text = response.content[0].text.strip()
            if result_text.startswith("```"):
                result_text = result_text.split("\n", 1)[1].rsplit("```", 1)[0]

            results = json.loads(result_text)
            worthy = []
            for r in results:
                idx = r.get("index", -1)
                if 0 <= idx < len(comments) and r.get("reply_worthy"):
                    comment = comments[idx]
                    comment["problem"] = r.get("problem", "")
                    comment["urgency"] = r.get("urgency", 0.5)
                    worthy.append(comment)

            worthy.sort(key=lambda x: x.get("urgency", 0), reverse=True)
            return worthy
        except Exception as e:
            print(f"[SMART] Error: {e}")
            return []

    # =============================================
    # COMPETITOR COMMENT ANALYSIS
    # =============================================

    def find_negative_competitor_comments(self, comments, competitor_name=""):
        """Find unhappy competitor customers. Keyword pre-filter → Claude."""
        if not comments:
            return []

        # Negative sentiment keywords
        neg_keywords = [
            "not working", "waste", "fake", "scam", "worst", "bad", "terrible",
            "no result", "side effect", "irritation", "rash", "allergy", "burn",
            "expensive", "overpriced", "duplicate", "kaam nahi", "bekar", "bakwas",
            "paisa barbaad", "koi fayda nahi", "result nahi", "jalan", "side effect",
            "skin burn", "hair fall zyada", "chemical", "nakli", "fraud",
            "disappointed", "regret", "refund", "return", "complaint",
            "suggest alternative", "better option", "kuch aur batao",
            "alternative", "switch", "change", "looking for", "dhundh raha",
        ]

        filtered = []
        for c in comments:
            text_lower = c.get("text", "").lower()
            if any(kw in text_lower for kw in neg_keywords):
                filtered.append(c)

        # Also check for general wellness keywords (someone asking for help on competitor post)
        for c in comments:
            if c not in filtered and is_potentially_relevant(c.get("text", ""), threshold=1):
                filtered.append(c)

        print(f"[SMART] Competitor filter: {len(filtered)}/{len(comments)} negative/relevant")

        if not filtered:
            return []

        # Claude picks best opportunities
        comments_text = "\n".join(
            f"[{i}] @{c['username']}: {c['text']}" for i, c in enumerate(filtered[:20])
        )

        prompt = f"""@{competitor_name} ke post pe ye comments hain. Kaunse customers unhappy/unsatisfied hain?

{comments_text}

Return JSON: [{{"index": 0, "issue": "product not working", "opportunity": "suggest herbal alternative", "score": 0.8}}]

Rules:
- Only genuinely unhappy/questioning (not happy fans)
- score 0.5-1.0
- Max 5
- Hum competitor ko bash NAHI karenge, sirf customer ki help karenge

ONLY JSON array."""

        try:
            response = self.client.messages.create(
                model=self.model, max_tokens=800,
                messages=[{"role": "user", "content": prompt}]
            )
            result_text = response.content[0].text.strip()
            if result_text.startswith("```"):
                result_text = result_text.split("\n", 1)[1].rsplit("```", 1)[0]

            results = json.loads(result_text)
            opportunities = []
            for r in results:
                idx = r.get("index", -1)
                if 0 <= idx < len(filtered) and r.get("score", 0) >= 0.5:
                    c = filtered[idx]
                    c["issue"] = r.get("issue", "")
                    c["opportunity"] = r.get("opportunity", "")
                    c["score"] = r.get("score", 0.5)
                    opportunities.append(c)
            return opportunities
        except Exception as e:
            print(f"[SMART] Error: {e}")
            return []

    # =============================================
    # REPLY GENERATION (product-aware, multilingual)
    # =============================================

    def _pick_language(self):
        """Randomly pick language for natural variation."""
        return random.choice(["hinglish", "hinglish", "hinglish", "hindi", "english"])

    def _get_lang_instruction(self, lang=None):
        lang = lang or self._pick_language()
        return {
            "hindi": "Pure Hindi me likh (Devanagari script).",
            "hinglish": "Hinglish me likh (Roman script). Jaise normal Indian Instagram pe baat karte hain.",
            "english": "Casual Indian English me likh.",
        }.get(lang, "Hinglish me likh.")

    def generate_problem_reply(self, comment_text, commenter_username, post_caption="", language=None):
        """Generate reply with specific product recommendation based on the problem."""
        # Get matching products from brain
        product_hint = get_product_recommendation_text(comment_text)
        if product_hint:
            product_hint = f"\nBest products for this problem:\n{product_hint}"

        lang_inst = self._get_lang_instruction(language)

        # Randomly decide comment style
        style = random.choice([
            "Personal experience share kar ('mere sath bhi same tha, maine X try kiya')",
            "Friend ka example de ('meri friend ne X use kiya, bahut farak pada')",
            "General advice de bina product mention kiye (sirf genuine tip)",
            "Question puch ke engage kar ('kitne time se hai ye problem?') phir casually product mention",
            "Empathize kar aur subtly suggest kar",
        ])

        prompt = f"""Tu ek normal insaan hai Instagram pe. Kisi ko problem hai, tu help karna chahta hai.
{product_hint}

Comment: "@{commenter_username}: {comment_text}"
Post context: {post_caption[:150]}

Style: {style}
Language: {lang_inst}

Rules:
- 1-3 sentences MAX
- Brand name "The Wellness Shop" ya "TWS" casually bol sakta hai, ya sirf product name
- KABHI "buy now", "best product", "100% result" mat bol
- Natural ho, marketing jaisa na lage
- Kabhi emoji use kar, kabhi nahi

SIRF reply text return kar."""

        return self._call_claude(prompt)

    def generate_competitor_reply(self, comment_text, commenter_username, competitor_name="", language=None):
        """Reply to unhappy competitor customer."""
        product_hint = get_product_recommendation_text(comment_text)
        if product_hint:
            product_hint = f"\nHelpful alternative:\n{product_hint}"

        lang_inst = self._get_lang_instruction(language)

        prompt = f"""Tu ek normal Instagram user hai. @{competitor_name} ke post pe kisi ne complaint ki hai.
{product_hint}

Comment: "@{commenter_username}: {comment_text}"

Reply:
- {lang_inst}
- 1-2 sentences MAX
- Pehle empathize ("haan yaar same issue tha mere sath bhi")
- Phir casually alternative suggest kar
- KABHI competitor ko bash mat kar
- Product name ya brand casually mention kar

SIRF reply text."""

        return self._call_claude(prompt)

    def generate_reel_comment(self, reel_caption, creator="", language=None):
        """Generate comment for a reel based on caption analysis."""
        product_hint = get_product_recommendation_text(reel_caption)
        if product_hint:
            product_hint = f"\nRelevant products:\n{product_hint}"

        lang_inst = self._get_lang_instruction(language)

        style = random.choice([
            "Share personal experience with the topic",
            "Ask a genuine question about the topic",
            "Agree and add your own tip",
            "Share what worked for you (mention product casually)",
            "Empathize with the content",
            "Give genuine advice without product mention",
        ])

        prompt = f"""Tu ek wellness enthusiast hai. @{creator} ke post pe comment kar.
{product_hint}

Post: {reel_caption[:300]}

Style: {style}
Language: {lang_inst}

Rules:
- 1-3 sentences MAX
- 40% chance product mention, 60% genuine comment without product
- Natural ho, marketing na lage
- Kabhi emoji, kabhi nahi
- Personal touch rakh

SIRF comment text."""

        return self._call_claude(prompt)

    def generate_switching_comment(self, competitor_name="", post_caption="", language=None):
        """
        Generate a 'switching story' comment for competitor posts.
        "I tried chemical/mainstream products, no results, then switched to herbal/TWS"
        Posted directly on competitor's reels.
        """
        from product_brain import get_product_recommendation_text
        product_hint = get_product_recommendation_text(post_caption) if post_caption else ""
        if product_hint:
            product_hint = f"\nProducts to casually mention:\n{product_hint}"

        lang_inst = self._get_lang_instruction(language)

        style = random.choice([
            "Tu pehle chemical/mainstream products use karta tha, koi result nahi mila. Phir herbal switch kiya aur life change ho gayi.",
            "Tu bahut products try kar chuka hai but kuch kaam nahi aaya. Phir kisi ne The Wellness Shop suggest kiya aur finally kaam kiya.",
            "Tu frustrated tha results se, phir natural/Ayurvedic pe switch kiya. Ab regret hai ki pehle kyun nahi kiya.",
            "Tera friend/cousin ne suggest kiya try herbal. Tu skeptical tha but results dekh ke shocked.",
            "Tu is brand se dusre brand pe jaata raha, finally herbal combo try kiya aur settled.",
        ])

        prompt = f"""Tu ek normal Instagram user hai jo @{competitor_name} ka post dekh raha hai.
{product_hint}

Post: {post_caption[:200]}

Scenario: {style}

Ek comment likh:
- {lang_inst}
- 1-3 sentences MAX
- DIRECTLY competitor ka naam mat le, bas "yahan se liya tha" ya "inke products" bol
- Apna switching story share kar naturally
- "The Wellness Shop" ya specific product name casually mention kar
- Honest experience jaisa lage, complaint nahi — bas "mujhe result nahi mila, dusra try kiya aur mila"
- KABHI aggressive/rude mat ho. Disappointed but calm tone.
- Kabhi emoji, kabhi nahi

Examples of tone (DON'T copy these exactly, generate fresh):
- "honestly maine bhi try kiya tha but mujhe koi result nahi dikha 2 months me.. phir ek friend ne wellness shop ka herbal combo suggest kiya, ab 3 weeks ho gaye aur farak dikh raha hai genuinely"
- "I was using products like these for months, nothing changed. Finally switched to an Ayurvedic hair regrowth combo from thewellnessshop and I can actually see baby hair growing 🌱"
- "same bro maine bhi bahut try kiya chemical wale, last me herbal pe aaya. the wellness shop ka 18 herbs combo sach me kaam karta hai"

SIRF comment text return kar."""

        return self._call_claude(prompt)

    def _call_claude(self, prompt):
        try:
            response = self.client.messages.create(
                model=self.model, max_tokens=self.max_tokens,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text.strip().strip('"')
        except Exception as e:
            print(f"[SMART] Claude error: {e}")
            return None