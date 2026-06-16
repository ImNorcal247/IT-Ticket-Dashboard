import sqlite3

conn = sqlite3.connect("it_tickets.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    description TEXT,
    category TEXT,
    priority TEXT,
    assigned_team TEXT,
    status TEXT,
    created_date TEXT,
    resolved_date TEXT,
    resolution_hours REAL
)
""")

sample_tickets = [
    (1, "Office internet outage", "Network", "Critical", "Network Operations", "Resolved", "2026-05-02", "2026-05-02", 2.5),
    (2, "User locked out of AD account", "Access Management", "Low", "Desktop Support", "Resolved", "2026-05-03", "2026-05-03", 0.5),
    (3, "Salesforce login failure", "Access Management", "Medium", "Desktop Support", "Resolved", "2026-05-04", "2026-05-04", 1.0),
    (4, "Ransomware detected on workstation", "Security", "Critical", "Security Team", "Resolved", "2026-05-05", "2026-05-06", 18.0),
    (5, "VPN connection dropping", "Network", "High", "Network Operations", "Resolved", "2026-05-06", "2026-05-06", 3.0),
    (6, "Slow SQL Server performance", "Database", "Medium", "Database Team", "Resolved", "2026-05-08", "2026-05-09", 12.0),
    (7, "Email outage company-wide", "Email", "Critical", "Email Admin", "Resolved", "2026-05-10", "2026-05-10", 1.5),
    (8, "Wireless dead zone in conference room", "Network", "Low", "Network Operations", "Resolved", "2026-05-11", "2026-05-12", 20.0),
    (9, "Server hardware failure - disk error", "Hardware", "High", "Infrastructure", "Resolved", "2026-05-12", "2026-05-13", 14.0),
    (10, "PCI compliance scan failure", "Security", "High", "Security Team", "Resolved", "2026-05-14", "2026-05-15", 24.0),
    (11, "Account lockout - multiple users", "Access Management", "Medium", "Desktop Support", "Resolved", "2026-05-15", "2026-05-15", 4.0),
    (12, "VPN certificate expired", "Network", "High", "Network Operations", "Resolved", "2026-05-18", "2026-05-18", 2.0),
    (13, "Database backup failure", "Database", "Critical", "Database Team", "Resolved", "2026-05-20", "2026-05-20", 6.0),
    (14, "Phishing email reported", "Security", "Medium", "Security Team", "Resolved", "2026-05-22", "2026-05-22", 1.0),
    (15, "Office internet outage - ISP issue", "Network", "Critical", "Network Operations", "Resolved", "2026-05-25", "2026-05-25", 3.5),
]

cursor.executemany("""
INSERT OR REPLACE INTO tickets 
(id, description, category, priority, assigned_team, status, created_date, resolved_date, resolution_hours)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
""", sample_tickets)

conn.commit()
conn.close()

print(f"✓ Database created with {len(sample_tickets)} sample tickets")