from flask import Flask, request, jsonify, render_template
import threading
import subprocess
import uuid
import json

app = Flask(__name__)
pending = {}   # rid -> { command, data, event, result }


# ─── Dashboard ────────────────────────────────────────────────────────────────

@app.route("/")
def dashboard():
    return render_template("index.html")


# ─── Hook-facing endpoint (Claude Code bash hook → POST /review) ─────────────

@app.route("/review", methods=["POST"])
def review():
    """
    Called by the Claude Code bash hook.
    Payload: {"tool": "Bash", "input": {"command": "..."}}
    Blocks until the operator decides, then returns {"approved": bool, "reason": str}.
    """
    data = request.json or {}
    # Normalise: hook sends tool-call shape; agent.py sends {"command": "..."}
    command = (
        (data.get("input") or {}).get("command")
        or data.get("command")
        or json.dumps(data, indent=2)
    )

    rid = str(uuid.uuid4())
    evt = threading.Event()
    pending[rid] = {"command": command, "data": data, "event": evt, "result": None}

    approved = evt.wait(timeout=300)
    entry = pending.pop(rid, {})

    if not approved or entry.get("result") is None:
        return jsonify({"approved": False, "reason": "Timeout or no decision"})
    return jsonify(entry["result"])


# ─── Agent-facing endpoint ────────────────────────────────────────────────────

@app.route("/execute", methods=["POST"])
def execute():
    """
    Called by agent.py (and any hook). Posts {"command": "..."}
    Blocks until the operator approves or denies (or 5-min timeout).
    """
    data = request.json or {}
    command = data.get("command", "")

    rid = str(uuid.uuid4())
    evt = threading.Event()
    pending[rid] = {
        "command": command,
        "data": data,
        "event": evt,
        "result": None,
    }

    approved = evt.wait(timeout=300)
    entry = pending.pop(rid, {})

    if not approved or entry.get("result") is None:
        return jsonify({"approved": False, "message": "Timeout — no decision received"})

    result = entry["result"]
    if not result["approved"]:
        return jsonify({"approved": False, "message": result.get("reason", "Denied by operator")})

    # Run the command and return its output
    try:
        output = subprocess.check_output(
            command, shell=True, text=True, stderr=subprocess.STDOUT, timeout=30
        )
        return jsonify({"approved": True, "output": output})
    except subprocess.CalledProcessError as exc:
        return jsonify({"approved": True, "output": exc.output, "exit_code": exc.returncode})
    except subprocess.TimeoutExpired:
        return jsonify({"approved": True, "output": "", "error": "Command timed out"})


# ─── Dashboard polling endpoints ──────────────────────────────────────────────

@app.route("/queue")
def queue():
    """
    Frontend polls this every second.
    Returns the first pending item (FIFO), or has_command: false.
    """
    for rid, r in pending.items():
        display = r.get("command") or json.dumps(r["data"], indent=2)
        return jsonify({
            "has_command": True,
            "command_id": rid,
            "command": display,
        })
    return jsonify({"has_command": False})


@app.route("/approve/<rid>", methods=["POST"])
def approve(rid):
    """
    Frontend posts {"action": "approve"|"deny", "reason": "..."} here.
    """
    if rid not in pending:
        return jsonify({"error": "Request not found or already decided"}), 404

    body = request.json or {}
    action = body.get("action", "deny")
    reason = body.get("reason", "")

    pending[rid]["result"] = {
        "approved": action == "approve",
        "reason": reason or ("Approved" if action == "approve" else "Denied by operator"),
    }
    pending[rid]["event"].set()
    return jsonify({"ok": True})


# ─── Legacy form-based endpoint (kept for compatibility) ──────────────────────

@app.route("/decide/<rid>", methods=["POST"])
def decide(rid):
    if rid not in pending:
        return "Not found", 404
    decision = request.form.get("decision")
    reason   = request.form.get("reason", "")
    pending[rid]["result"] = {
        "approved": decision == "approve",
        "reason": reason or ("Approved" if decision == "approve" else "Denied by operator"),
    }
    pending[rid]["event"].set()
    return "<script>window.location='/'</script>", 200


if __name__ == "__main__":
    app.run(port=5000, debug=True, threaded=True)
