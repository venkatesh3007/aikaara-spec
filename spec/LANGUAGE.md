# AikaaraSpec Language Specification v0.1

## Overview

AikaaraSpec is a contract specification language for defining verifiable properties of software. Contracts describe **what** code must do — not how — and are machine-verifiable against any implementation.

## Grammar (PEG)

```peg
Program       <- Contract* EOF
Contract      <- 'contract' IDENT '{' Section* '}'
Section       <- TypeDef / Inputs / Outputs / Requires / Ensures / Invariants / EdgeCases
TypeDef       <- 'type' IDENT '{' Field* '}'
Inputs        <- 'inputs' '{' Field* '}'
Outputs       <- 'outputs' '{' Field* '}'
Requires      <- 'requires' '{' Expr* '}'
Ensures       <- 'ensures' '{' Expr* '}'
Invariants    <- 'invariants' '{' Expr* '}'
EdgeCases     <- 'edge_cases' '{' EdgeCase* '}'
EdgeCase      <- STRING ':' Expr

Field         <- IDENT ':' Type Constraint?
Type          <- 'Int' / 'Decimal' / 'String' / 'Bool' / 'Date' / 'Money'
               / 'Percentage' / 'Duration' / 'List' '<' Type '>'
               / 'Map' '<' Type ',' Type '>' / 'Optional' '<' Type '>'
               / 'Enum' '[' IDENT (',' IDENT)* ']' / IDENT
Constraint    <- '(' Expr ')'

Expr          <- Quantifier / Comparison / Arithmetic / Literal / Access / Call
Quantifier    <- ('forall' / 'exists') IDENT 'in' Expr ':' Expr
Comparison    <- Expr ('==' / '!=' / '<' / '>' / '<=' / '>=') Expr
Arithmetic    <- Expr ('+' / '-' / '*' / '/') Expr
Logical       <- Expr ('and' / 'or') Expr / 'not' Expr
Access        <- IDENT ('.' IDENT)*
Call          <- IDENT '(' (Expr (',' Expr)*)? ')'
Literal       <- NUMBER / STRING / MONEY / PERCENTAGE / DURATION / 'true' / 'false'

MONEY         <- ('₹' / '$' / '€' / '£') NUMBER
PERCENTAGE    <- NUMBER '%'
DURATION      <- NUMBER ('days' / 'hours' / 'minutes' / 'seconds')
IDENT         <- [a-zA-Z_][a-zA-Z0-9_]*
NUMBER        <- [0-9]+ ('.' [0-9]+)?
STRING        <- '"' [^"]* '"'
COMMENT       <- '//' [^\n]* / '/*' .* '*/'
```

## Built-in Types

| Type | Description | Python Mapping |
|------|-------------|----------------|
| `Int` | Integer | `int` |
| `Decimal` | Arbitrary precision decimal | `decimal.Decimal` |
| `String` | UTF-8 string | `str` |
| `Bool` | Boolean | `bool` |
| `Date` | Calendar date | `datetime.date` |
| `DateTime` | Date + time | `datetime.datetime` |
| `Duration` | Time span | `datetime.timedelta` |
| `Money` | Decimal + currency code | `(Decimal, str)` |
| `Percentage` | 0-100 decimal | `Decimal` |
| `List<T>` | Ordered collection | `list[T]` |
| `Map<K,V>` | Key-value map | `dict[K,V]` |
| `Optional<T>` | Nullable | `T | None` |
| `Enum[...]` | Enumeration | `str` literal |

## Contract Sections

### `inputs` — Function parameters with types and constraints
```
inputs {
    amount: Money (amount > $0.00)
    rate: Percentage (rate >= 0% and rate <= 100%)
}
```

### `outputs` — Return values with types
```
outputs {
    tax: Money
    effective_rate: Percentage
}
```

### `requires` — Preconditions (must be true before execution)
```
requires {
    amount > $0.00
    rate >= 0%
}
```

### `ensures` — Postconditions (must be true after execution)
```
ensures {
    tax >= $0.00
    tax <= amount
    effective_rate == tax / amount * 100%
}
```

### `invariants` — Properties that always hold
```
invariants {
    tax >= $0.00
    forall x in transactions: x.balance >= $0.00
}
```

### `edge_cases` — Named scenarios to verify
```
edge_cases {
    "zero amount": amount == $0.00 implies tax == $0.00
    "max rate": rate == 100% implies tax == amount
}
```

## Example: Payment Processing

```aspec
contract process_payment {
    inputs {
        amount: Decimal (amount > 0)
        currency: Enum[USD, EUR, INR, GBP]
        fee_rate: Decimal (fee_rate >= 0 and fee_rate < 1)
    }

    outputs {
        total: Decimal
        fee: Decimal
        net: Decimal
    }

    requires {
        amount > 0
        fee_rate >= 0 and fee_rate < 1
    }

    ensures {
        fee == round(amount * fee_rate, 2)
        net == amount - fee
        total == amount
        net > 0
        fee >= 0
        net + fee == total
    }

    invariants {
        net + fee == total
        fee >= 0
        net > 0
    }

    edge_cases {
        "zero fee": fee_rate == 0 implies fee == 0 and net == amount
        "tiny amount": amount == 0.01 implies net > 0
        "large amount": amount == 1000000 implies net + fee == total
    }
}
```

## Operators

| Category | Operators |
|----------|-----------|
| Arithmetic | `+`, `-`, `*`, `/`, `%` (modulo) |
| Comparison | `==`, `!=`, `<`, `>`, `<=`, `>=` |
| Logical | `and`, `or`, `not` |
| Implication | `implies` |
| Quantifiers | `forall x in collection: expr`, `exists x in collection: expr` |
| Access | `.` (field access) |
| Functions | `round(x, n)`, `abs(x)`, `len(x)`, `min(x, y)`, `max(x, y)` |
