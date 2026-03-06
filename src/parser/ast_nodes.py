"""AST node definitions for AikaaraSpec."""
from dataclasses import dataclass, field
from typing import Optional


# --- Expressions ---

@dataclass
class Expr:
    """Base expression node."""
    line: int = 0

@dataclass
class NumberLiteral(Expr):
    value: float = 0.0

@dataclass
class StringLiteral(Expr):
    value: str = ""

@dataclass
class BoolLiteral(Expr):
    value: bool = False

@dataclass
class MoneyLiteral(Expr):
    amount: float = 0.0
    currency: str = "USD"

@dataclass
class PercentageLiteral(Expr):
    value: float = 0.0

@dataclass
class DurationLiteral(Expr):
    value: float = 0.0
    unit: str = "days"

@dataclass
class Identifier(Expr):
    name: str = ""

@dataclass
class FieldAccess(Expr):
    obj: Expr = field(default_factory=Expr)
    field_name: str = ""

@dataclass
class BinaryOp(Expr):
    left: Expr = field(default_factory=Expr)
    op: str = ""
    right: Expr = field(default_factory=Expr)

@dataclass
class UnaryOp(Expr):
    op: str = ""
    operand: Expr = field(default_factory=Expr)

@dataclass
class FunctionCall(Expr):
    name: str = ""
    args: list = field(default_factory=list)

@dataclass
class Quantifier(Expr):
    kind: str = "forall"  # "forall" or "exists"
    var: str = ""
    collection: Expr = field(default_factory=Expr)
    body: Expr = field(default_factory=Expr)

@dataclass
class Implies(Expr):
    left: Expr = field(default_factory=Expr)
    right: Expr = field(default_factory=Expr)


# --- Contract sections ---

@dataclass
class TypeConstraint:
    type_name: str = ""
    params: list = field(default_factory=list)  # for generics like List<Int>
    constraint: Optional[Expr] = None

@dataclass
class FieldDef:
    name: str = ""
    type_info: TypeConstraint = field(default_factory=TypeConstraint)
    line: int = 0

@dataclass
class EdgeCase:
    name: str = ""
    expr: Expr = field(default_factory=Expr)
    line: int = 0

@dataclass
class Contract:
    name: str = ""
    inputs: list[FieldDef] = field(default_factory=list)
    outputs: list[FieldDef] = field(default_factory=list)
    requires: list[Expr] = field(default_factory=list)
    ensures: list[Expr] = field(default_factory=list)
    invariants: list[Expr] = field(default_factory=list)
    edge_cases: list[EdgeCase] = field(default_factory=list)
    line: int = 0

@dataclass
class Program:
    contracts: list[Contract] = field(default_factory=list)
