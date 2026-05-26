"""Watch the messages DB for any new entries — run this, then send yourself a WhatsApp."""
import sqlite3, sys, time
sys.stdout.reconfigure(encoding="utf-8")

DB = r"C:\Users\noaha\whatsapp-mcp\whatsapp-bridge\store\messages.db"

def get_latest(conn):
    cur = conn.cursor()
    cur.execute("SELECT rowid, timestamp, chat_jid, is_from_me, content FROM messages ORDER BY rowid DESC LIMIT 1")
    return cur.fetchone()

conn = sqlite3.connect(DB)
last = get_latest(conn)
last_rowid = last[0] if last else 0
print(f"Watching DB for new messages (last rowid={last_rowid})...")
print("Send yourself a WhatsApp message now.\n")

for _ in range(60):  # watch for 60 seconds
    cur = conn.cursor()
    cur.execute(
        "SELECT rowid, timestamp, chat_jid, is_from_me, content FROM messages WHERE rowid > ? ORDER BY rowid ASC",
        (last_rowid,)
    )
    new_rows = cur.fetchall()
    for row in new_rows:
        rowid, ts, jid, me, content = row
        last_rowid = rowid
        print(f"NEW MESSAGE: rowid={rowid}")
        print(f"  timestamp={ts}")
        print(f"  chat_jid={jid}")
        print(f"  is_from_me={me}")
        print(f"  content={str(content)[:100]!r}")
        print()
    time.sleep(1)

print("Done watching.")
conn.close()
