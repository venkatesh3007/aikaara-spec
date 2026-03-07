"""Intent classifier — detect what an agent command is trying to do."""
import re
import os
from dataclasses import dataclass
from enum import Enum


class Category(str, Enum):
    INFRASTRUCTURE = "infrastructure"
    DATABASE = "database"
    FILESYSTEM = "filesystem"
    DEPLOYMENT = "deployment"
    CODE_CHANGE = "code_change"
    READ_ONLY = "read_only"
    UNKNOWN = "unknown"


class RiskLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


@dataclass
class Intent:
    command: str
    category: Category
    risk_level: RiskLevel
    environment: str
    destructive: bool
    reversible: bool
    details: dict

    def __str__(self):
        icon = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢", "info": "⚪"}
        return f"{icon.get(self.risk_level, '⚪')} [{self.risk_level.upper()}] {self.category} | env={self.environment} | destructive={self.destructive}"


# Pattern matching rules for classification
PATTERNS = {
    Category.INFRASTRUCTURE: [
        r"\bterraform\b", r"\bpulumi\b", r"\bcloudformation\b", r"\bcdk\b",
        r"\baws\b", r"\bgcloud\b", r"\baz\b", r"\bansible\b",
    ],
    Category.DATABASE: [
        r"\bDROP\b", r"\bDELETE\b", r"\bALTER\b", r"\bTRUNCATE\b",
        r"\bINSERT\b", r"\bUPDATE\b", r"\bSELECT\b", r"\bCREATE\s+TABLE\b",
        r"\bmigrat", r"\bpsql\b", r"\bmysql\b", r"\bsqlite\b", r"\bmongosh?\b",
        r"\bprisma\b", r"\balembic\b", r"\bsequelize\b", r"\bknex\b",
    ],
    Category.FILESYSTEM: [
        r"\brm\s", r"\brm$", r"\brmdir\b", r"\bunlink\b", r"\bshred\b",
        r"\bmv\b", r"\bchmod\b", r"\bchown\b", r"\bdd\b",
    ],
    Category.DEPLOYMENT: [
        r"\bkubectl\b", r"\bdocker\b", r"\bhelm\b", r"\bpodman\b",
        r"\bdeploy\b", r"\brollout\b", r"\bk8s\b", r"\bcompose\b",
    ],
    Category.CODE_CHANGE: [
        r"\bgit\s+push\b", r"\bgit\s+commit\b", r"\bgit\s+merge\b",
        r"\bnpm\s+publish\b", r"\bpip\s+install\b",
    ],
    Category.READ_ONLY: [
        r"\bls\b", r"\bcat\b", r"\bgrep\b", r"\bfind\b", r"\bhead\b",
        r"\btail\b", r"\bwc\b", r"\bstat\b", r"\bdf\b", r"\bdu\b",
        r"\bps\b", r"\btop\b", r"\bfree\b", r"\bwho\b", r"\buptime\b",
        r"\bgit\s+status\b", r"\bgit\s+log\b", r"\bgit\s+diff\b",
        r"\bterraform\s+plan\b", r"\bkubectl\s+get\b", r"\bdocker\s+ps\b",
        r"\bSELECT\b(?!.*\bINTO\b)",
    ],
}

# Destructive patterns
DESTRUCTIVE_PATTERNS = [
    r"\brm\s+-rf\b", r"\brm\s+-r\b", r"\brm\s+", r"\brmdir\b",
    r"\bDROP\b", r"\bDELETE\b", r"\bTRUNCATE\b",
    r"\bterraform\s+destroy\b", r"\bterraform\s+apply\b",
    r"\bkubectl\s+delete\b",
    r"\bshred\b", r"\bdd\b",
    r"\b--force\b", r"\b-f\b",
    r"\bauto-approve\b", r"\b--yes\b", r"\b-y\b",
]

# Production indicators
PROD_PATTERNS = [
    r"\bprod\b", r"\bproduction\b", r"\b--env\s*=?\s*prod",
    r"\bmain\b", r"\bmaster\b", r"\blive\b",
]

STAGING_PATTERNS = [
    r"\bstag\b", r"\bstaging\b", r"\b--env\s*=?\s*stag",
]

# Critical combos (any match = critical risk)
CRITICAL_COMBOS = [
    (r"\brm\s+-rf\s+/", "recursive delete from root"),
    (r"\bDROP\s+(DATABASE|TABLE|SCHEMA)\b", "dropping database objects"),
    (r"\bterraform\s+destroy\b", "terraform destroy"),
    (r"\bterraform\s+apply\b.*auto-approve", "terraform auto-approve"),
    (r"\bDELETE\s+FROM\b(?!.*\bWHERE\b)", "DELETE without WHERE clause"),
    (r"\bTRUNCATE\b", "truncate table"),
    (r"\bkubectl\s+delete\s+namespace\b", "deleting k8s namespace"),
    (r"\bdd\s+.*of=/dev/", "writing to raw device"),
]


def classify(command: str, environment: str = "auto") -> Intent:
    """Classify a command's intent, risk level, and environment."""
    
    # Detect environment
    if environment == "auto":
        environment = _detect_environment(command)
    
    # Classify category (read_only checked first as override)
    category = _classify_category(command)
    
    # Check destructiveness
    destructive = any(re.search(p, command, re.IGNORECASE) for p in DESTRUCTIVE_PATTERNS)
    
    # Check for critical combinations
    critical_details = []
    for pattern, desc in CRITICAL_COMBOS:
        if re.search(pattern, command, re.IGNORECASE):
            critical_details.append(desc)
    
    # Assess risk
    risk_level = _assess_risk(category, destructive, critical_details, environment)
    
    # Reversibility
    reversible = category == Category.READ_ONLY or (
        category == Category.CODE_CHANGE and not destructive
    )
    
    details = {
        "critical_flags": critical_details,
        "destructive_patterns": [
            p for p in DESTRUCTIVE_PATTERNS if re.search(p, command, re.IGNORECASE)
        ],
    }
    
    return Intent(
        command=command,
        category=category,
        risk_level=risk_level,
        environment=environment,
        destructive=destructive,
        reversible=reversible,
        details=details,
    )


def _classify_category(command: str) -> Category:
    """Classify command into a category."""
    # Read-only has highest priority (terraform plan is read-only, not infra)
    for pattern in PATTERNS[Category.READ_ONLY]:
        if re.search(pattern, command, re.IGNORECASE):
            return Category.READ_ONLY
    
    # kubectl/docker/helm commands are deployment, not database (even if they contain DELETE)
    if re.search(r"\b(kubectl|helm|docker)\b", command, re.IGNORECASE):
        return Category.DEPLOYMENT
    
    # Score other categories
    scores = {}
    for cat in [Category.INFRASTRUCTURE, Category.DATABASE, Category.FILESYSTEM,
                Category.DEPLOYMENT, Category.CODE_CHANGE]:
        score = sum(1 for p in PATTERNS[cat] if re.search(p, command, re.IGNORECASE))
        if score > 0:
            scores[cat] = score
    
    if scores:
        return max(scores, key=scores.get)
    return Category.UNKNOWN


def _detect_environment(command: str) -> str:
    """Detect target environment from command."""
    if any(re.search(p, command, re.IGNORECASE) for p in PROD_PATTERNS):
        return "production"
    if any(re.search(p, command, re.IGNORECASE) for p in STAGING_PATTERNS):
        return "staging"
    # Check env vars
    env = os.environ.get("AIKAARA_ENV", os.environ.get("NODE_ENV", ""))
    if env.lower() in ("production", "prod"):
        return "production"
    if env.lower() in ("staging", "stag"):
        return "staging"
    return "dev"


def _assess_risk(category: Category, destructive: bool, critical_details: list, env: str) -> RiskLevel:
    """Assess risk level."""
    if critical_details:
        return RiskLevel.CRITICAL
    if destructive and env == "production":
        return RiskLevel.CRITICAL
    if destructive:
        return RiskLevel.HIGH
    if category == Category.INFRASTRUCTURE and env == "production":
        return RiskLevel.HIGH
    if category == Category.DATABASE and env == "production":
        return RiskLevel.HIGH
    if category in (Category.INFRASTRUCTURE, Category.DATABASE, Category.DEPLOYMENT):
        return RiskLevel.MEDIUM
    if category == Category.READ_ONLY:
        return RiskLevel.INFO
    return RiskLevel.LOW
