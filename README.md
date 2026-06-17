# IT Ticket Dashboard
### Browser-based analytics dashboard with natural language Q&A. Turning your questions into effective SQL queries & results. 

A Streamlit web application that turns raw IT ticket data into a visual
dashboard — charts, metrics, filters — combined with a natural language
interface that lets anyone ask questions about the data in plain English.

---

## What It Does

**📊 Dashboard Tab**
- Live metrics: total tickets, open/in-progress count, critical priority count, average resolution time
- Tickets by priority (bar chart)
- Tickets by category (donut chart)
- Ticket volume over time (line chart)
- Average resolution time by team (horizontal bar chart)
- Filterable by assigned team — narrow the entire view to a single team's data
- Raw data table for drilling into specifics

**💬 Ask a Question Tab**
- Natural language → SQL → grounded answer, powered by Claude
- Built-in safety: only SELECT queries are ever executed, validated at two layers
- Shows the generated SQL and raw results on request, for transparency

---

## Screenshots
<img width="2866" height="1475" alt="{A2EE442F-9E86-4DD5-BEC5-2020A62CCC98}" src="https://github.com/user-attachments/assets/c93141fd-402c-49ac-bc6c-1a8d8430e19e" />
<img width="2865" height="1477" alt="{5BC41DDF-B990-4532-8F94-6425191F0FB4}" src="https://github.com/user-attachments/assets/a2135ca2-fe81-4cb3-90e2-78ea95e253f3" />
<img width="2578" height="962" alt="{4F45B678-5795-4762-88E0-80B859299409}" src="https://github.com/user-attachments/assets/49f1223b-2345-4764-a9a3-1b31533eefb6" />

---

## Architecture
SQLite ticket database

│

▼

Streamlit app (runs locally, opens in browser)

├── Dashboard tab → pandas + Plotly charts, filtered by sidebar selection

└── Ask a Question tab → Claude generates SQL → safety check → execute → Claude interprets results

The Q&A engine uses a dynamic schema — it queries the database for the
actual values present (teams, categories, statuses) rather than relying
on a hardcoded list, so it stays accurate even as the underlying data
changes.

---

## Built With

- Python 3.11+
- [Streamlit](https://streamlit.io/) for the web UI
- [Plotly](https://plotly.com/python/) for interactive charts
- [Anthropic Claude API](https://www.anthropic.com) (claude-haiku) for natural language to SQL
- pandas + SQLite for data handling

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
git clone https://github.com/ImNorcal247/it-ticket-dashboard.git

cd it-ticket-dashboard

### Step 4 — Install Dependencies
pip install streamlit plotly pandas anthropic

### Step 5 — Set Your API Key

**Windows (PowerShell) — permanent:**
Close and reopen PowerShell after running this.

**Mac/Linux:**
export ANTHROPIC_API_KEY="your-key-here"
Add to `~/.bashrc` or `~/.zshrc` to make permanent.

### Step 6 — Generate Sample Data
python setup_sample_data.py

This creates 120 realistic sample tickets so the dashboard has data to
visualize immediately. Replace `it_tickets.db` with real ticket data
(see the companion [import_tickets.py](https://github.com/ImNorcal247/text-to-sql)
script) to use it with your own data.

### Step 7 — Run the App
streamlit run dashboard.py

The app opens automatically in your browser at `http://localhost:8501`.

---

## Customization

### Connecting Real Data

Replace the contents of `it_tickets.db` with real ticket data using
the same schema (`description`, `category`, `priority`, `assigned_team`,
`status`, `created_date`, `resolved_date`, `resolution_hours`). Tools
to populate this from CSV/Excel exports or a live ServiceNow sync are
available in companion repos:
- [it-incident-classifier](https://github.com/ImNorcal247/it-incident-classifier)
- [it-policy-qa-bot](https://github.com/ImNorcal247/it-policy-qa-bot)

### Changing the Model

In `dashboard.py`, both Claude calls use:
```python
model="claude-haiku-4-5-20251001",   # fast, cheap, good for most use cases
```
Swap to `claude-sonnet-4-6` for more nuanced interpretation of complex questions.

### Adding More Filters

The sidebar filter pattern (see `selected_team` in `dashboard.py`) can
be extended with additional `st.selectbox` or `st.multiselect` widgets
for category, priority, or date range filtering.

---

## About

Built as part of a structured 30-day AI Engineering learning plan,
applying enterprise IT operations experience to practical dashboard
and natural-language-interface design. Demonstrates Streamlit
application development, data visualization, dynamic schema-aware
text-to-SQL, and defense-in-depth query safety.

**Author:** Nick Waller — [LinkedIn](https://linkedin.com/in/nickpwaller)
