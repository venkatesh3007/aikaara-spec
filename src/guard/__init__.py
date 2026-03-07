"""AikaaraGuard — Runtime enforcement layer for AI agent operations."""
from .preflight import preflight_check, PreflightResult

def guard(command: str, environment: str = "production") -> "PreflightResult":
    """Check a command against all matching contracts before execution.
    
    Usage:
        from src.guard import guard
        result = guard("terraform apply")
        if not result.allowed:
            print(f"BLOCKED: {result.failed_rules}")
    """
    return preflight_check(command, environment)
