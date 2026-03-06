"""Tests for the AikaaraSpec verifier."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.parser import parse
from src.verifier import verify_contract


def test_verify_correct_payment():
    demo_dir = os.path.join(os.path.dirname(__file__), "..", "demo")
    spec = os.path.join(demo_dir, "payment.aspec")
    impl = os.path.join(demo_dir, "payment_correct.py")
    
    source = open(spec).read()
    program = parse(source)
    contract = program.contracts[0]
    
    result = verify_contract(contract, impl)
    assert result.total > 0, "Should have checks"
    # Correct impl should pass most/all checks
    assert result.passed >= result.total * 0.7, f"Expected mostly passing, got {result.passed}/{result.total}"


def test_verify_buggy_payment():
    demo_dir = os.path.join(os.path.dirname(__file__), "..", "demo")
    spec = os.path.join(demo_dir, "payment.aspec")
    impl = os.path.join(demo_dir, "payment_buggy.py")
    
    source = open(spec).read()
    program = parse(source)
    contract = program.contracts[0]
    
    result = verify_contract(contract, impl)
    assert result.total > 0, "Should have checks"
    # Buggy impl should fail some checks
    assert result.failed > 0, f"Expected some failures, got {result.passed}/{result.total} passing"
