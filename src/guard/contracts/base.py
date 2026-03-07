"""Base contract and rule definitions for AikaaraGuard."""
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class RuleResult:
    passed: bool
    message: str
    rule_name: str = ""
    severity: str = "error"  # error, warning, info


@dataclass
class Rule:
    name: str
    description: str
    check: Callable  # (command: str, context: dict) -> RuleResult
    severity: str = "error"  # error = blocks, warning = allows with warning


@dataclass
class Contract:
    name: str
    description: str
    category: str  # infrastructure, database, filesystem, deployment
    rules: list[Rule] = field(default_factory=list)
    
    def evaluate(self, command: str, context: dict = None) -> list[RuleResult]:
        """Evaluate all rules against a command."""
        context = context or {}
        results = []
        for rule in self.rules:
            try:
                result = rule.check(command, context)
                result.rule_name = rule.name
                result.severity = rule.severity
                results.append(result)
            except Exception as e:
                results.append(RuleResult(
                    passed=False,
                    message=f"Rule evaluation error: {e}",
                    rule_name=rule.name,
                    severity=rule.severity,
                ))
        return results
