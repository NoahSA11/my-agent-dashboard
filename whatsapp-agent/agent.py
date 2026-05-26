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

SELF_PHONE       = "972584967144"
SELF_JID         = f"{SELF_PHONE}@s.whatsapp.net"
DB_PATH          = r"C:\Users\noaha\whatsapp-mcp\whatsapp-bridge\store\messages.db"
BRIDGE_URL       = "http://localhost:8080/api/send"
STATE_FILE       = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
HISTORY_FILE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "conversation_history.json")
POLL_INTERVAL    = 5     # seconds between polls
BOT_PREFIX       = "[Claude] "  # prefix on every reply so we skip our own messages
CMD_PREFIX       = "!"          # Noah triggers the agent by starting a message with !
SESSION_TIMEOUT  = 1800  # seconds of inactivity before conversation resets (30 min)
MAX_HISTORY      = 20    # max messages kept (10 exchanges)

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

# ── Conversation history ───────────────────────────────────────────────────────

def load_history() -> list[dict]:
    """
    Load the rolling conversation history.
    Returns an empty list if the file is missing or the session has timed out.
    """
    try:
        with open(HISTORY_FILE) as f:
            data = json.load(f)
        last_activity_str = data.get("last_activity")
        if not last_activity_str:
            return []
        last_activity = datetime.fromisoformat(last_activity_str)
        elapsed = (datetime.now(timezone.utc) - last_activity).total_seconds()
        if elapsed > SESSION_TIMEOUT:
            print(f"[history] Session expired ({elapsed/60:.0f} min idle) — starting fresh")
            return []
        return data.get("messages", [])
    except Exception:
        return []

def save_history(messages: list[dict]):
    """Persist conversation history with a last-activity timestamp."""
    # Trim to max length (keep the most recent messages)
    if len(messages) > MAX_HISTORY:
        messages = messages[-MAX_HISTORY:]
    with open(HISTORY_FILE, "w") as f:
        json.dump({
            "last_activity": datetime.now(timezone.utc).isoformat(),
            "messages": messages,
        }, f, indent=2)

def build_prompt(user_text: str, history: list[dict]) -> str:
    """
    Prepend conversation history to the user's message so Claude has context.
    Format mirrors a natural chat transcript Claude can follow.
    """
    if not history:
        return user_text

    lines = [f"[Conversation so far — {len(history) // 2} exchange(s)]"]
    for msg in history:
        speaker = "Noah" if msg["role"] == "user" else "You"
        lines.append(f"{speaker}: {msg['content']}")
    lines.append("")
    lines.append(f"[Noah's new message]\n{user_text}")
    return "\n".join(lines)

# ── Message polling ───────────────────────────────────────────────────────────

def get_new_messages(since: datetime) -> list[dict]:
    """
    Watch ALL chats for messages Noah sends that start with CMD_PREFIX (!).
    WhatsApp's self-chat doesn't sync to linked devices (bridge limitation),
    so instead Noah triggers the agent from any chat by starting with '!'.
    Reply always goes back to SELF_JID (Noah's self-chat / Saved Messages).

    Filters timestamp in Python to avoid SQLite 'T'-vs-' ' string comparison bug.
    """
    try:
        conn = sqlite3.connect(DB_PATH, timeout=5)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("""
            SELECT id, content, timestamp, chat_jid
            FROM   messages
            WHERE  is_from_me = 1
              AND  content    != ''
            ORDER  BY timestamp ASC
        """)
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
    except Exception as e:
        print(f"[db] {e}")
        return []

    # Filter by timestamp in Python — avoids SQLite 'T' vs ' ' string-comparison bug
    rows = [r for r in rows if parse_ts(r["timestamp"]) > since]
    # Only process messages that start with CMD_PREFIX and are not bot replies
    return [
        r for r in rows
        if r["content"].startswith(CMD_PREFIX)
        and not r["content"].startswith(BOT_PREFIX)
    ]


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
    "You are a personal AI assistant for Noah Adler, reachable via WhatsApp. "
    "Noah sends you tasks by typing '!' followed by his request in any WhatsApp chat. "
    "Your replies are sent back to his Saved Messages (self-chat). "
    "\n\n"
    "CAPABILITIES — use these tools proactively:\n"
    "• WhatsApp: send messages to contacts, read recent chats, search contacts\n"
    "• Gmail: search/read emails, draft replies\n"
    "• Google Calendar: list events, create/update events, suggest times\n"
    "• Google Drive: search and read files\n"
    "• Spotify: check what's playing, search music, control playback\n"
    "• Computer: run PowerShell commands, read/write files (via Bash tool)\n"
    "\n"
    "KNOWN CONTACTS:\n"
    "• Ariella❤️ Adler (Noah's partner): WhatsApp 972548104400\n"
    "• Noah himself: 972584967144\n"
    "\n"
    "RULES:\n"
    "• Be concise — WhatsApp is read on a phone. Max ~150 words unless detail is requested.\n"
    "• Use bullet points sparingly. Plain prose is usually better.\n"
    "• Never expose stack traces. Summarise failures plainly.\n"
    "• When sending a WhatsApp message on Noah's behalf, confirm what you sent.\n"
    "• When running a shell command, briefly state what you're doing.\n"
    "• Messages from the LinkedIn Content Agent (ending in '— LinkedIn Agent ✓') are scheduled\n"
    "  notifications for Noah — do NOT re-process or reply to them automatically.\n"
)

# Tools allowed for the claude subprocess.
# MCP tools inherit the user-level MCP config automatically.
ALLOWED_TOOLS = ",".join([
    "Bash",
    "Read",
    "Write",
    "Edit",
    # WhatsApp MCP (local bridge at :8000)
    "mcp__whatsapp__send_message",
    "mcp__whatsapp__list_messages",
    "mcp__whatsapp__list_chats",
    "mcp__whatsapp__search_contacts",
    "mcp__whatsapp__get_chat",
    "mcp__whatsapp__get_direct_chat_by_contact",
    "mcp__whatsapp__get_last_interaction",
    "mcp__whatsapp__get_contact_chats",
    "mcp__whatsapp__get_message_context",
    # Gmail
    "mcp__claude_ai_Gmail__search_threads",
    "mcp__claude_ai_Gmail__get_thread",
    "mcp__claude_ai_Gmail__create_draft",
    "mcp__claude_ai_Gmail__list_labels",
    # Google Calendar
    "mcp__claude_ai_Google_Calendar__list_events",
    "mcp__claude_ai_Google_Calendar__create_event",
    "mcp__claude_ai_Google_Calendar__update_event",
    "mcp__claude_ai_Google_Calendar__list_calendars",
    "mcp__claude_ai_Google_Calendar__suggest_time",
    # Google Drive
    "mcp__claude_ai_Google_Drive__search_files",
    "mcp__claude_ai_Google_Drive__read_file_content",
    "mcp__claude_ai_Google_Drive__list_recent_files",
    # Spotify
    "mcp__claude_ai_Spotify__get_currently_playing",
    "mcp__claude_ai_Spotify__search",
    "mcp__claude_ai_Spotify__fetch_tracks",
])

def ask_claude(user_text: str, history: list[dict]) -> tuple[str, list[dict]]:
    """
    Call the claude CLI in non-interactive (-p) mode with conversation history.
    Uses Claude Code's existing authentication — no ANTHROPIC_API_KEY needed.
    MCP tools (WhatsApp, Gmail, Calendar, Drive, Spotify) are available via
    the user-level MCP config inherited by the subprocess.
    Shell commands go through the PreToolUse hook / guardrail system.

    Returns (reply_text, updated_history).
    """
    prompt = build_prompt(user_text, history)
    try:
        result = subprocess.run(
            [
                "claude", "-p", prompt,
                "--append-system-prompt", SYSTEM_PROMPT,
                "--allowedTools", ALLOWED_TOOLS,
                "--output-format", "text",
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",     # avoid cp1252 decode errors on Windows
            timeout=180,          # 3 min — MCP calls can be slow
            cwd=r"C:\Users\noaha",
        )
        output = result.stdout.strip()
        if not output and result.returncode != 0:
            err = result.stderr.strip()
            return f"Claude error: {err[:200] if err else 'unknown'}", history
        reply = output or "(no response)"
    except FileNotFoundError:
        return "Error: claude CLI not found. Is Claude Code installed?", history
    except subprocess.TimeoutExpired:
        return "Timed out waiting for Claude (>3 min).", history
    except Exception as e:
        return f"Error: {e}", history

    # Append this exchange to history
    updated = history + [
        {"role": "user",      "content": user_text},
        {"role": "assistant", "content": reply},
    ]
    return reply, updated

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

                chat = msg.get("chat_jid", SELF_JID)
                print(f"\n[{ts.strftime('%H:%M:%S')}] Received from {chat}: {content}")

                # Strip the ! trigger prefix before sending to Claude
                prompt = content.lstrip(CMD_PREFIX).strip()

                # Load history (checks timeout, returns [] if session expired)
                history = load_history()
                is_new_session = len(history) == 0

                # Process with Claude
                reply, updated_history = ask_claude(prompt, history)
                print(f"[reply] {reply[:120]}{'…' if len(reply) > 120 else ''}")

                # Persist the updated history
                save_history(updated_history)

                # If session was fresh, prepend a subtle indicator
                if is_new_session and len(updated_history) > 2:
                    pass  # first message — no need to flag anything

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
