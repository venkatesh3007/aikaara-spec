"""Main verification engine — checks Python code against AikaaraSpec contracts."""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from ..parser.ast_nodes import (
    Contract, Expr, BinaryOp, UnaryOp, Identifier, NumberLiteral,
    StringLiteral, BoolLiteral, MoneyLiteral, PercentageLiteral,
    FunctionCall, FieldAccess, Implies, Quantifier, EdgeCase,
)
from ..evaluator import evaluate, _approx_eq
from .python_extractor import extract_functions, ExtractedFunction
from .hypothesis_generator import strategy_for_field
from .source_scan import scan_python_source


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class VerificationResult:
    contract_name: str
    function_name: str
    checks: list[CheckResult] = field(default_factory=list)
    
    @property
    def passed(self) -> int:
        return sum(1 for c in self.checks if c.passed)
    
    @property
    def failed(self) -> int:
        return sum(1 for c in self.checks if not c.passed)
    
    @property
    def total(self) -> int:
        return len(self.checks)
    
    @property
    def ok(self) -> bool:
        return self.failed == 0
    
    def summary(self) -> str:
        icon = "✅" if self.ok else "❌"
        lines = [f"{icon} {self.contract_name} → {self.function_name}: {self.passed}/{self.total} checks passed"]
        for c in self.checks:
            mark = "  ✅" if c.passed else "  ❌"
            lines.append(f"{mark} {c.name}")
            if c.detail and not c.passed:
                lines.append(f"     {c.detail}")
        return "\n".join(lines)


def verify_contract(contract: Contract, python_file: str) -> VerificationResult:
    """Verify a Python implementation against an AikaaraSpec contract."""
    if _is_static_source_contract(contract):
        return _verify_static_source_contract(contract, python_file)

    functions = extract_functions(python_file)
    
    # Find matching function (same name as contract)
    fn_name = contract.name
    if fn_name not in functions:
        # Try snake_case variations
        for fname in functions:
            if fname.lower() == fn_name.lower().replace("-", "_"):
                fn_name = fname
                break
        else:
            return VerificationResult(
                contract_name=contract.name,
                function_name="<not found>",
                checks=[CheckResult("function_exists", False, f"No function matching '{contract.name}' found")]
            )
    
    fn_info = functions[fn_name]
    fn = getattr(fn_info.module, fn_name)
    result = VerificationResult(contract_name=contract.name, function_name=fn_name)
    
    # Build strategies for inputs
    input_strategies = {}
    for field_def in contract.inputs:
        input_strategies[field_def.name] = strategy_for_field(field_def)
    
    # Check ensures clauses
    for i, ensures_expr in enumerate(contract.ensures):
        check = _verify_property(
            f"ensures[{i}]", ensures_expr, contract, fn, fn_name, input_strategies
        )
        result.checks.append(check)
    
    # Check invariants
    for i, inv_expr in enumerate(contract.invariants):
        check = _verify_property(
            f"invariant[{i}]", inv_expr, contract, fn, fn_name, input_strategies
        )
        result.checks.append(check)
    
    # Check edge cases
    for ec in contract.edge_cases:
        check = _verify_property(
            f"edge_case[{ec.name}]", ec.expr, contract, fn, fn_name, input_strategies
        )
        result.checks.append(check)
    
    return result


def _is_static_source_contract(contract: Contract) -> bool:
    input_names = {field.name for field in contract.inputs}
    return "source_text" in input_names or "violation_count" in input_names



def _verify_static_source_contract(contract: Contract, python_file: str) -> VerificationResult:
    env = scan_python_source(python_file)
    result = VerificationResult(contract_name=contract.name, function_name="<source-scan>")

    for i, req_expr in enumerate(contract.requires):
        result.checks.append(_verify_static_expr(f"requires[{i}]", req_expr, env))
    for i, ensures_expr in enumerate(contract.ensures):
        result.checks.append(_verify_static_expr(f"ensures[{i}]", ensures_expr, env))
    for i, inv_expr in enumerate(contract.invariants):
        result.checks.append(_verify_static_expr(f"invariant[{i}]", inv_expr, env))
    for ec in contract.edge_cases:
        result.checks.append(_verify_static_expr(f"edge_case[{ec.name}]", ec.expr, env))

    return result



def _verify_static_expr(name: str, expr: Expr, env: dict) -> CheckResult:
    try:
        val = evaluate(expr, env)
        if val is True:
            return CheckResult(name, True)
        if val is False:
            details = {k: v for k, v in env.items() if k != "source_text"}
            return CheckResult(name, False, f"Property violated | context={details}")
        return CheckResult(name, True)
    except Exception as e:
        details = {k: v for k, v in env.items() if k != "source_text"}
        return CheckResult(name, False, f"Evaluation error: {e} | context={details}")



def _verify_property(
    name: str, expr: Expr, contract: Contract, fn, fn_name: str,
    input_strategies: dict
) -> CheckResult:
    """Verify a single property using Hypothesis."""
    param_names = [f.name for f in contract.inputs]
    output_names = [f.name for f in contract.outputs]
    
    # Build a composite strategy
    strat = st.fixed_dictionaries(input_strategies)
    
    error_holder = {"error": None, "counter": None}
    
    @settings(max_examples=200, suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much])
    @given(inputs=strat)
    def check(inputs):
        # Call the function
        args = [inputs[p] for p in param_names if p in inputs]
        try:
            result = fn(*args)
        except Exception as e:
            error_holder["error"] = f"Function raised {type(e).__name__}: {e}"
            error_holder["counter"] = inputs
            return  # Don't assert, let it record
        
        # Build environment
        env = dict(inputs)
        if isinstance(result, tuple) and output_names:
            for j, oname in enumerate(output_names):
                if j < len(result):
                    env[oname] = result[j]
        elif len(output_names) == 1:
            env[output_names[0]] = result
        env["_result"] = result
        
        # Evaluate the expression
        try:
            val = evaluate(expr, env)
            if val is not True and val is not False:
                return  # Non-boolean expression, skip
            if not val:
                error_holder["error"] = f"Property violated"
                error_holder["counter"] = inputs
                assert False, f"Property {name} violated with inputs {inputs}"
        except NameError:
            pass  # Variable not in scope, skip
        except Exception as e:
            error_holder["error"] = f"Evaluation error: {e}"
            error_holder["counter"] = inputs
    
    try:
        check()
        if error_holder["error"]:
            return CheckResult(name, False, f"{error_holder['error']} | inputs={error_holder['counter']}")
        return CheckResult(name, True)
    except Exception as e:
        detail = error_holder.get("error") or str(e)
        counter = error_holder.get("counter") or ""
        return CheckResult(name, False, f"{detail} | inputs={counter}")
