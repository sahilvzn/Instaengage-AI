"""
smart_analyzer.py — Generates positive customer-style comments for brand posts.
"""

import random
import anthropic


class SmartAnalyzer:
    def __init__(self, claude_config, product_context):
        self.client = anthropic.Anthropic(api_key=claude_config["api_key"])
        self.model = claude_config["model"]
        self.max_tokens = claude_config["max_tokens"]
        self.product_context = product_context

    def generate_positive_comment(self, post_caption, existing_comments=None, language="mix"):
        """
        Generate a genuine positive customer-style comment for a brand post.
        Reads existing comments to avoid repeating what's already been said.
        """
        lang_instruction = {
            "mix": "Randomly use ONE of: pure Hindi (Devanagari), Hinglish (Roman script), or casual Indian English.",
            "hinglish": "Hinglish me likh (Roman script). Jaise normal Indian Instagram pe baat karte hain.",
            "hindi": "Pure Hindi me likh (Devanagari script).",
            "english": "Casual Indian English me likh.",
        }.get(language, "Mix Hindi, Hinglish, aur English randomly.")

        style = random.choice([
            "Share a genuine personal experience with one of these products (1-2 lines, casual)",
            "Express excitement or curiosity — ask a real question about the product or results",
            "Tag or mention a friend who needs this ('yaar @xyz dekh', 'sending this to my sister')",
            "Compliment the product quality, packaging, or brand genuinely",
            "Short 'just ordered / can't wait to try' style — excited customer",
            "Share a relatable situation where this product solved a problem for you",
        ])

        existing_snippet = ""
        if existing_comments:
            sample = [c[:80] for c in existing_comments[:5]]
            existing_snippet = (
                "\n\nExisting comments on this post (don't repeat these sentiments):\n"
                + "\n".join(f"- {c}" for c in sample)
            )

        prompt = f"""{self.product_context}

Post caption: {post_caption[:400] or "(no caption)"}
{existing_snippet}

Write ONE comment for this post.

Style: {style}
Language: {lang_instruction}

Rules:
- 1-3 sentences MAX. Shorter is usually better.
- Sound like a REAL customer, not a brand rep or paid reviewer
- NEVER say: "buy now", "best product", "100% effective", "check link in bio", "must try"
- Occasional typo or casual shorthand is fine (yaar, bro, tbh, ngl, omg)
- Emoji: 0-2 max, only if it feels natural — many comments have zero
- ONLY return the comment text, nothing else"""

        return self._call_claude(prompt)

    def _call_claude(self, prompt):
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            return response.content[0].text.strip().strip('"')
        except Exception as e:
            print(f"[SMART] Claude error: {e}")
            return None
