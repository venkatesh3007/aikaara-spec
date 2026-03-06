"""Tests for the AikaaraSpec parser."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.parser import parse
from src.parser.ast_nodes import *
from src.parser.lexer import Lexer, TokenType
from src.parser.parser import ParseError


def test_lexer_basic():
    tokens = Lexer("contract foo { }").tokenize()
    types = [t.type for t in tokens if t.type != TokenType.EOF]
    assert TokenType.CONTRACT in types
    assert TokenType.IDENT in types
    assert TokenType.LBRACE in types
    assert TokenType.RBRACE in types


def test_lexer_money():
    tokens = Lexer("$50.00").tokenize()
    assert tokens[0].type == TokenType.MONEY
    assert "USD" in tokens[0].value


def test_lexer_percentage():
    tokens = Lexer("15%").tokenize()
    assert tokens[0].type == TokenType.PERCENTAGE


def test_lexer_duration():
    tokens = Lexer("365days").tokenize()
    assert tokens[0].type == TokenType.DURATION


def test_parse_minimal_contract():
    prog = parse("contract test { }")
    assert len(prog.contracts) == 1
    assert prog.contracts[0].name == "test"


def test_parse_inputs():
    src = """
    contract test {
        inputs {
            amount: Decimal
            name: String
        }
    }
    """
    prog = parse(src)
    c = prog.contracts[0]
    assert len(c.inputs) == 2
    assert c.inputs[0].name == "amount"
    assert c.inputs[0].type_info.type_name == "Decimal"


def test_parse_ensures():
    src = """
    contract test {
        inputs {
            a: Decimal
        }
        outputs {
            b: Decimal
        }
        ensures {
            b == a + 1
        }
    }
    """
    prog = parse(src)
    c = prog.contracts[0]
    assert len(c.ensures) == 1
    assert isinstance(c.ensures[0], BinaryOp)


def test_parse_edge_cases():
    src = '''
    contract test {
        edge_cases {
            "zero input": a == 0 implies b == 0
        }
    }
    '''
    prog = parse(src)
    c = prog.contracts[0]
    assert len(c.edge_cases) == 1
    assert c.edge_cases[0].name == "zero input"


def test_parse_enum_type():
    src = """
    contract test {
        inputs {
            status: Enum[active, inactive, pending]
        }
    }
    """
    prog = parse(src)
    tc = prog.contracts[0].inputs[0].type_info
    assert tc.type_name == "Enum"
    assert tc.params == ["active", "inactive", "pending"]


def test_parse_constraint():
    src = """
    contract test {
        inputs {
            amount: Decimal (amount > 0)
        }
    }
    """
    prog = parse(src)
    tc = prog.contracts[0].inputs[0].type_info
    assert tc.constraint is not None
    assert isinstance(tc.constraint, BinaryOp)


def test_parse_generic_type():
    src = """
    contract test {
        inputs {
            items: List<Int>
        }
    }
    """
    prog = parse(src)
    tc = prog.contracts[0].inputs[0].type_info
    assert tc.type_name == "List"
    assert tc.params == ["Int"]


def test_parse_all_example_contracts():
    """Parse all .aspec files in contracts/."""
    contracts_dir = os.path.join(os.path.dirname(__file__), "..", "contracts")
    for root, dirs, files in os.walk(contracts_dir):
        for f in files:
            if f.endswith(".aspec"):
                path = os.path.join(root, f)
                source = open(path).read()
                prog = parse(source)
                assert len(prog.contracts) >= 1, f"No contracts in {f}"


def test_parse_demo_contract():
    demo = os.path.join(os.path.dirname(__file__), "..", "demo", "payment.aspec")
    source = open(demo).read()
    prog = parse(source)
    c = prog.contracts[0]
    assert c.name == "process_payment"
    assert len(c.inputs) == 3
    assert len(c.outputs) == 3
    assert len(c.ensures) >= 5
    assert len(c.edge_cases) >= 3
