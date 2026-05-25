"""
WhatsApp Agent — polls Noah's self-chat for new messages, processes them
with Claude (via claude CLI), and replies back via the WhatsApp bridge REST API.

Setup:
  pip install requests
  Claude Code must be installed and authenticated (no separate API key needed).

Usage:
  Text yourself on WhatsApp. Claude will reply automatically.
  Shell commands run through the Claude Code agent loop with full tool use.
"""

import os
import sys
import json
import time
import sqlite3
import subprocess
import requests
from datetime import datetime, timezone, timedelta

# ── Config ────────────────────────────────────────────────────────────────────

SELF_PHONE    = "972584967144"
SELF_JID      = f"{SELF_PHONE}@s.whatsapp.net"
DB_PATH       = r"C:\Users\noaha\whatsapp-mcp\whatsapp-bridge\store\messages.db"
BRIDGE_URL    = "http://localhost:8080/api/send"
STATE_FILE    = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
POLL_INTERVAL = 5        # seconds between polls
BOT_PREFIX    = "[Claude] "  # prefix on every reply so we skip our own messages

# ── State ─────────────────────────────────────────────────────────────────────

def load_last_seen() -> datetime:
    """Load last-processed timestamp, defaulting to now so we don't replay history."""
    try:
        with open(STATE_FILE) as f:
            ts = json.load(f)["last_seen"]
            return datetime.fromisoformat(ts)
    except Exception:
        now = datetime.now(timezone.utc)
        save_last_seen(now)
        return now

def save_last_seen(ts: datetime):
    with open(STATE_FILE, "w") as f:
        json.dump({"last_seen": ts.isoformat()}, f)

# ── Message polling ───────────────────────────────────────────────────────────

def get_new_messages(since: datetime) -> list[dict]:
    """
    Query the bridge SQLite DB for new self-sent messages we haven't processed.
    Skips our own bot replies (they start with BOT_PREFIX).
    """
    try:
        conn = sqlite3.connect(DB_PATH, timeout=5)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("""
            SELECT id, content, timestamp
            FROM   messages
            WHERE  chat_jid    = ?
              AND  is_from_me  = 1
              AND  timestamp   > ?
              AND  content     != ''
            ORDER  BY timestamp ASC
        """, (SELF_JID, since.isoformat()))
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
    except Exception as e:
        print(f"[db] {e}")
        return []

    # Filter out bot replies in Python (safer than LIKE on emoji)
    return [r for r in rows if not r["content"].startswith(BOT_PREFIX)]


def parse_ts(raw) -> datetime:
    """Parse SQLite timestamp (RFC 3339 string or Unix int) into UTC datetime."""
    if isinstance(raw, (int, float)):
        return datetime.fromtimestamp(raw, tz=timezone.utc)
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except Exception:
        return datetime.now(timezone.utc)

# ── WhatsApp sending ──────────────────────────────────────────────────────────

def send_reply(text: str) -> bool:
    """Send a reply to Noah's self-chat via the bridge REST API."""
    try:
        resp = requests.post(BRIDGE_URL, json={
            "recipient": SELF_PHONE,
            "message":   BOT_PREFIX + text,
        }, timeout=10)
        return resp.json().get("success", False)
    except Exception as e:
        print(f"[send] {e}")
        return False

def send_to_contact(phone: str, message: str) -> str:
    """Send a WhatsApp message to any phone number."""
    try:
        resp = requests.post(BRIDGE_URL, json={
            "recipient": phone,
            "message":   message,
        }, timeout=10)
        r = resp.json()
        return "Sent." if r.get("success") else f"Failed: {r.get('message')}"
    except Exception as e:
        return f"Error: {e}"

# ── Claude via CLI ────────────────────────────────────────────────────────────

SYSTEM_PROMPT = (
    "You are a personal AI assistant for Noah, reachable via WhatsApp. "
    "Noah texts himself to give you tasks or ask questions. "
    "Rules: Be concise — WhatsApp is read on a phone, max ~200 words unless asked for detail. "
    "Use bullet points sparingly. Never expose internal error stack traces. "
    "Known contacts: Ariella Adler = 972548104400, Noah (self) = 972584967144."
)

def ask_claude(user_text: str) -> str:
    """
    Call the claude CLI in non-interactive (-p) mode.
    Uses Claude Code's existing authentication — no ANTHROPIC_API_KEY needed.
    Full tool use (Bash, Read, etc.) runs through the existing hook/guardrail system.
    """
    try:
        result = subprocess.run(
            [
                "claude", "-p", user_text,
                "--append-system-prompt", SYSTEM_PROMPT,
                "--allowedTools", "Bash,Read,Write,Edit",
                "--output-format", "text",
            ],
            stdin=subprocess.DEVNULL,   # suppress "no stdin" warning
            capture_output=True,
            text=True,
            timeout=120,
            cwd=r"C:\Users\noaha",
        )
        output = result.stdout.strip()
        if not output and result.returncode != 0:
            err = result.stderr.strip()
            return f"Claude error: {err[:200] if err else 'unknown'}"
        return output or "(no response)"
    except FileNotFoundError:
        return "Error: claude CLI not found. Is Claude Code installed?"
    except subprocess.TimeoutExpired:
        return "Timed out waiting for Claude (>2 min)."
    except Exception as e:
        return f"Error: {e}"

# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    last_seen = load_last_seen()
    print(f"[agent] Started. Watching self-chat since {last_seen.strftime('%H:%M:%S %Z')}")
    print(f"[agent] Text yourself on WhatsApp to send a task.\n")

    while True:
        try:
            messages = get_new_messages(last_seen)

            for msg in messages:
                ts      = parse_ts(msg["timestamp"])
                content = msg["content"].strip()

                print(f"\n[{ts.strftime('%H:%M:%S')}] Received: {content}")

                # Process with Claude
                reply = ask_claude(content)
                print(f"[reply] {reply[:120]}{'…' if len(reply) > 120 else ''}")

                # Send back to WhatsApp
                send_reply(reply)

                # Advance the cursor past this message
                last_seen = ts + timedelta(seconds=1)
                save_last_seen(last_seen)

        except KeyboardInterrupt:
            print("\n[agent] Stopped.")
            break
        except Exception as e:
            print(f"[loop error] {e}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
