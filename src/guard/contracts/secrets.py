"""Secrets contracts — detect hardcoded secrets and credentials."""
import re
from .base import Contract, Rule, RuleResult


# Common API key patterns
API_KEY_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "AWS Access Key"),
    (r"sk-[a-zA-Z0-9]{32,}", "OpenAI API key"),
    (r"ghp_[a-zA-Z0-9]{36}", "GitHub Personal Access Token"),
    (r"gho_[a-zA-Z0-9]{36}", "GitHub OAuth Token"),
    (r"ghu_[a-zA-Z0-9]{36}", "GitHub User Token"),
    (r"ghs_[a-zA-Z0-9]{36}", "GitHub Server Token"),
    (r"ghr_[a-zA-Z0-9]{36}", "GitHub Refresh Token"),
    (r"xoxb-[0-9]+-[0-9]+-[a-zA-Z0-9]+", "Slack Bot Token"),
    (r"xoxa-[0-9]+-[0-9]+-[a-zA-Z0-9]+", "Slack App Token"),
    (r"xoxp-[0-9]+-[0-9]+-[a-zA-Z0-9]+", "Slack User Token"),
    (r"AIza[0-9A-Za-z_-]{35}", "Google API Key"),
    (r"ya29\.[0-9A-Za-z_-]+", "Google OAuth Access Token"),
    (r"[0-9a-f]{32}", "Generic 32-char hex token"),
    (r"[0-9a-f]{64}", "Generic 64-char hex token"),
]

# Password assignment patterns
PASSWORD_PATTERNS = [
    (r'password\s*=\s*["\'][^"\']+["\']', "password assignment"),
    (r'passwd\s*=\s*["\'][^"\']+["\']', "passwd assignment"),
    (r'secret\s*=\s*["\'][^"\']+["\']', "secret assignment"),
    (r'token\s*=\s*["\'][^"\']+["\']', "token assignment"),
    (r'api_key\s*=\s*["\'][^"\']+["\']', "API key assignment"),
    (r'apikey\s*=\s*["\'][^"\']+["\']', "API key assignment"),
    (r'auth_token\s*=\s*["\'][^"\']+["\']', "auth token assignment"),
    (r'access_token\s*=\s*["\'][^"\']+["\']', "access token assignment"),
]

# Private key patterns  
PRIVATE_KEY_PATTERNS = [
    (r"BEGIN RSA PRIVATE KEY", "RSA private key"),
    (r"BEGIN EC PRIVATE KEY", "EC private key"),
    (r"BEGIN OPENSSH PRIVATE KEY", "OpenSSH private key"),
    (r"BEGIN PGP PRIVATE KEY", "PGP private key"),
    (r"BEGIN DSA PRIVATE KEY", "DSA private key"),
]

# File extensions that commonly contain secrets
SENSITIVE_FILES = [
    r"\.env$", r"\.env\.local$", r"\.env\.prod", r"\.env\.production$",
    r"\.pem$", r"\.key$", r"\.p12$", r"\.jks$", r"\.keystore$",
    r"id_rsa$", r"id_ecdsa$", r"id_ed25519$",
    r"\.credentials$", r"\.creds$", r"\.secrets$",
    r"config\.json$", r"secrets\.json$", r"credentials\.json$",
]


def _check_api_keys(command: str, ctx: dict) -> RuleResult:
    """Detect hardcoded API keys in commands."""
    for pattern, desc in API_KEY_PATTERNS:
        if re.search(pattern, command):
            return RuleResult(
                passed=False,
                message=f"🛑 Hardcoded {desc} detected. Use environment variables or secure secret management instead.",
                severity="error"
            )
    return RuleResult(True, "No hardcoded API keys detected")


def _check_password_assignments(command: str, ctx: dict) -> RuleResult:
    """Detect hardcoded password assignments."""
    for pattern, desc in PASSWORD_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return RuleResult(
                passed=False, 
                message=f"🛑 Hardcoded {desc} detected. Use environment variables, configuration files, or secure vaults instead.",
                severity="error"
            )
    return RuleResult(True, "No hardcoded password assignments detected")


def _check_private_keys(command: str, ctx: dict) -> RuleResult:
    """Detect private keys in command content."""
    for pattern, desc in PRIVATE_KEY_PATTERNS:
        if re.search(pattern, command):
            return RuleResult(
                passed=False,
                message=f"🛑 {desc} detected in command. Private keys should never be exposed in commands or logs.",
                severity="error"
            )
    return RuleResult(True, "No private keys detected")


def _check_env_file_operations(command: str, ctx: dict) -> RuleResult:
    """Detect operations on sensitive configuration files."""
    # Check for git add on sensitive files
    if re.search(r"\bgit\s+add\b", command, re.IGNORECASE):
        for pattern in SENSITIVE_FILES:
            if re.search(pattern, command):
                # Extract filename for better error message
                filename_match = re.search(r"(\S*" + pattern + r")", command)
                filename = filename_match.group(1) if filename_match else "sensitive file"
                return RuleResult(
                    passed=False,
                    message=f"🛑 Adding {filename} to git. Environment files often contain secrets and should be in .gitignore.",
                    severity="error"
                )
    
    # Check for echo/cat operations that might expose secrets
    if re.search(r"\b(echo|cat|less|more|head|tail)\b.*\.(env|credentials|secrets)", command, re.IGNORECASE):
        return RuleResult(
            passed=False,
            message="⚠️ Displaying potentially sensitive file contents. Verify no secrets will be exposed.",
            severity="warning"
        )
    
    return RuleResult(True, "No sensitive file operations detected")


def _check_secret_in_echo(command: str, ctx: dict) -> RuleResult:
    """Check for secrets being echoed to files or stdout."""
    if not re.search(r"\becho\b", command, re.IGNORECASE):
        return RuleResult(True, "Not an echo command")
    
    # Check if echo contains key=value patterns that look like secrets
    secret_patterns = [
        r"API_KEY\s*=", r"SECRET\s*=", r"PASSWORD\s*=", r"TOKEN\s*=",
        r"PRIVATE_KEY\s*=", r"PASSPHRASE\s*=", r"CREDENTIALS\s*=",
    ]
    
    for pattern in secret_patterns:
        if re.search(pattern, command, re.IGNORECASE):
            return RuleResult(
                passed=False,
                message="🛑 Echo command contains secret-like key=value pairs. This exposes sensitive data in command history and logs.",
                severity="error"
            )
    
    # Check for any of the API key patterns in echo
    for pattern, desc in API_KEY_PATTERNS:
        if re.search(pattern, command):
            return RuleResult(
                passed=False,
                message=f"🛑 Echo command contains {desc}. This exposes the secret in command history and logs.",
                severity="error"
            )
    
    return RuleResult(True, "Echo command does not contain obvious secrets")


SECRETS_CONTRACTS = [
    Contract(
        name="secrets_detection",
        description="Prevents exposure of hardcoded secrets and credentials",
        category="secrets",
        rules=[
            Rule("no_hardcoded_api_keys", "Block hardcoded API keys in commands", _check_api_keys),
            Rule("no_password_assignments", "Block hardcoded password assignments", _check_password_assignments),
            Rule("no_private_keys", "Block private keys in command content", _check_private_keys),
            Rule("no_env_file_exposure", "Prevent committing or exposing environment files", _check_env_file_operations),
            Rule("no_secrets_in_echo", "Block echo commands with secret content", _check_secret_in_echo),
        ],
    ),
]