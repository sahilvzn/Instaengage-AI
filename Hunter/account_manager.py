"""
account_manager.py - Smart account rotation for 24/7 autonomous operation
- Skips accounts that fail login (session expired)
- Auto-retries failed accounts after 6 hours
- Persists failed state to disk (survives restarts)
- Zero human intervention needed
"""

import json
import os
import random
from datetime import datetime, timedelta
from database import (
    get_account_comments_today,
    get_account_last_action_time,
    get_total_comments_today,
)


FAILED_ACCOUNTS_FILE = os.path.join(os.path.dirname(__file__), "sessions", "failed_accounts.json")
RETRY_AFTER_HOURS = 6  # Auto-retry failed accounts after this many hours


class AccountManager:
    def __init__(self, accounts_config, safety_config):
        self.accounts = accounts_config
        self.safety = safety_config
        self._active_accounts = {}
        self._failed_accounts = self._load_failed()  # {username: timestamp_str}

    def _load_failed(self):
        """Load failed accounts from disk."""
        try:
            if os.path.exists(FAILED_ACCOUNTS_FILE):
                with open(FAILED_ACCOUNTS_FILE, "r") as f:
                    data = json.load(f)
                # Clean expired entries (older than RETRY_AFTER_HOURS)
                cleaned = {}
                now = datetime.now()
                for username, failed_at_str in data.items():
                    failed_at = datetime.fromisoformat(failed_at_str)
                    if (now - failed_at).total_seconds() < RETRY_AFTER_HOURS * 3600:
                        cleaned[username] = failed_at_str
                    else:
                        print(f"[ACCOUNT] @{username} retry window reached - will try again")
                return cleaned
        except:
            pass
        return {}

    def _save_failed(self):
        """Persist failed accounts to disk."""
        try:
            os.makedirs(os.path.dirname(FAILED_ACCOUNTS_FILE), exist_ok=True)
            with open(FAILED_ACCOUNTS_FILE, "w") as f:
                json.dump(self._failed_accounts, f, indent=2)
        except:
            pass

    def mark_account_failed(self, username):
        """Mark account as session-expired. Will be skipped until retry window."""
        self._failed_accounts[username] = datetime.now().isoformat()
        self._save_failed()
        remaining = self.get_healthy_account_count()
        print(f"[ACCOUNT] ❌ @{username} marked as failed (session expired). {remaining} healthy accounts left.")

    def is_account_failed(self, username):
        """Check if account is currently in failed state."""
        if username not in self._failed_accounts:
            return False
        failed_at = datetime.fromisoformat(self._failed_accounts[username])
        if (datetime.now() - failed_at).total_seconds() >= RETRY_AFTER_HOURS * 3600:
            # Retry window reached, remove from failed list
            del self._failed_accounts[username]
            self._save_failed()
            print(f"[ACCOUNT] 🔄 @{username} retry window reached - trying again")
            return False
        return True

    def get_healthy_account_count(self):
        """How many accounts are NOT in failed state."""
        return sum(1 for acc in self.accounts if not self.is_account_failed(acc["username"]))

    def get_available_account(self):
        """Pick an available account, skipping failed ones."""
        total_today = get_total_comments_today()
        if total_today >= self.safety["max_total_comments_per_day"]:
            print("[ACCOUNT] Global daily comment limit reached.")
            return None

        candidates = list(self.accounts)
        random.shuffle(candidates)

        now = datetime.now()
        max_per_day = self.safety["max_comments_per_account_per_day"]
        cooldown_hours = self.safety["account_cooldown_hours"]

        for account in candidates:
            username = account["username"]

            # Skip failed accounts
            if self.is_account_failed(username):
                continue

            # Check daily limit
            comments_today = get_account_comments_today(username)
            if comments_today >= max_per_day:
                continue

            # Check cooldown
            last_action = get_account_last_action_time(username)
            if last_action:
                cooldown_end = last_action + timedelta(hours=cooldown_hours)
                if now < cooldown_end:
                    continue

            # Check max active accounts per hour
            active_this_hour = sum(
                1 for t in self._active_accounts.values()
                if (now - t).total_seconds() < 3600
            )
            if active_this_hour >= self.safety["max_accounts_active_per_hour"]:
                if username not in self._active_accounts:
                    continue

            self._active_accounts[username] = now
            return account

        # Check why no accounts available
        healthy = self.get_healthy_account_count()
        failed = len(self._failed_accounts)
        if failed > 0:
            print(f"[ACCOUNT] No accounts available. {healthy} healthy, {failed} failed (will retry in {RETRY_AFTER_HOURS}h).")
        else:
            print("[ACCOUNT] No available accounts. All on cooldown or at daily limit.")
        return None

    def get_account_by_username(self, username):
        for acc in self.accounts:
            if acc["username"] == username:
                return acc
        return None

    def get_daily_stats(self):
        stats = []
        for account in self.accounts:
            username = account["username"]
            comments = get_account_comments_today(username)
            last = get_account_last_action_time(username)
            failed = self.is_account_failed(username)
            stats.append({
                "username": username,
                "comments_today": comments,
                "last_action": last.isoformat() if last else "Never",
                "limit": self.safety["max_comments_per_account_per_day"],
                "status": "❌ FAILED" if failed else "✅ OK",
            })
        return stats