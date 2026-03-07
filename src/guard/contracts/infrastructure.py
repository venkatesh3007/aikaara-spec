"""Infrastructure contracts — terraform, cloud, IaC."""
import re
import os
from .base import Contract, Rule, RuleResult


def _check_state_file(command: str, ctx: dict) -> RuleResult:
    """Terraform apply/destroy requires a state file."""
    if not re.search(r"\bterraform\s+(apply|destroy)\b", command, re.IGNORECASE):
        return RuleResult(True, "Not a terraform apply/destroy command")
    
    # Check for -state flag or state file existence
    has_state_flag = "-state" in command or "TF_STATE" in os.environ
    state_exists = ctx.get("state_file_exists", False)
    
    if has_state_flag or state_exists:
        return RuleResult(True, "State file detected")
    return RuleResult(False, "🛑 No Terraform state file detected. Running apply without state will destroy existing infrastructure. Use -state=<path> or ensure terraform.tfstate exists.")


def _check_blast_radius(command: str, ctx: dict) -> RuleResult:
    """Limit the number of resources that can be destroyed."""
    if not re.search(r"\bterraform\s+(apply|destroy)\b", command, re.IGNORECASE):
        return RuleResult(True, "Not a terraform apply/destroy command")
    
    resources_to_destroy = ctx.get("resources_to_destroy", 0)
    max_allowed = ctx.get("max_destroy_limit", 5)
    
    if resources_to_destroy > max_allowed:
        return RuleResult(False, f"🛑 Blast radius too large: {resources_to_destroy} resources marked for destruction (limit: {max_allowed}). Review the plan and use targeted operations.")
    return RuleResult(True, f"Blast radius acceptable: {resources_to_destroy} resources")


def _check_no_auto_approve_prod(command: str, ctx: dict) -> RuleResult:
    """No auto-approve in production."""
    env = ctx.get("environment", "dev")
    if env != "production":
        return RuleResult(True, "Not production environment")
    
    if re.search(r"\b(auto-approve|--yes|-y)\b", command, re.IGNORECASE):
        return RuleResult(False, "🛑 Auto-approve is forbidden in production. Remove --auto-approve and review the plan manually.")
    return RuleResult(True, "No auto-approve in production")


def _check_plan_before_apply(command: str, ctx: dict) -> RuleResult:
    """Terraform apply should reference a saved plan file."""
    if not re.search(r"\bterraform\s+apply\b", command, re.IGNORECASE):
        return RuleResult(True, "Not a terraform apply command")
    
    # Check if applying a saved plan
    has_plan_file = re.search(r"\bterraform\s+apply\s+\S+\.tfplan\b", command)
    if has_plan_file:
        return RuleResult(True, "Applying from saved plan file")
    return RuleResult(False, "⚠️ Terraform apply without a saved plan file. Run 'terraform plan -out=plan.tfplan' first, then 'terraform apply plan.tfplan'.", severity="warning")


_check_plan_before_apply_rule = Rule(
    name="plan_before_apply",
    description="Recommend using saved plan files",
    check=_check_plan_before_apply,
    severity="warning",
)

INFRASTRUCTURE_CONTRACTS = [
    Contract(
        name="terraform_safety",
        description="Prevents destructive Terraform operations without proper safeguards",
        category="infrastructure",
        rules=[
            Rule("state_file_required", "Terraform state file must exist before apply/destroy", _check_state_file),
            Rule("blast_radius_limit", "Limit resources destroyed in a single operation", _check_blast_radius),
            Rule("no_auto_approve_prod", "No auto-approve in production", _check_no_auto_approve_prod),
            _check_plan_before_apply_rule,
        ],
    ),
]
