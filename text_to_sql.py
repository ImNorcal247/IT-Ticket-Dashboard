import sqlite3
import anthropic
import os
import json

claude_client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

# ── Database schema description ────────────────────────────────
# This tells Claude exactly what it's working with
def get_dynamic_schema():
    conn = sqlite3.connect("it_tickets.db")
    cursor = conn.cursor()
    
    categories = [r[0] for r in cursor.execute("SELECT DISTINCT category FROM tickets").fetchall()]
    priorities = [r[0] for r in cursor.execute("SELECT DISTINCT priority FROM tickets").fetchall()]
    statuses = [r[0] for r in cursor.execute("SELECT DISTINCT status FROM tickets").fetchall()]
    teams = [r[0] for r in cursor.execute("SELECT DISTINCT assigned_team FROM tickets").fetchall()]
    
    conn.close()
    
    return f"""
Table: tickets
Columns:
- id (INTEGER): unique ticket ID
- description (TEXT): brief description of the issue
- category (TEXT): actual values in use: {categories}
- priority (TEXT): actual values in use: {priorities}
- assigned_team (TEXT): actual values in use: {teams}
- status (TEXT): actual values in use: {statuses}
- created_date (TEXT): date ticket was created, format YYYY-MM-DD
- resolved_date (TEXT): date ticket was resolved, format YYYY-MM-DD
- resolution_hours (REAL): hours taken to resolve the ticket
"""

def generate_sql(question):
    schema = get_dynamic_schema()
    
    message = claude_client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        system=f"""You are a SQL expert. Convert the user's question into a single SQLite query.

DATABASE SCHEMA:
{schema}

IMPORTANT CONTEXT:
- This database contains records from 2026
- If a question references a relative time period without a year, assume the current year is 2026
- Match the user's wording to the ACTUAL values listed above, even if their wording differs slightly (e.g. "closed" should map to "Closed" if that's the actual value present)

Rules:
- Return ONLY the SQL query, no explanation, no markdown formatting, no backticks
- Only generate SELECT statements - never INSERT, UPDATE, DELETE, or DROP
- Use proper SQLite syntax
- If the question can't be answered with this schema, return: INVALID_QUERY""",
        messages=[{"role": "user", "content": question}]
    )
    
    sql = message.content[0].text.strip()
    sql = sql.replace("```sql", "").replace("```", "").strip()
    return sql

def is_safe_query(sql):
    """Defense in depth - block anything that isn't a SELECT"""
    sql_upper = sql.upper().strip()
    
    if not sql_upper.startswith("SELECT"):
        return False
    
    dangerous_keywords = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "EXEC"]
    for keyword in dangerous_keywords:
        if keyword in sql_upper:
            return False
    
    return True

def execute_query(sql):
    conn = sqlite3.connect("it_tickets.db")
    cursor = conn.cursor()
    
    cursor.execute(sql)
    columns = [description[0] for description in cursor.description]
    rows = cursor.fetchall()
    
    conn.close()
    return columns, rows

def interpret_results(question, sql, columns, rows):
    results_text = f"Columns: {columns}\nRows: {rows[:20]}"  # cap at 20 rows for context size
    
    message = claude_client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=500,
        system="""You are a helpful IT operations analyst. 
Given a question, the SQL query used, and the query results, 
provide a clear, concise, natural language answer.
If the results are empty, say so clearly.
Don't mention SQL or technical details - just answer like a human analyst would.""",
        messages=[{
            "role": "user", 
            "content": f"Question: {question}\nSQL used: {sql}\nResults:\n{results_text}"
        }]
    )
    
    return message.content[0].text

def ask_database(question):
    print(f"\nQ: {question}")
    
    sql = generate_sql(question)
    
    if sql == "INVALID_QUERY":
        print("A: I can't answer that question with the data available.")
        return
    
    print(f"   [Generated SQL: {sql}]")
    
    if not is_safe_query(sql):
        print("A: That query was blocked for safety reasons.")
        return
    
    try:
        columns, rows = execute_query(sql)
    except Exception as e:
        print(f"A: There was an error running that query: {e}")
        return
    
    answer = interpret_results(question, sql, columns, rows)
    print(f"A: {answer}")

# ── Main ───────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print("Text-to-SQL — IT Ticket Database Analyst")
    print("=" * 60)
    
    demo_questions = [
        "How many critical priority tickets were there?",
        "What is the average resolution time for Network category tickets?",
        "Which team handled the most tickets?",
        "What was the slowest ticket to resolve?",
    ]
    
    print("\n── Demo Questions ──")
    for q in demo_questions:
        ask_database(q)
        print("-" * 60)
    
    print("\n── Ask Your Own Questions ──")
    while True:
        question = input("\nYour question (or 'quit'): ")
        if question.lower() == "quit":
            break
        ask_database(question)

if __name__ == "__main__":
    main()