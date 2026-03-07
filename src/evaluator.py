"""Shared expression evaluator for AikaaraSpec.

Used by both the verifier (property-based testing) and the guard (runtime enforcement).
Evaluates AST expressions against a variable environment.
"""
import re
from decimal import Decimal
from typing import Any

from .parser.ast_nodes import (
    Expr, BinaryOp, UnaryOp, Identifier, NumberLiteral,
    StringLiteral, BoolLiteral, MoneyLiteral, PercentageLiteral,
    FunctionCall, FieldAccess, Implies, Quantifier,
)


def evaluate(expr: Expr, env: dict[str, Any]) -> Any:
    """Evaluate an AikaaraSpec expression against a variable environment."""
    if isinstance(expr, NumberLiteral):
        return Decimal(str(expr.value))
    if isinstance(expr, StringLiteral):
        return expr.value
    if isinstance(expr, BoolLiteral):
        return expr.value
    if isinstance(expr, MoneyLiteral):
        return Decimal(str(expr.amount))
    if isinstance(expr, PercentageLiteral):
        return Decimal(str(expr.value))
    if isinstance(expr, Identifier):
        if expr.name in env:
            return env[expr.name]
        raise NameError(f"Undefined variable: {expr.name}")
    if isinstance(expr, FieldAccess):
        obj = evaluate(expr.obj, env)
        if isinstance(obj, dict):
            return obj[expr.field_name]
        return getattr(obj, expr.field_name)
    if isinstance(expr, FunctionCall):
        args = [evaluate(a, env) for a in expr.args]
        # Math functions
        if expr.name == "round":
            return round(args[0], int(args[1]))
        if expr.name == "abs":
            return abs(args[0])
        if expr.name == "len":
            return len(args[0])
        if expr.name == "min":
            return min(*args)
        if expr.name == "max":
            return max(*args)
        # String functions (used by guard contracts)
        if expr.name == "contains":
            return str(args[1]) in str(args[0])
        if expr.name == "starts_with":
            return str(args[0]).startswith(str(args[1]))
        if expr.name == "ends_with":
            return str(args[0]).endswith(str(args[1]))
        if expr.name == "matches":
            return bool(re.search(str(args[1]), str(args[0]), re.IGNORECASE))
        if expr.name == "lower":
            return str(args[0]).lower()
        if expr.name == "upper":
            return str(args[0]).upper()
        raise NameError(f"Unknown function: {expr.name}")
    if isinstance(expr, UnaryOp):
        val = evaluate(expr.operand, env)
        if expr.op == "not":
            return not val
        if expr.op == "-":
            return -val
    if isinstance(expr, Implies):
        left = evaluate(expr.left, env)
        right = evaluate(expr.right, env)
        return (not left) or right
    if isinstance(expr, BinaryOp):
        left = evaluate(expr.left, env)
        right = evaluate(expr.right, env)
        # Coerce types for comparison
        if isinstance(left, (int, float)) and isinstance(right, Decimal):
            left = Decimal(str(left))
        if isinstance(right, (int, float)) and isinstance(left, Decimal):
            right = Decimal(str(right))
        ops = {
            "+": lambda a, b: a + b,
            "-": lambda a, b: a - b,
            "*": lambda a, b: a * b,
            "/": lambda a, b: a / b if b != 0 else Decimal("NaN"),
            "%": lambda a, b: a % b if b != 0 else Decimal("NaN"),
            "==": lambda a, b: _approx_eq(a, b),
            "!=": lambda a, b: not _approx_eq(a, b),
            "<": lambda a, b: a < b,
            ">": lambda a, b: a > b,
            "<=": lambda a, b: a <= b,
            ">=": lambda a, b: a >= b,
            "and": lambda a, b: a and b,
            "or": lambda a, b: a or b,
        }
        return ops[expr.op](left, right)
    if isinstance(expr, Quantifier):
        collection = evaluate(expr.collection, env)
        if expr.kind == "forall":
            return all(evaluate(expr.body, {**env, expr.var: item}) for item in collection)
        else:  # exists
            return any(evaluate(expr.body, {**env, expr.var: item}) for item in collection)

    raise TypeError(f"Cannot evaluate: {type(expr).__name__}")


def _approx_eq(a, b, tol=Decimal("0.01")) -> bool:
    """Approximate equality — numeric tolerance for numbers, exact for strings/bools."""
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    try:
        return abs(Decimal(str(a)) - Decimal(str(b))) <= tol
    except Exception:
        return a == b
