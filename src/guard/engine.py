"""Guard engine — loads .aspec contracts and evaluates them against runtime context.

This is the core of AikaaraGuard. It uses the SAME parser and evaluator
as the verification system. One language, one engine, two modes:
  - verify: check code against contracts (property-based testing)
  - guard: check commands against contracts (runtime enforcement)
"""
import os
from pathlib import Path
from dataclasses import dataclass, field

from ..parser import parse
from ..parser.ast_nodes import Contract, Expr
from ..evaluator import evaluate


GUARD_CONTRACTS_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "contracts", "guard"
)


@dataclass
class RuleResult:
    name: str
    passed: bool
    message: str
    source: str = ""  # which .aspec file


@dataclass 
class GuardResult:
    contract_name: str
    source_file: str
    results: list[RuleResult] = field(default_factory=list)
    
    @property
    def passed(self) -> list[RuleResult]:
        return [r for r in self.results if r.passed]
    
    @property
    def failed(self) -> list[RuleResult]:
        return [r for r in self.results if not r.passed]


def load_guard_contracts(contracts_dir: str = None) -> list[tuple[str, Contract]]:
    """Load all .aspec files from the guard contracts directory.
    
    Returns list of (filename, Contract) tuples.
    """
    contracts_dir = contracts_dir or GUARD_CONTRACTS_DIR
    contracts = []
    
    if not os.path.isdir(contracts_dir):
        return contracts
    
    for filepath in sorted(Path(contracts_dir).glob("*.aspec")):
        source = filepath.read_text()
        try:
            program = parse(source)
            for contract in program.contracts:
                contracts.append((filepath.name, contract))
        except Exception as e:
            # Log but don't crash — one bad contract shouldn't break all guards
            print(f"⚠️ Failed to parse {filepath.name}: {e}")
    
    return contracts


def evaluate_contract(contract: Contract, context: dict) -> GuardResult:
    """Evaluate a single guard contract against a runtime context.
    
    Checks requires, invariants, and edge_cases sections.
    The context dict maps contract input names to runtime values.
    """
    result = GuardResult(contract_name=contract.name, source_file="")
    
    # Evaluate requires (preconditions — must all be true)
    for i, req_expr in enumerate(contract.requires):
        rule_result = _eval_rule(f"requires[{i}]", req_expr, context)
        result.results.append(rule_result)
    
    # Evaluate invariants (must always hold)
    for i, inv_expr in enumerate(contract.invariants):
        rule_result = _eval_rule(f"invariant[{i}]", inv_expr, context)
        result.results.append(rule_result)
    
    # Evaluate edge cases
    for ec in contract.edge_cases:
        rule_result = _eval_rule(f"edge_case[{ec.name}]", ec.expr, context)
        result.results.append(rule_result)
    
    return result


def _eval_rule(name: str, expr: Expr, context: dict) -> RuleResult:
    """Evaluate a single rule expression against context."""
    try:
        val = evaluate(expr, context)
        if val is True:
            return RuleResult(name=name, passed=True, message="OK")
        elif val is False:
            return RuleResult(name=name, passed=False, message=f"Contract violation: {name}")
        else:
            # Non-boolean result — treat as pass (expression may not apply)
            return RuleResult(name=name, passed=True, message=f"Non-boolean result: {val}")
    except NameError as e:
        # Variable not in context — rule doesn't apply to this command
        return RuleResult(name=name, passed=True, message=f"Skipped: {e}")
    except Exception as e:
        return RuleResult(name=name, passed=False, message=f"Evaluation error: {e}")
