"""
import_tickets.py
Imports tickets from a CSV or Excel export (ServiceNow, Jira, Zendesk, etc.)
into the it_tickets.db SQLite database used by text_to_sql.py.

Every import is tagged with a --source label identifying which entity,
business unit, or system the data came from. This is what enables
consolidating ticket data from multiple acquired companies, franchises,
or systems into a single dashboard.

Usage:
    python import_tickets.py your_export.csv --source "Acme Corp"
    python import_tickets.py your_export.xlsx --source "West Region Franchise"
    python import_tickets.py your_export.csv --source "Acme Corp" --preview
    python import_tickets.py your_export.csv --source "Acme Corp" --map priority="Sev"
"""

import pandas as pd
import sqlite3
import sys
import re
import argparse

DB_FILE = "it_tickets.db"

# ── Known column name variations across common ticketing systems ─────────
COLUMN_MAPPINGS = {
    "description": ["description", "summary", "short description", "issue", "title", "subject"],
    "category": ["category", "issue type", "type", "classification"],
    "priority": ["priority", "severity", "urgency", "sev"],
    "assigned_team": ["assigned_team", "assignment group", "team", "assigned team", "group", "assignee group"],
    "status": ["status", "state"],
    "created_date": ["created_date", "created", "opened", "date opened", "creation date", "open date"],
    "resolved_date": ["resolved_date", "resolved", "closed", "date closed", "resolution date", "close date"],
}

PRIORITY_MAP = {
    "p1": "Critical", "1": "Critical", "critical": "Critical", "highest": "Critical", "urgent": "Critical", "sev1": "Critical",
    "p2": "High", "2": "High", "high": "High", "sev2": "High",
    "p3": "Medium", "3": "Medium", "medium": "Medium", "moderate": "Medium", "sev3": "Medium",
    "p4": "Low", "4": "Low", "low": "Low", "lowest": "Low", "sev4": "Low",
}

# Different ticketing systems use different words for the same underlying state.
# Normalize all of them to one canonical value so queries don't need to know
# every synonym a source system might use.
STATUS_MAP = {
    "resolved": "Closed",
    "closed": "Closed",
    "complete": "Closed",
    "completed": "Closed",
    "done": "Closed",
    "fixed": "Closed",

    "open": "Open",
    "new": "Open",
    "created": "Open",

    "in progress": "In Progress",
    "wip": "In Progress",
    "work in progress": "In Progress",
    "active": "In Progress",
    "assigned": "In Progress",

    "pending": "Pending",
    "on hold": "Pending",
    "waiting": "Pending",
    "blocked": "Pending",

    "cancelled": "Cancelled",
    "canceled": "Cancelled",
    "rejected": "Cancelled",
    "duplicate": "Cancelled",
}


def normalize_status(value):
    if pd.isna(value):
        return "Open"
    raw = str(value).strip().lower()
    return STATUS_MAP.get(raw, str(value).strip().title())


def normalize_column_name(col):
    return re.sub(r"[^a-z0-9]", " ", str(col).lower()).strip()


def auto_map_columns(df):
    normalized_source = {normalize_column_name(c): c for c in df.columns}
    mapping = {}
    unmapped_targets = []

    for target_field, aliases in COLUMN_MAPPINGS.items():
        matched = None
        for alias in aliases:
            alias_norm = normalize_column_name(alias)
            if alias_norm in normalized_source:
                matched = normalized_source[alias_norm]
                break
        if matched:
            mapping[target_field] = matched
        else:
            unmapped_targets.append(target_field)

    return mapping, unmapped_targets


def normalize_priority(value):
    if pd.isna(value):
        return "Medium"
    raw = str(value).strip().lower()

    # Direct match first (e.g. "high", "p2", "3")
    if raw in PRIORITY_MAP:
        return PRIORITY_MAP[raw]

    # Handle formats like "4 - Low", "P2 - High", "1: Critical"
    parts = re.split(r"[\s\-:]+", raw)
    for part in parts:
        if part in PRIORITY_MAP:
            return PRIORITY_MAP[part]

    # Nothing matched - fall back to title-cased original rather than silently defaulting
    return str(value).strip().title()


def normalize_date(value):
    if pd.isna(value):
        return None
    try:
        return pd.to_datetime(value).strftime("%Y-%m-%d")
    except Exception:
        return None


def load_file(file_path):
    if file_path.lower().endswith(".csv"):
        return pd.read_csv(file_path)
    elif file_path.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(file_path)
    else:
        raise ValueError("File must be .csv, .xlsx, or .xls")


def parse_manual_overrides(override_args):
    """Parse --map field=ColumnName arguments into a dict."""
    overrides = {}
    if not override_args:
        return overrides
    for item in override_args:
        if "=" in item:
            field, column = item.split("=", 1)
            overrides[field.strip()] = column.strip()
    return overrides


def import_tickets(file_path, source_entity, manual_overrides=None, preview=False):
    df = load_file(file_path)
    print(f"Loaded {len(df)} rows from {file_path}")
    print(f"Source entity: {source_entity}")
    print(f"Source columns: {list(df.columns)}\n")

    mapping, unmapped = auto_map_columns(df)

    if manual_overrides:
        for field, column_name in manual_overrides.items():
            if column_name in df.columns:
                mapping[field] = column_name
                if field in unmapped:
                    unmapped.remove(field)
            else:
                print(f"  Warning: override column '{column_name}' not found in file, ignoring.")

    print("Column mapping:")
    for target, source in mapping.items():
        print(f"  {target:20s} <- '{source}'")
    if unmapped:
        print(f"\n  Not found in source (will use defaults): {unmapped}")
        print(f"  Tip: use --map field=YourColumnName to fix this, e.g.:")
        print(f"       --map " + " --map ".join(f'{f}="ColumnName"' for f in unmapped))
    print()

    if "description" not in mapping:
        print("ERROR: Could not find a description/summary column. Cannot import without it.")
        print(f"Tip: use --map description=\"YourColumnName\"")
        sys.exit(1)

    records = []
    skipped = 0

    for idx, row in df.iterrows():
        try:
            description = str(row[mapping["description"]]).strip()
            if not description or description.lower() == "nan":
                skipped += 1
                continue

            raw_created = row[mapping["created_date"]] if "created_date" in mapping else None
            raw_resolved = row[mapping["resolved_date"]] if "resolved_date" in mapping else None

            record = {
                "source_entity": source_entity,
                "description": description,
                "category": str(row[mapping["category"]]).strip() if "category" in mapping else "Other",
                "priority": normalize_priority(row[mapping["priority"]]) if "priority" in mapping else "Medium",
                "assigned_team": str(row[mapping["assigned_team"]]).strip() if "assigned_team" in mapping else "Unassigned",
                "status": normalize_status(row[mapping["status"]]) if "status" in mapping else "Open",
                "created_date": normalize_date(raw_created),
                "resolved_date": normalize_date(raw_resolved),
            }

            if pd.notna(raw_created) and pd.notna(raw_resolved):
                try:
                    created_ts = pd.to_datetime(raw_created)
                    resolved_ts = pd.to_datetime(raw_resolved)
                    hours = round((resolved_ts - created_ts).total_seconds() / 3600, 2)
                    record["resolution_hours"] = hours if hours >= 0 else None
                except Exception:
                    record["resolution_hours"] = None
            else:
                record["resolution_hours"] = None

            records.append(record)
        except Exception as e:
            skipped += 1
            print(f"  Skipped row {idx}: {e}")

    print(f"Parsed {len(records)} valid tickets, skipped {skipped} rows.\n")

    if preview:
        print("=== PREVIEW MODE - no data written to database ===\n")
        for r in records[:5]:
            print(r)
        if len(records) > 5:
            print(f"... and {len(records) - 5} more rows")
        return

    if not records:
        print("Nothing to import.")
        return

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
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

    cursor.executemany("""
        INSERT INTO tickets
        (source_entity, description, category, priority, assigned_team, status, created_date, resolved_date, resolution_hours)
        VALUES (:source_entity, :description, :category, :priority, :assigned_team, :status, :created_date, :resolved_date, :resolution_hours)
    """, records)

    conn.commit()
    total = cursor.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    entities = cursor.execute("SELECT COUNT(DISTINCT source_entity) FROM tickets").fetchone()[0]
    conn.close()

    print(f"Imported {len(records)} tickets into {DB_FILE}")
    print(f"Database now contains {total} total tickets across {entities} source entities.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import tickets from CSV/Excel into the SQL database")
    parser.add_argument("file", help="Path to the CSV or Excel export file")
    parser.add_argument("--source", required=True, help='Name of the source entity, e.g. --source "Acme Corp" or --source "West Region Franchise"')
    parser.add_argument("--preview", action="store_true", help="Show what would be imported without writing to the database")
    parser.add_argument("--map", action="append", help='Manually map a field, e.g. --map priority="Sev Level"')
    args = parser.parse_args()

    overrides = parse_manual_overrides(args.map)
    import_tickets(args.file, source_entity=args.source, manual_overrides=overrides, preview=args.preview)