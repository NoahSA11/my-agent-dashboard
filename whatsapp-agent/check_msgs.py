import sqlite3
DB = r"C:\Users\noaha\whatsapp-mcp\whatsapp-bridge\store\messages.db"
conn = sqlite3.connect(DB)
cur = conn.cursor()
cur.execute(
    "SELECT timestamp, is_from_me, content FROM messages "
    "WHERE chat_jid='972584967144@s.whatsapp.net' "
    "ORDER BY timestamp DESC LIMIT 8"
)
for row in cur.fetchall():
    ts, me, content = row
    print(f"{ts} | me={me} | {content[:100]}")
conn.close()
