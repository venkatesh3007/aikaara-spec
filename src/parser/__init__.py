from .lexer import Lexer, Token, TokenType
from .ast_nodes import *
from .parser import Parser

def parse(source: str) -> "Program":
    """Parse AikaaraSpec source into an AST."""
    lexer = Lexer(source)
    tokens = lexer.tokenize()
    parser = Parser(tokens)
    return parser.parse()
