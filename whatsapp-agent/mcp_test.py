"""Quick test: does claude -p have access to MCP tools in subprocess mode?"""
import subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")

result = subprocess.run(
    [
        "claude", "-p",
        "Use the mcp__whatsapp__list_chats tool to list the 3 most recent WhatsApp chat names. Reply with just the list.",
        "--allowedTools", "mcp__whatsapp__list_chats",
        "--output-format", "text",
    ],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    timeout=60,
    cwd=r"C:\Users\noaha",
)
print("=== STDOUT ===")
print(result.stdout[:500])
print("=== STDERR ===")
print(result.stderr[:300])
print("=== EXIT CODE ===", result.returncode)
