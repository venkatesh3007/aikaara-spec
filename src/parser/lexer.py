"""Tokenizer for AikaaraSpec."""
from enum import Enum, auto
from dataclasses import dataclass
import re


class TokenType(Enum):
    # Literals
    NUMBER = auto()
    STRING = auto()
    MONEY = auto()
    PERCENTAGE = auto()
    DURATION = auto()
    
    # Keywords
    CONTRACT = auto()
    TYPE = auto()
    INPUTS = auto()
    OUTPUTS = auto()
    REQUIRES = auto()
    ENSURES = auto()
    INVARIANTS = auto()
    EDGE_CASES = auto()
    FORALL = auto()
    EXISTS = auto()
    IN = auto()
    AND = auto()
    OR = auto()
    NOT = auto()
    IMPLIES = auto()
    TRUE = auto()
    FALSE = auto()
    IMPORT = auto()
    
    # Symbols
    LBRACE = auto()
    RBRACE = auto()
    LPAREN = auto()
    RPAREN = auto()
    LANGLE = auto()
    RANGLE = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    COLON = auto()
    COMMA = auto()
    DOT = auto()
    
    # Operators
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    PERCENT = auto()
    EQ = auto()
    NEQ = auto()
    LTE = auto()
    GTE = auto()
    
    # Other
    IDENT = auto()
    NEWLINE = auto()
    EOF = auto()


KEYWORDS = {
    "contract": TokenType.CONTRACT,
    "type": TokenType.TYPE,
    "inputs": TokenType.INPUTS,
    "outputs": TokenType.OUTPUTS,
    "requires": TokenType.REQUIRES,
    "ensures": TokenType.ENSURES,
    "invariants": TokenType.INVARIANTS,
    "edge_cases": TokenType.EDGE_CASES,
    "forall": TokenType.FORALL,
    "exists": TokenType.EXISTS,
    "in": TokenType.IN,
    "and": TokenType.AND,
    "or": TokenType.OR,
    "not": TokenType.NOT,
    "implies": TokenType.IMPLIES,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
    "import": TokenType.IMPORT,
}

CURRENCY_SYMBOLS = {"₹": "INR", "$": "USD", "€": "EUR", "£": "GBP"}
DURATION_UNITS = {"days", "hours", "minutes", "seconds"}


@dataclass
class Token:
    type: TokenType
    value: str
    line: int
    col: int
    
    def __repr__(self):
        return f"Token({self.type.name}, {self.value!r}, L{self.line})"


class LexerError(Exception):
    def __init__(self, msg, line, col):
        super().__init__(f"Line {line}, col {col}: {msg}")
        self.line = line
        self.col = col


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens: list[Token] = []
    
    def peek(self, offset=0) -> str:
        p = self.pos + offset
        return self.source[p] if p < len(self.source) else ""
    
    def advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch
    
    def at_end(self) -> bool:
        return self.pos >= len(self.source)
    
    def skip_whitespace(self):
        while not self.at_end() and self.source[self.pos] in " \t\r":
            self.advance()
    
    def skip_comment(self) -> bool:
        if self.peek() == "/" and self.peek(1) == "/":
            while not self.at_end() and self.source[self.pos] != "\n":
                self.advance()
            return True
        if self.peek() == "/" and self.peek(1) == "*":
            self.advance()
            self.advance()
            while not self.at_end():
                if self.peek() == "*" and self.peek(1) == "/":
                    self.advance()
                    self.advance()
                    return True
                self.advance()
            raise LexerError("Unterminated block comment", self.line, self.col)
        return False
    
    def read_number(self) -> str:
        start = self.pos
        while not self.at_end() and (self.source[self.pos].isdigit() or self.source[self.pos] == "."):
            self.advance()
        return self.source[start:self.pos]
    
    def read_string(self) -> str:
        self.advance()  # opening quote
        start = self.pos
        while not self.at_end() and self.source[self.pos] != '"':
            if self.source[self.pos] == "\\":
                self.advance()
            self.advance()
        if self.at_end():
            raise LexerError("Unterminated string", self.line, self.col)
        val = self.source[start:self.pos]
        self.advance()  # closing quote
        return val
    
    def read_ident(self) -> str:
        start = self.pos
        while not self.at_end() and (self.source[self.pos].isalnum() or self.source[self.pos] == "_"):
            self.advance()
        return self.source[start:self.pos]
    
    def emit(self, ttype: TokenType, value: str, line: int, col: int):
        self.tokens.append(Token(ttype, value, line, col))
    
    def tokenize(self) -> list[Token]:
        while not self.at_end():
            self.skip_whitespace()
            if self.at_end():
                break
            
            if self.skip_comment():
                continue
            
            ch = self.peek()
            line, col = self.line, self.col
            
            # Newlines (significant for separating expressions)
            if ch == "\n":
                self.advance()
                self.emit(TokenType.NEWLINE, "\\n", line, col)
                continue
            
            # Currency literals: ₹1000, $50.00
            if ch in CURRENCY_SYMBOLS:
                currency = CURRENCY_SYMBOLS[ch]
                self.advance()
                num = self.read_number()
                self.emit(TokenType.MONEY, f"{currency}:{num}", line, col)
                continue
            
            # Strings
            if ch == '"':
                val = self.read_string()
                self.emit(TokenType.STRING, val, line, col)
                continue
            
            # Numbers (may become percentage or duration)
            if ch.isdigit():
                num = self.read_number()
                # Check for % suffix
                if not self.at_end() and self.peek() == "%":
                    self.advance()
                    self.emit(TokenType.PERCENTAGE, num, line, col)
                    continue
                # Check for duration suffix
                rest_start = self.pos
                suffix = ""
                while not self.at_end() and self.source[self.pos].isalpha():
                    suffix += self.source[self.pos]
                    self.pos += 1
                if suffix in DURATION_UNITS:
                    self.emit(TokenType.DURATION, f"{num}:{suffix}", line, col)
                    continue
                else:
                    self.pos = rest_start  # rewind
                self.emit(TokenType.NUMBER, num, line, col)
                continue
            
            # Identifiers and keywords
            if ch.isalpha() or ch == "_":
                word = self.read_ident()
                ttype = KEYWORDS.get(word, TokenType.IDENT)
                self.emit(ttype, word, line, col)
                continue
            
            # Two-character operators
            two = ch + self.peek(1) if not self.at_end() else ""
            if two == "==":
                self.advance(); self.advance()
                self.emit(TokenType.EQ, "==", line, col); continue
            if two == "!=":
                self.advance(); self.advance()
                self.emit(TokenType.NEQ, "!=", line, col); continue
            if two == "<=":
                self.advance(); self.advance()
                self.emit(TokenType.LTE, "<=", line, col); continue
            if two == ">=":
                self.advance(); self.advance()
                self.emit(TokenType.GTE, ">=", line, col); continue
            
            # Single-character tokens
            singles = {
                "{": TokenType.LBRACE, "}": TokenType.RBRACE,
                "(": TokenType.LPAREN, ")": TokenType.RPAREN,
                "<": TokenType.LANGLE, ">": TokenType.RANGLE,
                "[": TokenType.LBRACKET, "]": TokenType.RBRACKET,
                ":": TokenType.COLON, ",": TokenType.COMMA,
                ".": TokenType.DOT, "+": TokenType.PLUS,
                "-": TokenType.MINUS, "*": TokenType.STAR,
                "/": TokenType.SLASH, "%": TokenType.PERCENT,
            }
            if ch in singles:
                self.advance()
                self.emit(singles[ch], ch, line, col)
                continue
            
            raise LexerError(f"Unexpected character: {ch!r}", line, col)
        
        self.emit(TokenType.EOF, "", self.line, self.col)
        return self.tokens
