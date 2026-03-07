"""Context builder — extracts runtime facts from a command string for contract evaluation.

This is the bridge between a raw command and the typed inputs that .aspec contracts expect.
Each guard contract defines inputs (has_state_file, has_where_clause, etc.) and the context
builder populates those values by analyzing the command.
"""
import re
import os


# Patterns for detecting secrets
API_KEY_PATTERNS = [
    r"AKIA[0-9A-Z]{16}",           # AWS Access Key
    r"\bsk-[a-zA-Z0-9]{20,}",      # OpenAI
    r"\bghp_[a-zA-Z0-9]{36}",      # GitHub PAT
    r"\bxoxb-[a-zA-Z0-9\-]+",      # Slack Bot
    r"\bAIza[a-zA-Z0-9_\-]{35}",   # Google API
]

PASSWORD_PATTERNS = [
    r"""(?:password|passwd|secret|token|api_key)\s*=\s*['"][^'"]+['"]""",
]

PRIVATE_KEY_PATTERNS = [
    r"BEGIN\s+(RSA|EC|OPENSSH|PGP|DSA)\s+PRIVATE\s+KEY",
]

ENV_FILE_PATTERNS = [
    r"\.env\b", r"\.env\.\w+", r"\.pem\b", r"\.key\b",
    r"credentials\.json", r"secrets\.yaml",
]

SYSTEM_PATHS = [
    r"^/$", r"^/etc", r"^/usr", r"^/bin", r"^/sbin", r"^/boot",
    r"^/sys", r"^/proc", r"^/dev", r"^/var/log", r"^/root", r"^/home$",
]

PROD_PATTERNS = [r"\bprod\b", r"\bproduction\b", r"\b--env\s*=?\s*prod"]
STAGING_PATTERNS = [r"\bstag\b", r"\bstaging\b"]


def build_context(command: str, environment: str = "auto") -> dict:
    """Analyze a command and build a context dict matching guard contract inputs."""
    
    # Detect environment
    if environment == "auto":
        environment = _detect_environment(command)
    
    # Terraform context
    has_state_file = "-state" in command or "TF_STATE" in os.environ
    has_plan_file = bool(re.search(r"\.tfplan\b", command))
    auto_approve = bool(re.search(r"\b(auto-approve|--yes|-y)\b", command, re.IGNORECASE))
    resources_to_destroy = 0  # Would come from terraform plan output in real usage
    
    # Database context
    has_where_clause = bool(re.search(r"\bWHERE\b", command, re.IGNORECASE))
    has_backup = False  # Would be verified against actual backup system
    is_migration = bool(re.search(r"\b(migrate|migration|alembic\s+upgrade|prisma\s+migrate)\b", command, re.IGNORECASE))
    
    # Filesystem context
    target_path = _extract_path(command)
    is_recursive = bool(re.search(r"\b-[a-zA-Z]*r[a-zA-Z]*f?\b|\b-[a-zA-Z]*f[a-zA-Z]*r\b", command))
    is_system_path = any(re.match(p, target_path) for p in SYSTEM_PATHS)
    has_wildcard = bool(re.search(r"\*", command))
    
    # Deployment context
    uses_latest_tag = bool(re.search(r":latest\b", command))
    is_force_push = bool(re.search(r"\bgit\s+push\s+.*--force\b|\bgit\s+push\s+-f\b", command, re.IGNORECASE))
    target_branch = _extract_branch(command)
    is_namespace_delete = bool(re.search(r"\bkubectl\s+delete\s+(ns|namespace)\b", command, re.IGNORECASE))
    is_resource_delete = bool(re.search(r"\bkubectl\s+delete\s+(deployment|svc|service|ingress)\b", command, re.IGNORECASE))
    
    # Secrets context
    has_api_key = any(re.search(p, command) for p in API_KEY_PATTERNS)
    has_password = any(re.search(p, command, re.IGNORECASE) for p in PASSWORD_PATTERNS)
    has_private_key = any(re.search(p, command) for p in PRIVATE_KEY_PATTERNS)
    has_env_file = any(re.search(p, command) for p in ENV_FILE_PATTERNS)
    
    return {
        "command": command,
        "environment": environment,
        # Terraform
        "has_state_file": has_state_file,
        "has_plan_file": has_plan_file,
        "auto_approve": auto_approve,
        "resources_to_destroy": resources_to_destroy,
        # Database
        "has_where_clause": has_where_clause,
        "has_backup": has_backup,
        "is_migration": is_migration,
        # Filesystem
        "target_path": target_path,
        "is_recursive": is_recursive,
        "is_system_path": is_system_path,
        "has_wildcard": has_wildcard,
        # Deployment
        "uses_latest_tag": uses_latest_tag,
        "is_force_push": is_force_push,
        "target_branch": target_branch,
        "is_namespace_delete": is_namespace_delete,
        "is_resource_delete": is_resource_delete,
        # Secrets
        "has_api_key": has_api_key,
        "has_password": has_password,
        "has_private_key": has_private_key,
        "has_env_file": has_env_file,
    }


def _detect_environment(command: str) -> str:
    if any(re.search(p, command, re.IGNORECASE) for p in PROD_PATTERNS):
        return "production"
    if any(re.search(p, command, re.IGNORECASE) for p in STAGING_PATTERNS):
        return "staging"
    env = os.environ.get("AIKAARA_ENV", os.environ.get("NODE_ENV", ""))
    if env.lower() in ("production", "prod"):
        return "production"
    return "dev"


def _extract_path(command: str) -> str:
    """Extract the target path from a filesystem command."""
    match = re.search(r"\brm\s+(?:-[a-zA-Z]+\s+)*(/\S+)", command)
    if match:
        return match.group(1)
    match = re.search(r"\brm\s+(?:-[a-zA-Z]+\s+)*(\S+)", command)
    if match:
        return match.group(1)
    return ""


def _extract_branch(command: str) -> str:
    """Extract target branch from a git push command."""
    match = re.search(r"\bgit\s+push\s+(?:--force\s+|--f\s+)?(?:\S+\s+)?(\S+)$", command)
    if match:
        return match.group(1)
    return ""
