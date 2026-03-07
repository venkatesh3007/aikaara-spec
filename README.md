# AikaaraSpec

**A contract specification language for verifying AI-generated code.**

AikaaraSpec is the protocol layer between business intent and AI-generated implementation. Write machine-verifiable specs that define what "correct" means. The AI generates code. The verifier proves it's right.

## Quick Start

```bash
pip install hypothesis click

# Check a spec file
python -m src.cli check demo/payment.aspec

# Verify an implementation against a spec
python -m src.cli verify demo/payment.aspec demo/payment_correct.py
# ✅ process_payment → process_payment: 12/12 checks passed

python -m src.cli verify demo/payment.aspec demo/payment_buggy.py
# ❌ process_payment → process_payment: 8/12 checks passed
```

## What It Looks Like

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

    ensures {
        fee == round(amount * fee_rate, 2)
        net == amount - fee
        net + fee == total
    }

    edge_cases {
        "zero fee": fee_rate == 0 implies fee == 0 and net == amount
        "tiny amount": amount == 0.01 implies net > 0
    }
}
```

## Why Specs, Not Tests

**Tests say:** "These 50 inputs produce correct outputs."

**Specs say:** "For ALL possible inputs, these properties ALWAYS hold."

AI-generated tests are circular — the same model that misunderstands the requirement writes tests that validate the misunderstanding. Specs break the loop because the **contract comes from the human domain expert**, not the AI.

## Language Overview

| Construct | Purpose |
|-----------|---------|
| `contract` | Top-level specification unit |
| `inputs` / `outputs` | Typed parameters with constraints |
| `requires` | Preconditions |
| `ensures` | Postconditions that must hold |
| `invariants` | Properties that always hold |
| `edge_cases` | Named scenarios to verify |

**Built-in types:** Int, Decimal, String, Bool, Date, Money, Percentage, Duration, Enum, List, Map, Optional

**Domain literals:** `$50.00`, `₹1000`, `15%`, `365days`

**Quantifiers:** `forall x in items: x > 0` / `exists x in items: x.active == true`

See [spec/LANGUAGE.md](spec/LANGUAGE.md) for the full grammar.

## Example Contracts

- [Capital gains tax](contracts/finance/capital_gains_tax.aspec) — Indian LTCG/STCG rules
- [Money arithmetic](contracts/finance/money_arithmetic.aspec) — Precision invariants
- [Transaction processing](contracts/payments/transaction.aspec) — Conservation of money
- [Session auth](contracts/auth/session.aspec) — Token lifecycle
- [E-commerce pricing](contracts/ecommerce/pricing.aspec) — Discount + tax
- [Pagination](contracts/data/pagination.aspec) — Cursor correctness

## CLI

```bash
aspec check contract.aspec           # Validate syntax
aspec parse contract.aspec           # Show parsed structure
aspec verify contract.aspec impl.py  # Verify implementation
aspec examples                       # Show example contract
```

## Guard

**AikaaraGuard** is a command safety system that prevents dangerous operations before execution. It uses AI-powered contracts to analyze commands and block risky operations like infrastructure destruction, unsafe database operations, and mass deletions. Guard acts as a safety net between you and production disasters, with environment-aware rules that are stricter in production than development.

### Usage

```bash
# Check a command before running it
aspec guard "terraform apply --auto-approve" --env production

# View recent guard decisions  
aspec audit --tail 10
```

### Example Output

**Blocked (dangerous):**
```
🛑 BLOCKED — rm -rf /
   Category: Category.FILESYSTEM
   Risk: RiskLevel.CRITICAL
   Environment: production
   ❌ Failed: no_recursive_delete_protected
      • Recursive delete on protected path would destroy critical files
```

**Allowed (safe):**
```
✅ ALLOWED — terraform plan
   Category: Category.READ_ONLY  
   Risk: RiskLevel.INFO
   Environment: production
```

### Built-in Contract Coverage

- **Terraform Safety**: Prevents auto-approve in production, requires state files
- **SQL Safety**: Blocks DROP/DELETE without WHERE, mass truncations
- **Filesystem Safety**: Protects against recursive deletes on system paths
- **Deployment Safety**: Prevents force-pushes to main branches, unsafe tags

Try the interactive demo: `./demo/guard_demo.sh`

## How Verification Works

1. **Parse** the `.aspec` file into an AST
2. **Extract** function signatures from the Python file
3. **Generate** property-based tests using [Hypothesis](https://hypothesis.readthedocs.io/)
4. **Run** hundreds of randomized inputs against `ensures`, `invariants`, and `edge_cases`
5. **Report** pass/fail with counterexamples

## Philosophy

AikaaraSpec is designed to be:

- **Readable by business people** — not Coq, not TLA+. A product manager should understand a contract.
- **Executable by machines** — compiles to property-based tests and formal checks.
- **Domain-aware** — first-class money, percentages, dates, and durations.
- **Open** — MIT licensed. A protocol, not a product.

## Roadmap

- [ ] ONNX/formal verification backend
- [ ] TypeScript/Go/Rust verifiers
- [ ] GitHub Action for CI/CD
- [ ] VS Code extension
- [ ] Standard library: finance, payments, auth, compliance
- [ ] Import/compose contracts

## License

MIT — Copyright 2026 Aikaara Technologies
