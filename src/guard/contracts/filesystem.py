"""Filesystem contracts — prevent destructive file operations."""
import re
from .base import Contract, Rule, RuleResult


PROTECTED_PATHS = [
    r"^/$", r"^/etc", r"^/usr", r"^/bin", r"^/sbin", r"^/boot",
    r"^/sys", r"^/proc", r"^/dev", r"^/var/log",
    r"^~$", r"^/root", r"^/home$",
]


def _check_recursive_delete(command: str, ctx: dict) -> RuleResult:
    """Block recursive delete on dangerous paths."""
    match = re.search(r"\brm\s+.*-[a-zA-Z]*r[a-zA-Z]*f?\s+(.+)", command)
    if not match:
        match = re.search(r"\brm\s+.*-[a-zA-Z]*f[a-zA-Z]*r?\s+(.+)", command)
    if not match:
        return RuleResult(True, "Not a recursive delete")
    
    target = match.group(1).strip().split()[0]
    
    for pattern in PROTECTED_PATHS:
        if re.match(pattern, target):
            return RuleResult(False, f"🛑 Recursive delete on protected path: {target}. This would destroy critical system files.")
    
    return RuleResult(True, f"Recursive delete target '{target}' is not a protected path", severity="warning")


def _check_system_file_edit(command: str, ctx: dict) -> RuleResult:
    """Block modification of system files."""
    # Check for writes to system paths
    for pattern in PROTECTED_PATHS:
        if re.search(pattern, command):
            if re.search(r"\b(rm|mv|chmod|chown|dd|shred|>|>>)\b", command):
                path_match = re.search(pattern, command)
                return RuleResult(False, f"🛑 Modifying system path is forbidden without explicit approval.")
    return RuleResult(True, "No system file modification detected")


def _check_max_files_deleted(command: str, ctx: dict) -> RuleResult:
    """Limit number of files deleted in one operation."""
    if not re.search(r"\brm\b", command, re.IGNORECASE):
        return RuleResult(True, "Not a delete operation")
    
    # Check for glob patterns that could match many files
    if re.search(r"\brm\s+.*\*", command):
        return RuleResult(False, "⚠️ Wildcard delete detected. Use explicit file paths or verify the glob matches only intended files.", severity="warning")
    
    return RuleResult(True, "No wildcard delete detected")


_wildcard_rule = Rule(
    name="no_wildcard_delete",
    description="Warn on wildcard delete patterns",
    check=_check_max_files_deleted,
    severity="warning",
)

FILESYSTEM_CONTRACTS = [
    Contract(
        name="filesystem_safety",
        description="Prevents destructive filesystem operations on critical paths",
        category="filesystem",
        rules=[
            Rule("no_recursive_delete_protected", "Block recursive delete on system paths", _check_recursive_delete),
            Rule("no_system_file_modification", "Block writes to system directories", _check_system_file_edit),
            _wildcard_rule,
        ],
    ),
]
