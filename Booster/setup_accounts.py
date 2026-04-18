"""
setup_accounts.py — One-time login setup for all Instagram accounts.

Creates a persistent Chrome profile per account. Once logged in,
the session stays alive for weeks because Chrome auto-refreshes tokens
internally — exactly like your normal browser.

Run once per account. After that, `python main.py engage` handles everything.
"""

import os
import sys
import subprocess
import time
import yaml


_CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]

SESSION_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sessions")


def _find_chrome():
    for path in _CHROME_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def _profile_dir(username):
    return os.path.join(SESSION_DIR, f"chrome_{username}")


def _is_setup(username):
    """Return True if this account already has a saved Chrome profile."""
    return os.path.exists(os.path.join(_profile_dir(username), ".ig_session_ok"))


def _setup_account(chrome_path, username):
    """Open Chrome with a dedicated profile and let the user log in manually."""
    profile = _profile_dir(username)
    os.makedirs(profile, exist_ok=True)

    print(f"\n{'='*54}")
    print(f"  SETUP: @{username}")
    print(f"{'='*54}")
    print("  Chrome will open now.")
    print("  1. Go to instagram.com if it doesn't load automatically")
    print(f"  2. Log in as @{username}")
    print("  3. Solve any CAPTCHA or 2FA")
    print("  4. Make sure you can see your home feed")
    print("  5. Come back here and press ENTER")
    print(f"{'='*54}")

    proc = subprocess.Popen([
        chrome_path,
        f"--user-data-dir={profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "https://www.instagram.com/accounts/login/",
    ])

    input(f"\n  >>> Press ENTER after @{username} is logged in... ")

    # Write a marker so we know setup was completed
    with open(os.path.join(profile, ".ig_session_ok"), "w") as f:
        f.write(f"username={username}\nsetup_time={time.time()}\n")

    print(f"  ✓ @{username} profile saved — session lasts weeks.\n")
    proc.terminate()
    time.sleep(1)


def main():
    chrome_path = _find_chrome()
    if not chrome_path:
        print(
            "\nGoogle Chrome not found!\n"
            "Install it from https://google.com/chrome and run setup again.\n"
        )
        sys.exit(1)

    # Load config
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    accounts = config.get("accounts", [])
    if not accounts:
        print("No accounts found in config.yaml!")
        sys.exit(1)

    os.makedirs(SESSION_DIR, exist_ok=True)

    print("\n" + "="*54)
    print("  INSTAGRAM ACCOUNT SETUP")
    print("  One-time setup — sessions last weeks")
    print("="*54)

    already_done = [a["username"] for a in accounts if _is_setup(a["username"])]
    needs_setup  = [a["username"] for a in accounts if not _is_setup(a["username"])]

    if already_done:
        print(f"\n  Already set up: {', '.join(f'@{u}' for u in already_done)}")

    if not needs_setup:
        print(f"\n  All {len(accounts)} accounts are set up!")
        print("  Run: python main.py engage\n")
        return

    print(f"\n  Need setup: {', '.join(f'@{u}' for u in needs_setup)}")
    print("\n  IMPORTANT: Close ALL Chrome windows before continuing!")
    input("\n  Press ENTER when Chrome is fully closed... ")

    for acc in accounts:
        if acc["username"] in needs_setup:
            _setup_account(chrome_path, acc["username"])

    print("="*54)
    print(f"  Done! {len(needs_setup)} account(s) set up.")
    print("  Sessions will last for weeks without re-login.")
    print("  Next step: python main.py engage")
    print("="*54 + "\n")


if __name__ == "__main__":
    main()
