# IT Ticket Consolidation Dashboard
### Browser-based dashboard that consolidates IT ticket data from multiple systems, companies, or franchises into a single source of truth — with natural language Q&A, transforming your questions into effective SQL queries. 

## The Problem

When a company acquires another business, or operates independent
franchises or properties, IT ticketing data almost never lives in one
system. One entity runs ServiceNow, another runs Jira, a recently
acquired franchise is still tracking tickets in a spreadsheet.
Leadership wants one view of operational health across all of it, and
getting there usually means months of manual reconciliation — different
systems use different labels for the same thing ("Resolved" vs.
"Closed", "P2" vs. "High"), different team names, different export
formats.

This tool solves that. It ingests ticket data from any source — CSV/Excel
exports, or a live ServiceNow API sync — normalizes it into one
consistent schema, tags every ticket with which entity it came from,
and surfaces the consolidated result in a dashboard with charts,
filtering, and a natural language Q&A layer.

---

## What It Does

**📊 Dashboard Tab**
- Live metrics: total tickets, source entity count, open/in-progress count, critical priority count, average resolution time
- Tickets by source entity (bar chart) — see ticket volume across every consolidated company/franchise/system at a glance
- Tickets by priority (bar chart)
- Tickets by category (donut chart)
- Ticket volume over time (line chart)
- Average resolution time by team (horizontal bar chart)
- Filterable by **source entity** and **assigned team** — the team list automatically narrows to whichever entity is selected, so you're never shown team names that belong to a different company
- Raw data table for drilling into specifics

**💬 Ask a Question Tab**
- Natural language → SQL → grounded answer, powered by Claude
- Schema-aware: Claude knows which entities, teams, categories, and statuses actually exist in your data, so questions like *"which entity has the most open critical tickets"* work correctly
- Built-in safety: only SELECT queries are ever executed, validated at two layers
- Shows the generated SQL and raw results on request, for transparency

---

## Screenshots

<img width="2814" height="1446" alt="{8EA4A61A-C80F-4C8F-ABAA-53E0D61B5774}" src="https://github.com/user-attachments/assets/e4282967-be02-4eea-ae86-051bc8028704" />
<img width="2817" height="1164" alt="{EFA6731D-E5CD-48CD-AF90-4ACE6BBB3BC4}" src="https://github.com/user-attachments/assets/b66dfe67-b802-48ce-a507-dd088e9e5e1c" />
<img width="2788" height="1108" alt="{AAE9F870-AF98-44AF-83B5-E3A64CB8D26B}" src="https://github.com/user-attachments/assets/0d9106bb-8135-4170-bb2c-84c8e756df73" />
<img width="2806" height="1474" alt="{B785614D-1A9E-4364-9B03-02E1570E15ED}" src="https://github.com/user-attachments/assets/c8b3aa99-8887-41b8-ac7e-1d2b6809d87c" />
<img width="2607" height="979" alt="{EBCB8857-E399-4E76-8065-9CBC30DD43EB}" src="https://github.com/user-attachments/assets/dc242652-33d1-4333-b3a1-755b01c97131" />

---

## Architecture

This repo contains the full pipeline: data ingestion (CSV/Excel import
and ServiceNow sync), normalization, storage, and the dashboard itself.

```
Multiple ticket sources
   ├── CSV/Excel export (any system)  ──┐
   └── Live ServiceNow API sync       ──┤
                                          ▼
                          Normalization layer
                 (column mapping, priority/status
                  synonyms, source_entity tagging)
                                          │
                                          ▼
                          Single SQLite database
                                          │
                                          ▼
                    Streamlit app (runs locally, opens in browser)
                       ├── Dashboard tab → charts filtered by entity/team
                       └── Ask a Question tab → Claude generates SQL →
                           safety check → execute → Claude interprets results
```

The normalization layer is the actual hard problem in any consolidation
effort. Two systems might call the same priority level "P2," "High," or
"2" — this pipeline maps all of them to one canonical value before the
data ever reaches the dashboard, so by the time anyone is looking at a
chart or asking a question, the data is trustworthy.

---

## Built With

- Python 3.11+
- [Streamlit](https://streamlit.io/) for the web UI
- [Plotly](https://plotly.com/python/) for interactive charts
- [Anthropic Claude API](https://www.anthropic.com) (claude-haiku) for natural language to SQL
- pandas + SQLite for data handling
- [requests](https://requests.readthedocs.io/) for the ServiceNow API sync

---

## Project Structure

```
it-ticket-dashboard/
├── dashboard.py              # Main Streamlit app
├── setup_sample_data.py      # Generates demo data (3 simulated entities)
├── import_tickets.py         # CSV/Excel import with --source tagging
├── text_to_sql.py            # CLI version of the Q&A engine (standalone)
├── ServiceNow-Sync/
│   ├── servicenow_sync.py    # Live ServiceNow API sync
│   └── mock_servicenow.py    # Local mock API for testing without real credentials
└── README.md
```

---

## Setup & Installation

### Step 1 — Install Python 3.11+

Download from **https://www.python.org/downloads/**

> ⚠️ Check **"Add python.exe to PATH"** during installation

### Step 2 — Get an Anthropic API Key

1. Create an account at **https://console.anthropic.com**
2. Go to **API Keys** → **Create Key**
3. Copy the key (starts with `sk-ant-`)

### Step 3 — Clone the Repository

```
git clone https://github.com/ImNorcal247/it-ticket-dashboard.git
cd it-ticket-dashboard
```

### Step 4 — Install Dependencies

```
pip install streamlit plotly pandas anthropic requests
```

### Step 5 — Set Your API Key

**Windows (PowerShell) — permanent:**
```
[System.Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY","your-key-here","User")
```
Close and reopen PowerShell after running this.

**Mac/Linux:**
```
export ANTHROPIC_API_KEY="your-key-here"
```
Add to `~/.bashrc` or `~/.zshrc` to make permanent.

### Step 6 — Generate Sample Data

```
python setup_sample_data.py
```

This creates 120 sample tickets simulating a real consolidation
scenario — a parent company plus two acquired/franchise entities, each
with different team names, so you can see the filtering and breakdown
chart working immediately.

### Step 7 — Run the App

```
streamlit run dashboard.py
```

The app opens automatically in your browser at `http://localhost:8501`.

---

## Connecting Real Data

### From a CSV or Excel export

Use [`import_tickets.py`](./import_tickets.py) in this repo. Every
import requires a `--source` flag identifying which entity the data
belongs to:

```
python import_tickets.py acme_export.csv --source "Acme Corp HQ"
python import_tickets.py franchise_export.xlsx --source "West Region Franchise"
```

The script auto-detects common column names across ticketing systems
(ServiceNow, Jira, Zendesk) and normalizes priority/status values to a
consistent schema. Use `--preview` to see what would be imported
without writing to the database, and `--map field="ColumnName"` to
manually map any column that isn't auto-detected.

### From a live ServiceNow instance

Use [`ServiceNow-Sync/servicenow_sync.py`](./ServiceNow-Sync/servicenow_sync.py)
in this repo. Set the `SOURCE_ENTITY`, `BASE_URL`, and credentials at
the top of the file, then run:

```
python servicenow_sync.py              # incremental sync
python servicenow_sync.py --full        # full resync
```

If consolidating from multiple live ServiceNow instances (e.g. an
acquired company still on its own instance), run a separate copy of
this script per instance, each with its own `SOURCE_ENTITY` and
connection settings, all writing into the same shared database.

A [`mock_servicenow.py`](./ServiceNow-Sync/mock_servicenow.py) is
included for testing the sync logic locally without needing real
ServiceNow credentials — it simulates the same API shape, auth
pattern, and incremental sync behavior as a real instance.

---

## Customization

### Changing the Model

In `dashboard.py`, both Claude calls use:
```python
model="claude-haiku-4-5-20251001",   # fast, cheap, good for most use cases
```
Swap to `claude-sonnet-4-6` for more nuanced interpretation of complex questions.

### Adding More Filters

The sidebar filter pattern (`selected_entity`, `selected_team` in
`dashboard.py`) can be extended with additional `st.selectbox` or
`st.multiselect` widgets for category, priority, or date range filtering.

---

## About

Built as part of a structured 30-day AI Engineering learning plan,
applying enterprise IT operations experience to a real consolidation
problem — unifying fragmented ticketing data across multiple systems,
companies, or franchises into one trustworthy view. Demonstrates data
normalization design, Streamlit application development, REST API
integration with incremental sync, and dynamic schema-aware text-to-SQL.

**Author:** Nick Waller — [LinkedIn](https://linkedin.com/in/nickpwaller)
