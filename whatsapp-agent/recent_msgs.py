import sqlite3, sys
sys.stdout.reconfigure(encoding="utf-8")
DB = r"C:\Users\noaha\whatsapp-mcp\whatsapp-bridge\store\messages.db"
conn = sqlite3.connect(DB)
cur = conn.cursor()

# Get ALL recent messages across all chats
cur.execute(
    "SELECT timestamp, chat_jid, is_from_me, content FROM messages "
    "ORDER BY timestamp DESC LIMIT 5"
)
print("=== Most recent 5 messages in DB ===")
for r in cur.fetchall():
    ts, jid, me, content = r
    print(f"{ts} | {jid[:30]} | me={me} | {str(content)[:60]}")

# Test direct send via bridge
import requests, json
print("\n=== Testing bridge send ===")
try:
    resp = requests.post("http://localhost:8080/api/send", json={
        "recipient": "972584967144",
        "message": "[Claude] Agent test — if you see this, the end-to-end works!"
    }, timeout=10)
    print(f"Status: {resp.status_code}")
    print(f"Body: {resp.text[:200]}")
except Exception as e:
    print(f"Error: {e}")

conn.close()
