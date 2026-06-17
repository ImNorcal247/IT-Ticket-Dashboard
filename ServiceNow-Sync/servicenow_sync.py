"""
servicenow_sync.py
Pulls incidents from ServiceNow's Table API and syncs them into the local
it_tickets.db database, using the same normalization logic (STATUS_MAP,
PRIORITY_MAP) as import_tickets.py.

Designed against a mock ServiceNow API for learning (see mock_servicenow.py).
To point this at a REAL ServiceNow instance, change:
    BASE_URL    -> https://your-instance.service-now.com
    USERNAME    -> your real username
    PASSWORD    -> your real password (better: use OAuth in production)
The sync logic itself does not need to change.

Usage:
    python servicenow_sync.py              (incremental sync since last run)
    python servicenow_sync.py --full        (full resync, ignores last sync time)
"""

import requests
import sqlite3
import re
import argparse
from datetime import datetime
from pathlib import Path

# ── Connection settings ────────────────────────────────────────
# Pointed at the local mock server for now. Swap these for a real
# ServiceNow developer instance when you have one.
BASE_URL = "http://127.0.0.1:5000"
USERNAME = "admin"
PASSWORD = "mockpass123"

# Name of the entity this ServiceNow instance represents. If you're
# consolidating data from multiple acquired companies or franchises,
# each one should run its own copy of this script with its own
# SOURCE_ENTITY name (and likely its own BASE_URL/credentials).
SOURCE_ENTITY = "Acme Corp HQ (ServiceNow)"

DB_FILE = "it_tickets.db"
SYNC_STATE_FILE = "last_sync.txt"

# ServiceNow's "state" field is numeric and maps to specific meanings.
# These are ServiceNow's actual default incident state values.
SERVICENOW_STATE_MAP = {
    "1": "Open",          # New
    "2": "In Progress",   # In Progress
    "3": "Pending",       # On Hold
    "6": "Closed",        # Resolved
    "7": "Closed",        # Closed
    "8": "Cancelled",      # Cancelled
}

# ServiceNow's priority field is numeric too.
SERVICENOW_PRIORITY_MAP = {
    "1": "Critical",
    "2": "High",
    "3": "Medium",
    "4": "Low",
    "5": "Low",
}


def get_last_sync_time():
    path = Path(SYNC_STATE_FILE)
    if not path.exists():
        return None
    return path.read_text().strip()


def set_last_sync_time(timestamp):
    Path(SYNC_STATE_FILE).write_text(timestamp)


def fetch_incidents(since=None, limit=100, offset=0):
    params = {"sysparm_limit": limit, "sysparm_offset": offset}
    if since:
        params["sysparm_query"] = f"sys_updated_on>{since}"

    response = requests.get(
        f"{BASE_URL}/api/now/table/incident",
        params=params,
        auth=(USERNAME, PASSWORD),
        timeout=15,
    )

    if response.status_code == 401:
        raise PermissionError("Authentication failed - check USERNAME/PASSWORD")
    response.raise_for_status()

    return response.json()["result"]


def fetch_all_incidents(since=None):
    """Page through results so this scales beyond a single batch,
    same pattern needed for a real ServiceNow instance with thousands
    of records."""
    all_records = []
    offset = 0
    page_size = 100

    while True:
        batch = fetch_incidents(since=since, limit=page_size, offset=offset)
        if not batch:
            break
        all_records.extend(batch)
        if len(batch) < page_size:
            break
        offset += page_size

    return all_records


def normalize_incident(raw):
    return {
        "sys_id": raw["sys_id"],
        "source_entity": SOURCE_ENTITY,
        "description": raw.get("short_description", "").strip() or "No description provided",
        "category": str(raw.get("category", "other")).strip().title(),
        "priority": SERVICENOW_PRIORITY_MAP.get(str(raw.get("priority")), "Medium"),
        "assigned_team": raw.get("assignment_group", "Unassigned").strip(),
        "status": SERVICENOW_STATE_MAP.get(str(raw.get("state")), "Open"),
        "created_date": (raw.get("sys_created_on") or "")[:10] or None,
        "resolved_date": (raw.get("resolved_at") or "")[:10] or None,
    }


def calculate_resolution_hours(raw):
    created = raw.get("sys_created_on")
    resolved = raw.get("resolved_at")
    if not created or not resolved:
        return None
    try:
        created_ts = datetime.strptime(created, "%Y-%m-%d %H:%M:%S")
        resolved_ts = datetime.strptime(resolved, "%Y-%m-%d %H:%M:%S")
        hours = round((resolved_ts - created_ts).total_seconds() / 3600, 2)
        return hours if hours >= 0 else None
    except Exception:
        return None


def upsert_tickets(records):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sys_id TEXT UNIQUE,
        source_entity TEXT,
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

    inserted, updated = 0, 0

    for record in records:
        existing = cursor.execute(
            "SELECT id FROM tickets WHERE sys_id = ?", (record["sys_id"],)
        ).fetchone()

        if existing:
            cursor.execute("""
                UPDATE tickets SET
                    source_entity=:source_entity, description=:description, category=:category,
                    priority=:priority, assigned_team=:assigned_team, status=:status,
                    created_date=:created_date, resolved_date=:resolved_date,
                    resolution_hours=:resolution_hours
                WHERE sys_id=:sys_id
            """, record)
            updated += 1
        else:
            cursor.execute("""
                INSERT INTO tickets
                (sys_id, source_entity, description, category, priority, assigned_team, status,
                 created_date, resolved_date, resolution_hours)
                VALUES (:sys_id, :source_entity, :description, :category, :priority, :assigned_team,
                        :status, :created_date, :resolved_date, :resolution_hours)
            """, record)
            inserted += 1

    conn.commit()
    conn.close()
    return inserted, updated


def run_sync(full_resync=False):
    since = None if full_resync else get_last_sync_time()

    if since:
        print(f"Incremental sync - pulling records updated after {since}")
    else:
        print("Full sync - pulling all records (no previous sync time found)")

    sync_started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        raw_records = fetch_all_incidents(since=since)
    except PermissionError as e:
        print(f"ERROR: {e}")
        return
    except requests.exceptions.ConnectionError:
        print(f"ERROR: Could not connect to {BASE_URL}. Is the API/mock server running?")
        return

    print(f"Fetched {len(raw_records)} records from ServiceNow\n")

    if not raw_records:
        print("Nothing new to sync.")
        set_last_sync_time(sync_started_at)
        return

    normalized = []
    for raw in raw_records:
        record = normalize_incident(raw)
        record["resolution_hours"] = calculate_resolution_hours(raw)
        normalized.append(record)
        print(f"  [{record['status']:12s}] {record['description'][:60]}")

    inserted, updated = upsert_tickets(normalized)
    set_last_sync_time(sync_started_at)

    print(f"\nSync complete: {inserted} new tickets, {updated} updated tickets.")
    print(f"Next incremental sync will pull anything updated after {sync_started_at}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sync incidents from ServiceNow into local database")
    parser.add_argument("--full", action="store_true", help="Force a full resync, ignoring last sync timestamp")
    args = parser.parse_args()

    run_sync(full_resync=args.full)