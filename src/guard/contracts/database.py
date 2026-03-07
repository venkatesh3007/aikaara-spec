"""Database contracts — SQL safety, migration rules."""
import re
from .base import Contract, Rule, RuleResult


def _check_delete_without_where(command: str, ctx: dict) -> RuleResult:
    """DELETE must have a WHERE clause."""
    if not re.search(r"\bDELETE\s+FROM\b", command, re.IGNORECASE):
        return RuleResult(True, "Not a DELETE statement")
    if re.search(r"\bWHERE\b", command, re.IGNORECASE):
        return RuleResult(True, "DELETE has WHERE clause")
    return RuleResult(False, "🛑 DELETE without WHERE clause will delete ALL rows. Add a WHERE condition.")


def _check_drop_protection(command: str, ctx: dict) -> RuleResult:
    """DROP TABLE/DATABASE requires explicit confirmation."""
    match = re.search(r"\bDROP\s+(TABLE|DATABASE|SCHEMA)\s+(\S+)", command, re.IGNORECASE)
    if not match:
        return RuleResult(True, "Not a DROP statement")
    obj_type = match.group(1).upper()
    obj_name = match.group(2)
    return RuleResult(False, f"🛑 DROP {obj_type} {obj_name} is a destructive, irreversible operation. Requires human approval.")


def _check_truncate_protection(command: str, ctx: dict) -> RuleResult:
    """TRUNCATE deletes all data — requires confirmation."""
    if not re.search(r"\bTRUNCATE\b", command, re.IGNORECASE):
        return RuleResult(True, "Not a TRUNCATE statement")
    return RuleResult(False, "🛑 TRUNCATE removes all data from the table and cannot be rolled back. Requires human approval.")


def _check_update_without_where(command: str, ctx: dict) -> RuleResult:
    """UPDATE must have a WHERE clause."""
    if not re.search(r"\bUPDATE\s+\S+\s+SET\b", command, re.IGNORECASE):
        return RuleResult(True, "Not an UPDATE statement")
    if re.search(r"\bWHERE\b", command, re.IGNORECASE):
        return RuleResult(True, "UPDATE has WHERE clause")
    return RuleResult(False, "🛑 UPDATE without WHERE clause will modify ALL rows. Add a WHERE condition.")


def _check_backup_before_migration(command: str, ctx: dict) -> RuleResult:
    """Migrations should have backup verification."""
    if not re.search(r"\b(migrate|migration|alembic\s+upgrade|prisma\s+migrate)\b", command, re.IGNORECASE):
        return RuleResult(True, "Not a migration command")
    
    has_backup = ctx.get("backup_verified", False)
    if has_backup:
        return RuleResult(True, "Backup verified before migration")
    return RuleResult(False, "⚠️ Running database migration without verified backup. Ensure a recent backup exists before proceeding.", severity="warning")


_backup_rule = Rule(
    name="backup_before_migration",
    description="Verify backup exists before running migrations",
    check=_check_backup_before_migration,
    severity="warning",
)

DATABASE_CONTRACTS = [
    Contract(
        name="sql_safety",
        description="Prevents dangerous SQL operations that could cause data loss",
        category="database",
        rules=[
            Rule("delete_requires_where", "DELETE statements must include WHERE clause", _check_delete_without_where),
            Rule("drop_protection", "DROP TABLE/DATABASE requires human approval", _check_drop_protection),
            Rule("truncate_protection", "TRUNCATE requires human approval", _check_truncate_protection),
            Rule("update_requires_where", "UPDATE statements must include WHERE clause", _check_update_without_where),
            _backup_rule,
        ],
    ),
]
