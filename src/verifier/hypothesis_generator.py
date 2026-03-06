"""Generate Hypothesis strategies from AikaaraSpec type constraints."""
from decimal import Decimal
from hypothesis import strategies as st
from ..parser.ast_nodes import FieldDef, TypeConstraint, BinaryOp, Identifier, NumberLiteral


def strategy_for_field(field: FieldDef) -> st.SearchStrategy:
    """Generate a Hypothesis strategy for a field definition."""
    base = strategy_for_type(field.type_info)
    constraint = field.type_info.constraint
    if constraint:
        base = apply_constraint(base, field.name, constraint)
    return base


def strategy_for_type(tc: TypeConstraint) -> st.SearchStrategy:
    """Map an AikaaraSpec type to a Hypothesis strategy."""
    t = tc.type_name
    
    if t == "Int":
        return st.integers(min_value=-10000, max_value=10000)
    elif t == "Decimal":
        return st.decimals(min_value=Decimal("-10000"), max_value=Decimal("10000"),
                          places=2, allow_nan=False, allow_infinity=False)
    elif t == "Money":
        return st.decimals(min_value=Decimal("0"), max_value=Decimal("1000000"),
                          places=2, allow_nan=False, allow_infinity=False)
    elif t == "Percentage":
        return st.decimals(min_value=Decimal("0"), max_value=Decimal("100"),
                          places=2, allow_nan=False, allow_infinity=False)
    elif t == "String":
        return st.text(min_size=0, max_size=50)
    elif t == "Bool":
        return st.booleans()
    elif t == "Duration":
        return st.integers(min_value=0, max_value=36500)
    elif t == "Enum":
        if tc.params:
            return st.sampled_from(tc.params)
        return st.text(min_size=1, max_size=10)
    elif t == "List":
        inner = strategy_for_type(TypeConstraint(type_name=tc.params[0] if tc.params else "Int"))
        return st.lists(inner, min_size=0, max_size=20)
    else:
        # Default: treat as string
        return st.text(min_size=0, max_size=50)


def apply_constraint(strategy: st.SearchStrategy, field_name: str, constraint) -> st.SearchStrategy:
    """Apply an inline constraint to filter a strategy."""
    # Extract simple bounds from constraints like (amount > 0)
    if isinstance(constraint, BinaryOp):
        if isinstance(constraint.left, Identifier) and constraint.left.name == field_name:
            val = _extract_number(constraint.right)
            if val is not None:
                if constraint.op == ">":
                    return strategy.filter(lambda x, v=val: x > v)
                elif constraint.op == ">=":
                    return strategy.filter(lambda x, v=val: x >= v)
                elif constraint.op == "<":
                    return strategy.filter(lambda x, v=val: x < v)
                elif constraint.op == "<=":
                    return strategy.filter(lambda x, v=val: x <= v)
        # Handle compound: a > 0 and a < 100
        if constraint.op == "and":
            strategy = apply_constraint(strategy, field_name, constraint.left)
            strategy = apply_constraint(strategy, field_name, constraint.right)
            return strategy
    return strategy


def _extract_number(expr) -> float | None:
    """Extract a numeric value from an expression."""
    if isinstance(expr, NumberLiteral):
        return expr.value
    return None
