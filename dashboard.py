"""
dashboard.py
A browser-based dashboard for the IT ticket database - combines visual
analytics with natural language Q&A powered by Claude.

Usage:
    streamlit run dashboard.py
"""

import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import anthropic
import os

DB_FILE = "it_tickets.db"

st.set_page_config(page_title="IT Ticket Dashboard", page_icon="🎫", layout="wide")


# ── Data loading ────────────────────────────────────────────────
@st.cache_data(ttl=30)
def load_tickets():
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query("SELECT * FROM tickets", conn)
    conn.close()
    return df


def get_schema_summary(df):
    return f"""
Table: tickets
Columns:
- id (INTEGER): unique ticket ID
- source_entity (TEXT): which company/franchise/system this ticket came from. Actual values: {sorted(df['source_entity'].dropna().unique().tolist())}
- description (TEXT): brief description of the issue
- category (TEXT): actual values: {sorted(df['category'].dropna().unique().tolist())}
- priority (TEXT): actual values: {sorted(df['priority'].dropna().unique().tolist())}
- assigned_team (TEXT): actual values: {sorted(df['assigned_team'].dropna().unique().tolist())}
- status (TEXT): actual values: {sorted(df['status'].dropna().unique().tolist())}
- created_date (TEXT): format YYYY-MM-DD
- resolved_date (TEXT): format YYYY-MM-DD, may be NULL if not yet resolved
- resolution_hours (REAL): hours taken to resolve, may be NULL if not yet resolved
"""


# ── Text-to-SQL engine (same logic as the CLI version) ───────────
def get_claude_client():
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    return anthropic.Anthropic(api_key=api_key)


def generate_sql(client, question, schema):
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        system=f"""You are a SQL expert. Convert the user's question into a single SQLite query.

DATABASE SCHEMA:
{schema}

IMPORTANT CONTEXT:
- The current year for relative date references is 2026
- Match the user's wording to the ACTUAL values listed in the schema

Rules:
- Return ONLY the SQL query, no explanation, no markdown, no backticks
- Only generate SELECT statements - never INSERT, UPDATE, DELETE, DROP, ALTER
- If the question can't be answered with this schema, return: INVALID_QUERY""",
        messages=[{"role": "user", "content": question}],
    )
    sql = message.content[0].text.strip()
    return sql.replace("```sql", "").replace("```", "").strip()


def is_safe_query(sql):
    sql_upper = sql.upper().strip()
    if not sql_upper.startswith("SELECT"):
        return False
    for keyword in ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "EXEC"]:
        if keyword in sql_upper:
            return False
    return True


def interpret_results(client, question, sql, result_df):
    results_text = result_df.head(20).to_string(index=False)
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=500,
        system="""You are a helpful IT operations analyst.
Given a question and query results, give a clear, concise, natural language answer.
Don't mention SQL or technical details. If results are empty, say so clearly.""",
        messages=[{
            "role": "user",
            "content": f"Question: {question}\nSQL used: {sql}\nResults:\n{results_text}",
        }],
    )
    return message.content[0].text


# ── Load data once ─────────────────────────────────────────────
df = load_tickets()

st.title("🎫 IT Ticket Consolidation Dashboard")
st.caption(f"{len(df)} tickets loaded from {df['source_entity'].nunique() if 'source_entity' in df.columns else 0} source entities")

# ── Team filter (sidebar) ──────────────────────────────────────
# Filters the Dashboard tab only. The Ask a Question tab always
# queries the full dataset, since a filtered-out team should still
# be answerable in a question like "which team has the most tickets".
with st.sidebar:
    st.header("Filters")

    entity_options = ["All Entities"] + sorted(df["source_entity"].dropna().unique().tolist())
    selected_entity = st.selectbox("Source Entity", entity_options)

    # Team list narrows to whichever entity is selected, since team names
    # can repeat or differ across entities
    entity_scoped_df = df if selected_entity == "All Entities" else df[df["source_entity"] == selected_entity]
    team_options = ["All Teams"] + sorted(entity_scoped_df["assigned_team"].dropna().unique().tolist())
    selected_team = st.selectbox("Assigned Team", team_options)

filtered_df = df
if selected_entity != "All Entities":
    filtered_df = filtered_df[filtered_df["source_entity"] == selected_entity]
if selected_team != "All Teams":
    filtered_df = filtered_df[filtered_df["assigned_team"] == selected_team]

tab1, tab2 = st.tabs(["📊 Dashboard", "💬 Ask a Question"])

# ── TAB 1: Dashboard ──────────────────────────────────────────
with tab1:
    filter_notes = []
    if selected_entity != "All Entities":
        filter_notes.append(f"entity **{selected_entity}**")
    if selected_team != "All Teams":
        filter_notes.append(f"team **{selected_team}**")
    if filter_notes:
        st.caption(f"Showing {len(filtered_df)} tickets for " + " and ".join(filter_notes))

    if filtered_df.empty:
        st.warning("No tickets found for this filter.")
    else:
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Total Tickets", len(filtered_df))
        col2.metric("Source Entities", filtered_df["source_entity"].nunique())
        col3.metric("Open / In Progress", len(filtered_df[filtered_df["status"].isin(["Open", "In Progress"])]))
        col4.metric("Critical Priority", len(filtered_df[filtered_df["priority"] == "Critical"]))
        avg_res = filtered_df["resolution_hours"].dropna().mean()
        col5.metric("Avg Resolution (hrs)", f"{avg_res:.1f}" if pd.notna(avg_res) else "N/A")

        st.divider()

        if selected_entity == "All Entities" and filtered_df["source_entity"].nunique() > 1:
            st.subheader("Tickets by Source Entity")
            entity_counts = filtered_df["source_entity"].value_counts()
            fig = px.bar(x=entity_counts.index, y=entity_counts.values,
                         labels={"x": "Source Entity", "y": "Ticket Count"})
            st.plotly_chart(fig, use_container_width=True)
            st.divider()

        row1_col1, row1_col2 = st.columns(2)

        with row1_col1:
            st.subheader("Tickets by Priority")
            priority_counts = filtered_df["priority"].value_counts().reindex(
                ["Critical", "High", "Medium", "Low"]
            ).dropna()
            if priority_counts.empty:
                st.caption("No data for this filter.")
            else:
                fig = px.bar(
                    x=priority_counts.index, y=priority_counts.values,
                    color=priority_counts.index,
                    color_discrete_map={"Critical": "#d62728", "High": "#ff7f0e", "Medium": "#1f77b4", "Low": "#2ca02c"},
                    labels={"x": "Priority", "y": "Ticket Count"},
                )
                fig.update_layout(showlegend=False)
                st.plotly_chart(fig, use_container_width=True)

        with row1_col2:
            st.subheader("Tickets by Category")
            category_counts = filtered_df["category"].value_counts()
            if category_counts.empty:
                st.caption("No data for this filter.")
            else:
                fig = px.pie(values=category_counts.values, names=category_counts.index, hole=0.4)
                st.plotly_chart(fig, use_container_width=True)

        row2_col1, row2_col2 = st.columns(2)

        with row2_col1:
            st.subheader("Ticket Volume Over Time")
            volume = filtered_df.groupby("created_date").size().reset_index(name="count")
            if volume.empty:
                st.caption("No data for this filter.")
            else:
                volume["created_date"] = pd.to_datetime(volume["created_date"])
                volume = volume.sort_values("created_date")
                fig = px.line(volume, x="created_date", y="count", markers=True)
                fig.update_layout(xaxis_title="Date", yaxis_title="Tickets Created")
                st.plotly_chart(fig, use_container_width=True)

        with row2_col2:
            st.subheader("Avg Resolution Time by Team" if selected_team == "All Teams" else "Resolution Time Trend")
            if selected_team == "All Teams":
                team_res = filtered_df.dropna(subset=["resolution_hours"]).groupby("assigned_team")["resolution_hours"].mean().sort_values()
                if team_res.empty:
                    st.caption("No resolved tickets yet.")
                else:
                    fig = px.bar(x=team_res.values, y=team_res.index, orientation="h",
                                 labels={"x": "Avg Hours to Resolve", "y": "Team"})
                    st.plotly_chart(fig, use_container_width=True)
            else:
                # With a single team selected, a team-comparison bar chart isn't
                # useful - show resolution time per ticket instead.
                resolved = filtered_df.dropna(subset=["resolution_hours"]).sort_values("created_date")
                if resolved.empty:
                    st.caption("No resolved tickets yet for this team.")
                else:
                    fig = px.bar(resolved, x="created_date", y="resolution_hours",
                                 labels={"created_date": "Date", "resolution_hours": "Hours to Resolve"})
                    st.plotly_chart(fig, use_container_width=True)

        st.divider()
        st.subheader("Raw Ticket Data")
        st.dataframe(filtered_df, use_container_width=True, height=300)

# ── TAB 2: Ask a Question ─────────────────────────────────────
with tab2:
    st.subheader("Ask anything about your ticket data")

    client = get_claude_client()
    if client is None:
        st.error("ANTHROPIC_API_KEY environment variable not found. Set it and restart the app.")
    else:
        example_questions = [
            "How many critical tickets are still open?",
            "What's the average resolution time for Network category tickets?",
            "Which team has the most open tickets?",
        ]
        st.caption("Examples: " + " · ".join(example_questions))

        question = st.text_input("Your question:", placeholder="e.g. How many tickets were closed last month?")

        if st.button("Ask", type="primary") and question:
            schema = get_schema_summary(df)

            with st.spinner("Thinking..."):
                sql = generate_sql(client, question, schema)

                if sql == "INVALID_QUERY":
                    st.warning("I can't answer that question with the data available.")
                elif not is_safe_query(sql):
                    st.error("That query was blocked for safety reasons.")
                else:
                    try:
                        conn = sqlite3.connect(DB_FILE)
                        result_df = pd.read_sql_query(sql, conn)
                        conn.close()

                        answer = interpret_results(client, question, sql, result_df)

                        st.success(answer)

                        with st.expander("Show generated SQL and raw results"):
                            st.code(sql, language="sql")
                            st.dataframe(result_df, use_container_width=True)

                    except Exception as e:
                        st.error(f"Error running query: {e}")