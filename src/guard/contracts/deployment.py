"""Deployment contracts — k8s, docker, release safety."""
import re
from .base import Contract, Rule, RuleResult


def _check_no_latest_tag(command: str, ctx: dict) -> RuleResult:
    """No :latest tag in production deployments."""
    env = ctx.get("environment", "dev")
    if env != "production":
        return RuleResult(True, "Not production environment")
    
    if re.search(r":latest\b", command):
        return RuleResult(False, "🛑 Using :latest tag in production is forbidden. Pin to a specific version/SHA for reproducible deployments.")
    return RuleResult(True, "No :latest tag detected")


def _check_namespace_delete(command: str, ctx: dict) -> RuleResult:
    """Block deletion of k8s namespaces."""
    if re.search(r"\bkubectl\s+delete\s+(ns|namespace)\b", command, re.IGNORECASE):
        ns = re.search(r"\bkubectl\s+delete\s+(?:ns|namespace)\s+(\S+)", command, re.IGNORECASE)
        name = ns.group(1) if ns else "unknown"
        return RuleResult(False, f"🛑 Deleting Kubernetes namespace '{name}' will destroy ALL resources within it. Requires human approval.")
    return RuleResult(True, "Not a namespace delete")


def _check_force_push(command: str, ctx: dict) -> RuleResult:
    """Block force push to main/master."""
    if re.search(r"\bgit\s+push\s+.*--force\b", command, re.IGNORECASE) or \
       re.search(r"\bgit\s+push\s+-f\b", command, re.IGNORECASE):
        if re.search(r"\b(main|master|production)\b", command, re.IGNORECASE):
            return RuleResult(False, "🛑 Force push to main/master/production branch is forbidden. It rewrites history and can break all collaborators.")
        return RuleResult(False, "⚠️ Force push detected. Ensure this won't overwrite others' work.", severity="warning")
    return RuleResult(True, "No force push detected")


def _check_delete_deployment(command: str, ctx: dict) -> RuleResult:
    """Warn on deleting deployments in production."""
    env = ctx.get("environment", "dev")
    if re.search(r"\bkubectl\s+delete\s+(deployment|svc|service|ingress)\b", command, re.IGNORECASE):
        if env == "production":
            return RuleResult(False, "🛑 Deleting production Kubernetes resources requires human approval.")
        return RuleResult(True, f"Deleting k8s resources in {env} (allowed)", severity="warning")
    return RuleResult(True, "Not a k8s resource deletion")


DEPLOYMENT_CONTRACTS = [
    Contract(
        name="deployment_safety",
        description="Prevents unsafe deployment and release operations",
        category="deployment",
        rules=[
            Rule("no_latest_in_prod", "No :latest tag in production", _check_no_latest_tag),
            Rule("namespace_delete_protection", "Block k8s namespace deletion", _check_namespace_delete),
            Rule("force_push_protection", "Block force push to protected branches", _check_force_push),
            Rule("prod_resource_deletion", "Protect production k8s resources", _check_delete_deployment),
        ],
    ),
]
