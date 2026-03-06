"""Recursive descent parser for AikaaraSpec."""
from .lexer import Token, TokenType
from .ast_nodes import *


class ParseError(Exception):
    def __init__(self, msg: str, token: Token):
        super().__init__(f"Line {token.line}, col {token.col}: {msg}")
        self.token = token


class Parser:
    def __init__(self, tokens: list[Token]):
        # Filter out newlines for simpler parsing
        self.tokens = [t for t in tokens if t.type != TokenType.NEWLINE]
        self.pos = 0
    
    def peek(self) -> Token:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else self.tokens[-1]
    
    def at(self, *types: TokenType) -> bool:
        return self.peek().type in types
    
    def advance(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok
    
    def expect(self, ttype: TokenType, msg: str = "") -> Token:
        tok = self.peek()
        if tok.type != ttype:
            raise ParseError(msg or f"Expected {ttype.name}, got {tok.type.name} ({tok.value!r})", tok)
        return self.advance()
    
    def parse(self) -> Program:
        contracts = []
        while not self.at(TokenType.EOF):
            contracts.append(self.parse_contract())
        return Program(contracts=contracts)
    
    def parse_contract(self) -> Contract:
        tok = self.expect(TokenType.CONTRACT, "Expected 'contract'")
        name_tok = self.expect(TokenType.IDENT, "Expected contract name")
        self.expect(TokenType.LBRACE, "Expected '{'")
        
        contract = Contract(name=name_tok.value, line=tok.line)
        
        while not self.at(TokenType.RBRACE, TokenType.EOF):
            section = self.peek()
            if section.type == TokenType.INPUTS:
                self.advance()
                contract.inputs = self.parse_fields_block()
            elif section.type == TokenType.OUTPUTS:
                self.advance()
                contract.outputs = self.parse_fields_block()
            elif section.type == TokenType.REQUIRES:
                self.advance()
                contract.requires = self.parse_exprs_block()
            elif section.type == TokenType.ENSURES:
                self.advance()
                contract.ensures = self.parse_exprs_block()
            elif section.type == TokenType.INVARIANTS:
                self.advance()
                contract.invariants = self.parse_exprs_block()
            elif section.type == TokenType.EDGE_CASES:
                self.advance()
                contract.edge_cases = self.parse_edge_cases_block()
            else:
                raise ParseError(f"Unexpected section: {section.value!r}", section)
        
        self.expect(TokenType.RBRACE, "Expected '}'")
        return contract
    
    def parse_fields_block(self) -> list[FieldDef]:
        self.expect(TokenType.LBRACE)
        fields = []
        while not self.at(TokenType.RBRACE, TokenType.EOF):
            fields.append(self.parse_field())
        self.expect(TokenType.RBRACE)
        return fields
    
    def parse_field(self) -> FieldDef:
        name_tok = self.expect(TokenType.IDENT, "Expected field name")
        self.expect(TokenType.COLON, "Expected ':'")
        type_info = self.parse_type_constraint()
        return FieldDef(name=name_tok.value, type_info=type_info, line=name_tok.line)
    
    def parse_type_constraint(self) -> TypeConstraint:
        type_name = self.expect(TokenType.IDENT, "Expected type name").value
        params = []
        
        # Generic params: List<Int>, Map<String, Int>
        if self.at(TokenType.LANGLE):
            self.advance()
            params.append(self.expect(TokenType.IDENT).value)
            while self.at(TokenType.COMMA):
                self.advance()
                params.append(self.expect(TokenType.IDENT).value)
            self.expect(TokenType.RANGLE, "Expected '>'")
        
        # Enum[a, b, c]
        if self.at(TokenType.LBRACKET):
            self.advance()
            params.append(self.expect(TokenType.IDENT).value)
            while self.at(TokenType.COMMA):
                self.advance()
                params.append(self.expect(TokenType.IDENT).value)
            self.expect(TokenType.RBRACKET, "Expected ']'")
        
        # Inline constraint: (expr)
        constraint = None
        if self.at(TokenType.LPAREN):
            self.advance()
            constraint = self.parse_expr()
            self.expect(TokenType.RPAREN, "Expected ')'")
        
        return TypeConstraint(type_name=type_name, params=params, constraint=constraint)
    
    def parse_exprs_block(self) -> list[Expr]:
        self.expect(TokenType.LBRACE)
        exprs = []
        while not self.at(TokenType.RBRACE, TokenType.EOF):
            exprs.append(self.parse_expr())
        self.expect(TokenType.RBRACE)
        return exprs
    
    def parse_edge_cases_block(self) -> list[EdgeCase]:
        self.expect(TokenType.LBRACE)
        cases = []
        while not self.at(TokenType.RBRACE, TokenType.EOF):
            name_tok = self.expect(TokenType.STRING, "Expected edge case name string")
            self.expect(TokenType.COLON, "Expected ':'")
            expr = self.parse_expr()
            cases.append(EdgeCase(name=name_tok.value, expr=expr, line=name_tok.line))
        self.expect(TokenType.RBRACE)
        return cases
    
    # --- Expression parsing (precedence climbing) ---
    
    def parse_expr(self) -> Expr:
        return self.parse_implies()
    
    def parse_implies(self) -> Expr:
        left = self.parse_or()
        while self.at(TokenType.IMPLIES):
            self.advance()
            right = self.parse_or()
            left = Implies(left=left, right=right, line=left.line)
        return left
    
    def parse_or(self) -> Expr:
        left = self.parse_and()
        while self.at(TokenType.OR):
            self.advance()
            right = self.parse_and()
            left = BinaryOp(left=left, op="or", right=right, line=left.line)
        return left
    
    def parse_and(self) -> Expr:
        left = self.parse_comparison()
        while self.at(TokenType.AND):
            self.advance()
            right = self.parse_comparison()
            left = BinaryOp(left=left, op="and", right=right, line=left.line)
        return left
    
    def parse_comparison(self) -> Expr:
        left = self.parse_addition()
        comp_ops = {TokenType.EQ: "==", TokenType.NEQ: "!=", TokenType.LANGLE: "<",
                    TokenType.RANGLE: ">", TokenType.LTE: "<=", TokenType.GTE: ">="}
        while self.peek().type in comp_ops:
            op = comp_ops[self.advance().type]
            right = self.parse_addition()
            left = BinaryOp(left=left, op=op, right=right, line=left.line)
        return left
    
    def parse_addition(self) -> Expr:
        left = self.parse_multiplication()
        while self.at(TokenType.PLUS, TokenType.MINUS):
            op = self.advance().value
            right = self.parse_multiplication()
            left = BinaryOp(left=left, op=op, right=right, line=left.line)
        return left
    
    def parse_multiplication(self) -> Expr:
        left = self.parse_unary()
        while self.at(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            op = self.advance().value
            right = self.parse_unary()
            left = BinaryOp(left=left, op=op, right=right, line=left.line)
        return left
    
    def parse_unary(self) -> Expr:
        if self.at(TokenType.NOT):
            tok = self.advance()
            operand = self.parse_unary()
            return UnaryOp(op="not", operand=operand, line=tok.line)
        if self.at(TokenType.MINUS):
            tok = self.advance()
            operand = self.parse_unary()
            return UnaryOp(op="-", operand=operand, line=tok.line)
        return self.parse_postfix()
    
    def parse_postfix(self) -> Expr:
        expr = self.parse_primary()
        while True:
            if self.at(TokenType.DOT):
                self.advance()
                field_name = self.expect(TokenType.IDENT, "Expected field name after '.'").value
                expr = FieldAccess(obj=expr, field_name=field_name, line=expr.line)
            elif self.at(TokenType.LPAREN) and isinstance(expr, Identifier):
                self.advance()
                args = []
                if not self.at(TokenType.RPAREN):
                    args.append(self.parse_expr())
                    while self.at(TokenType.COMMA):
                        self.advance()
                        args.append(self.parse_expr())
                self.expect(TokenType.RPAREN, "Expected ')'")
                expr = FunctionCall(name=expr.name, args=args, line=expr.line)
            else:
                break
        return expr
    
    def parse_primary(self) -> Expr:
        tok = self.peek()
        
        # Quantifiers
        if tok.type in (TokenType.FORALL, TokenType.EXISTS):
            kind = self.advance().value
            var = self.expect(TokenType.IDENT, "Expected variable name").value
            self.expect(TokenType.IN, "Expected 'in'")
            collection = self.parse_primary()
            self.expect(TokenType.COLON, "Expected ':'")
            body = self.parse_expr()
            return Quantifier(kind=kind, var=var, collection=collection, body=body, line=tok.line)
        
        # Parenthesized expression
        if tok.type == TokenType.LPAREN:
            self.advance()
            expr = self.parse_expr()
            self.expect(TokenType.RPAREN, "Expected ')'")
            return expr
        
        # Literals
        if tok.type == TokenType.NUMBER:
            self.advance()
            return NumberLiteral(value=float(tok.value), line=tok.line)
        if tok.type == TokenType.STRING:
            self.advance()
            return StringLiteral(value=tok.value, line=tok.line)
        if tok.type == TokenType.MONEY:
            self.advance()
            currency, amount = tok.value.split(":")
            return MoneyLiteral(amount=float(amount), currency=currency, line=tok.line)
        if tok.type == TokenType.PERCENTAGE:
            self.advance()
            return PercentageLiteral(value=float(tok.value), line=tok.line)
        if tok.type == TokenType.DURATION:
            self.advance()
            val, unit = tok.value.split(":")
            return DurationLiteral(value=float(val), unit=unit, line=tok.line)
        if tok.type == TokenType.TRUE:
            self.advance()
            return BoolLiteral(value=True, line=tok.line)
        if tok.type == TokenType.FALSE:
            self.advance()
            return BoolLiteral(value=False, line=tok.line)
        
        # Identifiers
        if tok.type == TokenType.IDENT:
            self.advance()
            return Identifier(name=tok.value, line=tok.line)
        
        raise ParseError(f"Unexpected token: {tok.value!r}", tok)
