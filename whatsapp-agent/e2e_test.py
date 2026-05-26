"""
End-to-end test for the WhatsApp agent.
Exercises the full code path: ask_claude() -> send_reply() -> bridge.
"""
import sys, subprocess, requests

sys.stdout.reconfigure(encoding="utf-8")

BRIDGE_URL = "http://localhost:8080/api/send"
SELF_PHONE  = "972584967144"
BOT_PREFIX  = "[Claude] "

SYSTEM_PROMPT = (
    "You are a personal AI assistant for Noah, reachable via WhatsApp. "
    "Noah texts himself to give you tasks or ask questions. "
    "Rules: Be concise — WhatsApp is read on a phone, max ~200 words unless asked for detail. "
    "Use bullet points sparingly. Never expose internal error stack traces. "
    "Known contacts: Ariella Adler = 972548104400, Noah (self) = 972584967144."
)

def ask_claude(user_text):
    result = subprocess.run(
        [
            "claude", "-p", user_text,
            "--append-system-prompt", SYSTEM_PROMPT,
            "--allowedTools", "Bash,Read,Write,Edit",
            "--output-format", "text",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
        cwd=r"C:\Users\noaha",
    )
    output = result.stdout.strip()
    if not output and result.returncode != 0:
        return f"Claude error: {result.stderr.strip()[:200]}"
    return output or "(no response)"

def send_reply(text):
    resp = requests.post(BRIDGE_URL, json={
        "recipient": SELF_PHONE,
        "message":   BOT_PREFIX + text,
    }, timeout=10)
    return resp.json()

print("=== WhatsApp Agent End-to-End Test ===\n")

print("Step 1: Calling claude CLI...")
reply = ask_claude("Say hello and confirm you are Noah's WhatsApp assistant. One sentence only.")
print(f"  Claude replied: {reply}\n")

if not reply or reply.startswith("Error") or reply.startswith("Claude error"):
    print("FAIL: Claude CLI did not respond correctly.")
    sys.exit(1)

print("Step 2: Sending reply via WhatsApp bridge...")
result = send_reply(reply)
print(f"  Bridge response: {result}\n")

if result.get("success"):
    print("SUCCESS: End-to-end test passed.")
    print(f"  Message '{BOT_PREFIX}{reply[:60]}...' sent to self-chat.")
else:
    print(f"FAIL: Bridge rejected send: {result}")
    sys.exit(1)
