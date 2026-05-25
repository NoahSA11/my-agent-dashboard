import sqlite3
DB = r"C:\Users\noaha\whatsapp-mcp\whatsapp-bridge\store\messages.db"
conn = sqlite3.connect(DB)
cur = conn.cursor()
cur.execute("SELECT DISTINCT chat_jid FROM messages WHERE chat_jid LIKE '%972584967144%'")
results = cur.fetchall()
print("JIDs containing 972584967144:")
for r in results:
    print(" ", r[0])
if not results:
    print("  (none found)")
conn.close()

# Also check bridge health
import requests
try:
    r = requests.get("http://localhost:8080/api/chats", timeout=3)
    print(f"\nBridge /api/chats: {r.status_code}")
except Exception as e:
    print(f"\nBridge not reachable: {e}")
