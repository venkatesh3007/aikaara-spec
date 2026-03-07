"""Audit logger — immutable record of every guard decision."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

AUDIT_DIR = os.environ.get("AIKAARA_AUDIT_DIR", os.path.join(os.path.expanduser("~"), ".aikaara", "audit"))
AUDIT_FILE = os.path.join(AUDIT_DIR, "guard.jsonl")


def log_check(result) -> None:
    """Log a preflight check result to the audit file."""
    Path(AUDIT_DIR).mkdir(parents=True, exist_ok=True)
    
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "command": result.command,
        "category": result.intent.category,
        "risk_level": result.risk_level,
        "environment": result.intent.environment,
        "destructive": result.intent.destructive,
        "decision": "ALLOWED" if result.allowed else "BLOCKED",
        "contracts_checked": result.matched_contracts,
        "rules_passed": len(result.passed_rules),
        "rules_failed": len(result.failed_rules),
        "failed_details": [
            {"rule": r.rule_name, "message": r.message} for r in result.failed_rules
        ],
        "warnings": [
            {"rule": r.rule_name, "message": r.message} for r in result.warnings
        ],
    }
    
    with open(AUDIT_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")


def read_audit(limit: int = 20) -> list[dict]:
    """Read recent audit entries."""
    if not os.path.exists(AUDIT_FILE):
        return []
    
    with open(AUDIT_FILE) as f:
        lines = f.readlines()
    
    entries = []
    for line in lines[-limit:]:
        try:
            entries.append(json.loads(line.strip()))
        except json.JSONDecodeError:
            continue
    return entries


def clear_audit() -> None:
    """Clear the audit log."""
    if os.path.exists(AUDIT_FILE):
        os.remove(AUDIT_FILE)
