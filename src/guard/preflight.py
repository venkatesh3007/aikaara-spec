"""Preflight checker — the core guard engine, now powered by .aspec contracts."""
from dataclasses import dataclass, field

from .intent import classify, Intent, Category, RiskLevel
from .context import build_context
from .engine import load_guard_contracts, evaluate_contract, RuleResult, GuardResult
from .audit import log_check


# Map intent categories to contract names
CATEGORY_CONTRACT_MAP = {
    Category.INFRASTRUCTURE: ["terraform_safety"],
    Category.DATABASE: ["sql_safety"],
    Category.FILESYSTEM: ["filesystem_safety"],
    Category.DEPLOYMENT: ["deployment_safety"],
    Category.CODE_CHANGE: ["secrets_safety", "deployment_safety"],
    Category.READ_ONLY: [],
    Category.UNKNOWN: [],  # Check all
}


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
                lines.append(f"      • {r.name}: {r.message}")
        if self.warnings:
            lines.append(f"   ⚠️  Warnings: {len(self.warnings)}")
            for r in self.warnings:
                lines.append(f"      • {r.name}: {r.message}")
        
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
            "failed_details": [{"rule": r.name, "message": r.message} for r in self.failed_rules],
            "requires_approval": self.requires_approval,
        }


def preflight_check(command: str, environment: str = "auto", context: dict = None) -> PreflightResult:
    """Run preflight checks using .aspec guard contracts.
    
    1. Classify the command's intent
    2. Build runtime context (extract facts from the command)
    3. Load matching .aspec contracts
    4. Evaluate contract rules against the context
    5. Return allow/block decision
    """
    # Step 1: Classify intent
    intent = classify(command, environment)
    
    # Step 2: Build context from command analysis
    ctx = build_context(command, intent.environment)
    if context:
        ctx.update(context)  # Allow caller overrides
    
    # Step 3: Load .aspec guard contracts
    all_contracts = load_guard_contracts()
    
    # Step 4: Match contracts to intent
    applicable_names = CATEGORY_CONTRACT_MAP.get(intent.category, [])
    
    # If destructive, also check filesystem + secrets
    if intent.destructive:
        if "filesystem_safety" not in applicable_names:
            applicable_names.append("filesystem_safety")
        if "secrets_safety" not in applicable_names:
            applicable_names.append("secrets_safety")
    
    # Unknown category → check all
    if intent.category == Category.UNKNOWN:
        applicable_names = [name for _, c in all_contracts for name in [c.name]]
    
    matched = [(fname, c) for fname, c in all_contracts if c.name in applicable_names]
    
    # Step 5: Evaluate contracts
    passed = []
    failed = []
    
    for fname, contract in matched:
        guard_result = evaluate_contract(contract, ctx)
        guard_result.source_file = fname
        for r in guard_result.results:
            r.source = fname
            if r.passed:
                passed.append(r)
            else:
                failed.append(r)
    
    # Step 6: Decision
    allowed = len(failed) == 0
    requires_approval = intent.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH) and allowed
    
    result = PreflightResult(
        allowed=allowed,
        command=command,
        intent=intent,
        risk_level=intent.risk_level,
        matched_contracts=[c.name for _, c in matched],
        passed_rules=passed,
        failed_rules=failed,
        requires_approval=requires_approval,
    )
    
    # Step 7: Audit log
    log_check(result)
    
    return result
