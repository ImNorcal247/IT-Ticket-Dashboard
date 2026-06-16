"""
mock_servicenow.py
A tiny local server that mimics ServiceNow's Table API closely enough
to test sync logic against - same auth pattern, same response shape,
same incremental-sync field (sys_updated_on).

This is for LEARNING ONLY. When you have a real ServiceNow developer
instance, you swap the base_url and auth in servicenow_sync.py and the
rest of the sync logic works unchanged.

Run with: python mock_servicenow.py
Leave it running in its own terminal while you test servicenow_sync.py
"""

from flask import Flask, request, jsonify
from datetime import datetime, timedelta
import base64

app = Flask(__name__)

# Fake basic auth credentials - mimics a real ServiceNow dev instance
VALID_USERNAME = "admin"
VALID_PASSWORD = "mockpass123"

# Simulated incident table - mirrors ServiceNow's real field names
# so the sync code you write here transfers directly to a real instance
INCIDENTS = [
    {
        "sys_id": "a001", "number": "INC0010001",
        "short_description": "VPN not connecting for remote users",
        "category": "network", "priority": "2", "state": "6",
        "assignment_group": "Network Operations",
        "sys_created_on": "2026-06-01 09:00:00",
        "sys_updated_on": "2026-06-01 11:30:00",
        "resolved_at": "2026-06-01 11:30:00",
    },
    {
        "sys_id": "a002", "number": "INC0010002",
        "short_description": "Email server unresponsive",
        "category": "software", "priority": "1", "state": "6",
        "assignment_group": "Email Admin",
        "sys_created_on": "2026-06-02 14:00:00",
        "sys_updated_on": "2026-06-02 15:15:00",
        "resolved_at": "2026-06-02 15:15:00",
    },
    {
        "sys_id": "a003", "number": "INC0010003",
        "short_description": "Password reset request",
        "category": "inquiry", "priority": "4", "state": "2",
        "assignment_group": "Desktop Support",
        "sys_created_on": "2026-06-03 08:00:00",
        "sys_updated_on": "2026-06-03 08:00:00",
        "resolved_at": None,
    },
    {
        "sys_id": "a004", "number": "INC0010004",
        "short_description": "Database replication lag on reporting server",
        "category": "database", "priority": "2", "state": "2",
        "assignment_group": "DBA Team",
        "sys_created_on": "2026-06-04 22:10:00",
        "sys_updated_on": "2026-06-05 02:00:00",
        "resolved_at": None,
    },
]


def check_auth():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
        username, password = decoded.split(":", 1)
        return username == VALID_USERNAME and password == VALID_PASSWORD
    except Exception:
        return False


@app.route("/api/now/table/incident", methods=["GET"])
def get_incidents():
    if not check_auth():
        return jsonify({"error": {"message": "User Not Authenticated"}}), 401

    # ServiceNow uses sysparm_query for filtering, e.g.:
    # sysparm_query=sys_updated_on>2026-06-01 00:00:00
    sysparm_query = request.args.get("sysparm_query", "")
    limit = int(request.args.get("sysparm_limit", 100))
    offset = int(request.args.get("sysparm_offset", 0))

    results = INCIDENTS

    # Support the one filter pattern we actually need: incremental sync
    if "sys_updated_on>" in sysparm_query:
        cutoff_str = sysparm_query.split("sys_updated_on>")[1].split("^")[0]
        cutoff = datetime.strptime(cutoff_str, "%Y-%m-%d %H:%M:%S")
        results = [
            r for r in results
            if datetime.strptime(r["sys_updated_on"], "%Y-%m-%d %H:%M:%S") > cutoff
        ]

    paginated = results[offset: offset + limit]
    return jsonify({"result": paginated})


@app.route("/api/now/table/incident/<sys_id>", methods=["GET"])
def get_single_incident(sys_id):
    if not check_auth():
        return jsonify({"error": {"message": "User Not Authenticated"}}), 401

    match = next((r for r in INCIDENTS if r["sys_id"] == sys_id), None)
    if not match:
        return jsonify({"error": {"message": "Record not found"}}), 404
    return jsonify({"result": match})


@app.route("/simulate-new-ticket", methods=["POST"])
def simulate_new_ticket():
    """Helper endpoint just for this demo - lets us simulate a new
    ticket arriving so you can see incremental sync pick it up."""
    new_id = f"a{len(INCIDENTS) + 1:03d}"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_ticket = {
        "sys_id": new_id, "number": f"INC00100{len(INCIDENTS) + 1:02d}",
        "short_description": "Newly simulated ticket for sync demo",
        "category": "network", "priority": "3", "state": "2",
        "assignment_group": "Network Operations",
        "sys_created_on": now, "sys_updated_on": now, "resolved_at": None,
    }
    INCIDENTS.append(new_ticket)
    return jsonify({"result": new_ticket})


if __name__ == "__main__":
    print("Mock ServiceNow API running at http://127.0.0.1:5000")
    print(f"Auth: username='{VALID_USERNAME}' password='{VALID_PASSWORD}'")
    print("Endpoints:")
    print("  GET  /api/now/table/incident")
    print("  GET  /api/now/table/incident/<sys_id>")
    print("  POST /simulate-new-ticket  (test helper - adds a fresh ticket)")
    app.run(port=5000, debug=False)