import sqlite3

conn = sqlite3.connect("it_tickets.db")
conn.execute("UPDATE tickets SET status = 'Closed' WHERE status = 'Resolved'")
conn.commit()
print("Rows updated:", conn.total_changes)
conn.close()