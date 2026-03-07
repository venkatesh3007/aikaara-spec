"""AikaaraSpec CLI — verify AI-generated code against specification contracts."""
import sys
import json
import click
from pathlib import Path

from .parser import parse
from .parser.parser import ParseError
from .parser.lexer import LexerError


@click.group()
@click.version_option(version="0.1.0")
def main():
    """AikaaraSpec — Contract specification language for verifying AI-generated code."""
    pass


@main.command()
@click.argument("specfile", type=click.Path(exists=True))
def parse_cmd(specfile):
    """Parse a .aspec file and display the AST."""
    source = Path(specfile).read_text()
    try:
        program = parse(source)
        for contract in program.contracts:
            click.echo(f"📋 Contract: {contract.name}")
            click.echo(f"   Inputs:     {len(contract.inputs)}")
            click.echo(f"   Outputs:    {len(contract.outputs)}")
            click.echo(f"   Requires:   {len(contract.requires)}")
            click.echo(f"   Ensures:    {len(contract.ensures)}")
            click.echo(f"   Invariants: {len(contract.invariants)}")
            click.echo(f"   Edge cases: {len(contract.edge_cases)}")
            click.echo()
            for inp in contract.inputs:
                click.echo(f"   input  {inp.name}: {inp.type_info.type_name}")
            for out in contract.outputs:
                click.echo(f"   output {out.name}: {out.type_info.type_name}")
    except (ParseError, LexerError) as e:
        click.echo(f"❌ Parse error: {e}", err=True)
        sys.exit(1)

main.add_command(parse_cmd, name="parse")


@main.command()
@click.argument("specfile", type=click.Path(exists=True))
def check(specfile):
    """Validate a .aspec file for syntax errors."""
    source = Path(specfile).read_text()
    try:
        program = parse(source)
        n = len(program.contracts)
        click.echo(f"✅ Valid — {n} contract{'s' if n != 1 else ''} found")
    except (ParseError, LexerError) as e:
        click.echo(f"❌ {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("specfile", type=click.Path(exists=True))
@click.argument("pyfile", type=click.Path(exists=True))
def verify(specfile, pyfile):
    """Verify a Python implementation against a .aspec contract."""
    from .verifier import verify_contract
    
    source = Path(specfile).read_text()
    try:
        program = parse(source)
    except (ParseError, LexerError) as e:
        click.echo(f"❌ Parse error: {e}", err=True)
        sys.exit(1)
    
    exit_code = 0
    for contract in program.contracts:
        result = verify_contract(contract, pyfile)
        click.echo(result.summary())
        click.echo()
        if not result.ok:
            exit_code = 1
    
    sys.exit(exit_code)


@main.command()
def examples():
    """Show example AikaaraSpec contracts."""
    example = '''// Payment processing contract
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
        total == amount
        net > 0
        fee >= 0
    }

    edge_cases {
        "zero fee": fee_rate == 0 implies fee == 0
        "tiny amount": amount == 0.01 implies net > 0
    }
}'''
    click.echo(example)


# --- Guard commands ---

@main.command()
@click.argument("command_str")
@click.option("--env", default="auto", help="Environment: production, staging, dev, auto")
@click.option("--dry-run", is_flag=True, help="Show what would happen without logging")
def guard(command_str, env, dry_run):
    """Check a command against guard contracts before execution.
    
    Examples:
    
        aspec guard "terraform apply"
        
        aspec guard "DROP TABLE users" --env production
        
        aspec guard "rm -rf /tmp/cache" --dry-run
    """
    from .guard import guard as run_guard
    from .guard.audit import clear_audit as _clear
    
    if dry_run:
        # Temporarily prevent audit logging
        import os
        os.environ["AIKAARA_AUDIT_DIR"] = "/dev/null"
    
    result = run_guard(command_str, environment=env)
    click.echo(result.summary())
    
    if not result.allowed:
        sys.exit(1)


@main.command()
@click.option("--tail", default=20, help="Number of recent entries to show")
@click.option("--json-output", "json_out", is_flag=True, help="Output as JSON")
def audit(tail, json_out):
    """Show recent guard audit log entries."""
    from .guard.audit import read_audit
    
    entries = read_audit(limit=tail)
    if not entries:
        click.echo("No audit entries found.")
        return
    
    if json_out:
        for entry in entries:
            click.echo(json.dumps(entry))
        return
    
    for entry in entries:
        decision = "✅ ALLOWED" if entry["decision"] == "ALLOWED" else "🛑 BLOCKED"
        ts = entry.get("timestamp", "")[:19]
        click.echo(f"  {ts}  {decision}  [{entry.get('risk_level', '?')}]  {entry.get('command', '?')}")
        if entry.get("failed_details"):
            for f in entry["failed_details"]:
                click.echo(f"    ❌ {f['rule']}: {f['message']}")


if __name__ == "__main__":
    main()
