import sqlite3, sys, json
from datetime import datetime, timezone
sys.stdout.reconfigure(encoding="utf-8")

DB = r"C:\Users\noaha\whatsapp-mcp\whatsapp-bridge\store\messages.db"
STATE_FILE = r"C:\Users\noaha\my-agent-dashboard\whatsapp-agent\state.json"

# Load state
with open(STATE_FILE) as f:
    state = json.load(f)
last_seen_str = state["last_seen"]
last_seen = datetime.fromisoformat(last_seen_str)
print(f"state.json last_seen: {last_seen_str}")
print(f"  (parsed as): {last_seen}")
print()

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# Show ALL self-chat messages with timestamps
cur.execute(
    "SELECT timestamp, is_from_me, content FROM messages "
    "WHERE chat_jid='972584967144@s.whatsapp.net' "
    "ORDER BY timestamp DESC LIMIT 10"
)
rows = cur.fetchall()
print(f"=== Last 10 messages in self-chat ===")
for r in rows:
    ts_raw = r["timestamp"]
    try:
        ts_parsed = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
        newer = ts_parsed > last_seen
    except:
        ts_parsed = "parse error"
        newer = False
    print(f"  ts_raw={ts_raw!r}")
    print(f"  ts_parsed={ts_parsed}")
    print(f"  newer_than_last_seen={newer}")
    print(f"  is_from_me={r['is_from_me']} | content={str(r['content'])[:60]!r}")
    print()

conn.close()

# Also show what the SQL query produces with the current comparison
conn2 = sqlite3.connect(DB)
conn2.row_factory = sqlite3.Row
cur2 = conn2.cursor()
cur2.execute(
    "SELECT timestamp, content FROM messages "
    "WHERE chat_jid='972584967144@s.whatsapp.net' "
    "AND is_from_me=1 AND timestamp > ? AND content != '' "
    "ORDER BY timestamp ASC",
    (last_seen_str,)
)
sql_results = cur2.fetchall()
print(f"=== SQL query results (timestamp > '{last_seen_str}') ===")
if sql_results:
    for r in sql_results:
        print(f"  {r['timestamp']} | {str(r['content'])[:60]!r}")
else:
    print("  (none — this is the bug if messages exist above)")
conn2.close()
