"""AikaaraGuard — Runtime enforcement layer powered by AikaaraSpec contracts."""
from .preflight import preflight_check, PreflightResult

def guard(command: str, environment: str = "auto") -> "PreflightResult":
    """Check a command against all matching .aspec guard contracts before execution.
    
    Usage:
        from src.guard import guard
        result = guard("terraform apply")
        if not result.allowed:
            print(f"BLOCKED: {result.summary()}")
    """
    return preflight_check(command, environment)
