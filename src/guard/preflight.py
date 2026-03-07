"""Preflight checker — the core guard engine."""
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .intent import classify, Intent, RiskLevel
from .matcher import match_contracts
from .contracts.base import RuleResult
from .audit import log_check


@dataclass
class PreflightResult:
    allowed: bool
    command: str
    intent: Intent
    risk_level: str
    matched_contracts: list[str]
    passed_rules: list[RuleResult] = field(default_factory=list)
    failed_rules: list[RuleResult] = field(default_factory=list)
    warnings: list[RuleResult] = field(default_factory=list)
    requires_approval: bool = False
    
    def summary(self) -> str:
        """Human-readable summary."""
        lines = []
        
        if self.allowed:
            lines.append(f"✅ ALLOWED — {self.command}")
        else:
            lines.append(f"🛑 BLOCKED — {self.command}")
        
        lines.append(f"   Category: {self.intent.category}")
        lines.append(f"   Risk: {self.risk_level}")
        lines.append(f"   Environment: {self.intent.environment}")
        lines.append(f"   Contracts checked: {', '.join(self.matched_contracts) or 'none'}")
        
        if self.passed_rules:
            lines.append(f"   ✅ Passed: {len(self.passed_rules)}")
        if self.failed_rules:
            lines.append(f"   ❌ Failed: {len(self.failed_rules)}")
            for r in self.failed_rules:
                lines.append(f"      • {r.rule_name}: {r.message}")
        if self.warnings:
            lines.append(f"   ⚠️  Warnings: {len(self.warnings)}")
            for r in self.warnings:
                lines.append(f"      • {r.rule_name}: {r.message}")
        
        return "\n".join(lines)
    
    def to_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "command": self.command,
            "category": self.intent.category,
            "risk_level": self.risk_level,
            "environment": self.intent.environment,
            "destructive": self.intent.destructive,
            "contracts_checked": self.matched_contracts,
            "passed": len(self.passed_rules),
            "failed": len(self.failed_rules),
            "warnings": len(self.warnings),
            "failed_details": [{"rule": r.rule_name, "message": r.message} for r in self.failed_rules],
            "requires_approval": self.requires_approval,
        }


def preflight_check(command: str, environment: str = "auto", context: dict = None) -> PreflightResult:
    """Run preflight checks on a command.
    
    Args:
        command: The command to check
        environment: Target environment (auto-detected if "auto")
        context: Additional context (state_file_exists, resources_to_destroy, etc.)
    
    Returns:
        PreflightResult with allow/block decision and details
    """
    context = context or {}
    
    # Step 1: Classify intent
    intent = classify(command, environment)
    context["environment"] = intent.environment
    
    # Step 2: Match contracts
    contracts = match_contracts(intent)
    
    # Step 3: Evaluate all rules
    passed = []
    failed = []
    warnings = []
    
    for contract in contracts:
        results = contract.evaluate(command, context)
        for r in results:
            if r.passed:
                passed.append(r)
            elif r.severity == "warning":
                warnings.append(r)
            else:
                failed.append(r)
    
    # Step 4: Decision
    allowed = len(failed) == 0
    requires_approval = intent.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH) and allowed
    
    result = PreflightResult(
        allowed=allowed,
        command=command,
        intent=intent,
        risk_level=intent.risk_level,
        matched_contracts=[c.name for c in contracts],
        passed_rules=passed,
        failed_rules=failed,
        warnings=warnings,
        requires_approval=requires_approval,
    )
    
    # Step 5: Audit log
    log_check(result)
    
    return result
