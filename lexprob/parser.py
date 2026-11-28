"""Recursive-descent parser for the .lex probabilistic legal DSL."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from lexprob.ast_nodes import (
    BinaryExpr,
    CorrelateDecl,
    Distribution,
    DomainDecl,
    Expr,
    FactDecl,
    IdentExpr,
    LiteralExpr,
    MoveDecl,
    Observation,
    Program,
    RuleDecl,
    ScenarioDecl,
    Span,
    StateDecl,
    SublemmaDecl,
    UnaryExpr,
    WeighSpec,
    WeighTerm,
)
from lexprob.lexer import LexError, Token, tokenize


class ParseError(Exception):
    def __init__(self, message: str, span: Span):
        super().__init__(f"{span}: {message}")
        self.message = message
        self.span = span


class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def peek(self, offset: int = 0) -> Token:
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def advance(self) -> Token:
        tok = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def match(self, *kinds: str) -> Optional[Token]:
        if self.peek().kind in kinds:
            return self.advance()
        return None

    def expect(self, kind: str, msg: Optional[str] = None) -> Token:
        tok = self.peek()
        if tok.kind != kind:
            raise ParseError(msg or f"Expected {kind}, got {tok.kind} ({tok.value!r})", tok.span)
        return self.advance()

    def expect_name(self) -> Token:
        """Accept IDENT or certain soft keywords as field/identifier names."""
        tok = self.peek()
        if tok.kind == "IDENT" or tok.value in {
            "outcomes",
            "actor",
            "bias",
            "prob",
            "moves",
            "observe",
            "description",
            "priority",
            "expr",
            "jurisdiction",
            "rho",
            "decider",
            "quote",
            "source_url",
            "law_type",
            "effective_from",
            "effective_until",
            "as_of",
        }:
            return self.advance()
        raise ParseError(f"Expected identifier, got {tok.kind} ({tok.value!r})", tok.span)

    def parse_program(self) -> Program:
        prog = Program()
        while self.peek().kind != "EOF":
            tok = self.peek()
            if tok.kind == "DOMAIN":
                if prog.domain is not None:
                    raise ParseError("Duplicate domain declaration", tok.span)
                prog.domain = self.parse_domain()
            elif tok.kind == "FACT":
                prog.facts.append(self.parse_fact())
            elif tok.kind == "STATE":
                prog.states.append(self.parse_state())
            elif tok.kind == "MOVE":
                prog.moves.append(self.parse_move())
            elif tok.kind == "SUBLEMMA":
                prog.sublemmas.append(self.parse_sublemma())
            elif tok.kind == "CORRELATE":
                prog.correlations.append(self.parse_correlate())
            elif tok.kind == "RULE":
                prog.rules.append(self.parse_rule())
            elif tok.kind == "SCENARIO":
                prog.scenarios.append(self.parse_scenario())
            else:
                raise ParseError(
                    f"Unexpected top-level token {tok.kind} ({tok.value!r})", tok.span
                )
        return prog

    # ------------------------------------------------------------------
    # Top-level declarations
    # ------------------------------------------------------------------

    def parse_domain(self) -> DomainDecl:
        kw = self.expect("DOMAIN")
        name = self.expect_name().value
        extends: Optional[str] = None
        if self.match("EXTENDS"):
            extends = self.expect("STRING").value
        self.expect("LBRACE")
        outcomes: List[str] = []
        default_outcome: Optional[str] = None
        description = ""
        jurisdiction = ""
        law_type = ""
        while self.peek().kind != "RBRACE":
            tok = self.peek()
            if tok.kind == "OUTCOMES":
                self.advance()
                self.expect("COLON")
                outcomes = self.parse_ident_list()
            elif tok.kind == "DEFAULT_OUTCOME":
                self.advance()
                self.expect("COLON")
                default_outcome = self.expect_name().value
            elif tok.kind == "DESCRIPTION":
                self.advance()
                self.expect("COLON")
                description = self.expect("STRING").value
            elif tok.kind == "JURISDICTION":
                self.advance()
                self.expect("COLON")
                jurisdiction = self.expect("STRING").value
            elif tok.kind == "LAW_TYPE":
                self.advance()
                self.expect("COLON")
                law_type = self.advance().value if self.peek().kind == "STRING" else self.expect_name().value
            else:
                raise ParseError(f"Unexpected field {tok.value!r} in domain block", tok.span)
            self.match("COMMA", "SEMI")
        self.expect("RBRACE")
        return DomainDecl(
            name=name,
            outcomes=outcomes,
            default_outcome=default_outcome,
            description=description,
            jurisdiction=jurisdiction,
            extends=extends,
            law_type=law_type,
            span=kw.span,
        )

    def parse_fact(self) -> FactDecl:
        kw = self.expect("FACT")
        name = self.expect_name().value
        self.expect("COLON")
        var_type = self.parse_type()
        self.expect("TILDE", "Expected '~' followed by prior distribution in fact declaration")
        prior = self.parse_distribution()
        description = ""
        cites: List[str] = []
        if self.match("LBRACE"):
            while self.peek().kind != "RBRACE":
                tok = self.peek()
                if tok.kind == "DESCRIPTION":
                    self.advance()
                    self.expect("COLON")
                    description = self.expect("STRING").value
                elif tok.kind == "CITE":
                    self.advance()
                    self.expect("COLON")
                    cites.extend(self.parse_cite_list())
                else:
                    raise ParseError(f"Unexpected field {tok.value!r} in fact block", tok.span)
                self.match("COMMA", "SEMI")
            self.expect("RBRACE")
        return FactDecl(
            name=name,
            var_type=var_type,
            prior=prior,
            description=description,
            cites=cites,
            span=kw.span,
        )

    def parse_state(self) -> StateDecl:
        kw = self.expect("STATE")
        name = self.expect_name().value
        self.expect("COLON")
        var_type = self.parse_type()
        self.expect("EQ")
        initial = self.parse_literal_value()
        description = ""
        if self.match("LBRACE"):
            while self.peek().kind != "RBRACE":
                tok = self.peek()
                if tok.kind == "DESCRIPTION":
                    self.advance()
                    self.expect("COLON")
                    description = self.expect("STRING").value
                else:
                    raise ParseError(f"Unexpected field {tok.value!r} in state block", tok.span)
                self.match("COMMA", "SEMI")
            self.expect("RBRACE")
        return StateDecl(
            name=name,
            var_type=var_type,
            initial=initial,
            description=description,
            span=kw.span,
        )

    def parse_move(self) -> MoveDecl:
        kw = self.expect("MOVE")
        name = self.expect_name().value
        self.expect("LBRACE")
        actor = "party"
        description = ""
        precondition: Optional[Expr] = None
        sets: Dict[str, Expr] = {}
        cites: List[str] = []
        jurisdiction = ""
        while self.peek().kind != "RBRACE":
            tok = self.peek()
            if tok.kind == "ACTOR":
                self.advance()
                self.expect("COLON")
                actor = self.expect_name().value if self.peek().kind != "STRING" else self.advance().value
            elif tok.kind == "DESCRIPTION":
                self.advance()
                self.expect("COLON")
                description = self.expect("STRING").value
            elif tok.kind == "PRECONDITION":
                self.advance()
                self.expect("COLON")
                precondition = self.parse_expr()
            elif tok.kind == "SETS":
                self.advance()
                self.expect("COLON")
                sets.update(self.parse_assignments())
            elif tok.kind == "CITE":
                self.advance()
                self.expect("COLON")
                cites.extend(self.parse_cite_list())
            elif tok.kind == "JURISDICTION":
                self.advance()
                self.expect("COLON")
                jurisdiction = self.expect("STRING").value
            else:
                raise ParseError(f"Unexpected field {tok.value!r} in move block", tok.span)
            self.match("COMMA", "SEMI")
        self.expect("RBRACE")
        return MoveDecl(
            name=name,
            actor=actor,
            description=description,
            precondition=precondition,
            sets=sets,
            cites=cites,
            jurisdiction=jurisdiction,
            span=kw.span,
        )

    def parse_sublemma(self) -> SublemmaDecl:
        kw = self.expect("SUBLEMMA")
        name = self.expect_name().value
        self.expect("LBRACE")
        description = ""
        prob: Optional[float] = None
        weigh: Optional[WeighSpec] = None
        expr: Optional[Expr] = None
        n_cases = 10
        cites: List[str] = []
        ungrounded = False
        jurisdiction = ""
        decider = ""
        quote = ""
        source_url = ""
        effective_from = ""
        effective_until = ""

        while self.peek().kind != "RBRACE":
            tok = self.peek()
            if tok.kind == "DESCRIPTION":
                self.advance()
                self.expect("COLON")
                description = self.expect("STRING").value
            elif tok.kind == "PROB":
                self.advance()
                self.expect("COLON")
                prob = float(self.parse_signed_number())
            elif tok.kind == "WEIGH":
                weigh = self.parse_weigh_spec()
            elif tok.kind == "EXPR":
                self.advance()
                self.expect("COLON")
                expr = self.parse_expr()
            elif tok.kind == "N_CASES":
                self.advance()
                self.expect("COLON")
                n_cases = int(self.parse_signed_number())
            elif tok.kind == "CITE":
                self.advance()
                self.expect("COLON")
                cites.extend(self.parse_cite_list())
            elif tok.kind == "UNGROUNDED":
                self.advance()
                self.expect("COLON")
                val = self.parse_literal_value()
                ungrounded = bool(val)
            elif tok.kind == "JURISDICTION":
                self.advance()
                self.expect("COLON")
                jurisdiction = self.expect("STRING").value
            elif tok.kind == "DECIDER":
                self.advance()
                self.expect("COLON")
                decider = self.advance().value if self.peek().kind == "STRING" else self.expect_name().value
            elif tok.kind == "QUOTE":
                self.advance()
                self.expect("COLON")
                quote = self.expect("STRING").value
            elif tok.kind == "SOURCE_URL":
                self.advance()
                self.expect("COLON")
                source_url = self.expect("STRING").value
            elif tok.kind == "EFFECTIVE_FROM":
                self.advance()
                self.expect("COLON")
                effective_from = self.expect("STRING").value
            elif tok.kind == "EFFECTIVE_UNTIL":
                self.advance()
                self.expect("COLON")
                effective_until = self.expect("STRING").value
            else:
                raise ParseError(f"Unexpected field {tok.value!r} in sublemma block", tok.span)
            self.match("COMMA", "SEMI")
        self.expect("RBRACE")

        return SublemmaDecl(
            name=name,
            description=description,
            prob=prob,
            weigh=weigh,
            expr=expr,
            n_cases=n_cases,
            cites=cites,
            ungrounded=ungrounded,
            jurisdiction=jurisdiction,
            decider=decider,
            quote=quote,
            source_url=source_url,
            effective_from=effective_from,
            effective_until=effective_until,
            span=kw.span,
        )

    def parse_correlate(self) -> CorrelateDecl:
        kw = self.expect("CORRELATE")
        self.expect("LBRACE")
        names: List[str] = []
        rho: Optional[float] = None
        cites: List[str] = []
        while self.peek().kind != "RBRACE":
            tok = self.peek()
            if tok.kind == "RHO":
                self.advance()
                self.expect("COLON")
                rho = float(self.parse_signed_number())
            elif tok.kind == "CITE":
                self.advance()
                self.expect("COLON")
                cites.extend(self.parse_cite_list())
            else:
                names.append(self.expect_name().value)
            self.match("COMMA", "SEMI")
        self.expect("RBRACE")
        if len(names) != 2:
            raise ParseError(
                f"correlate block requires exactly two sublemma names, got {len(names)}",
                kw.span,
            )
        if rho is None:
            raise ParseError("correlate block requires 'rho: <value>'", kw.span)
        return CorrelateDecl(left=names[0], right=names[1], rho=rho, cites=cites, span=kw.span)

    def parse_rule(self) -> RuleDecl:
        kw = self.expect("RULE")
        name = self.expect_name().value
        overrides: List[str] = []
        if self.match("OVERRIDES"):
            overrides.append(self.expect_name().value)
            while self.match("COMMA"):
                overrides.append(self.expect_name().value)
        self.expect("LBRACE")
        when_expr: Optional[Expr] = None
        priority = 0
        sets: Dict[str, Expr] = {}
        yields: Optional[str] = None
        else_yields: Optional[str] = None
        prob: Optional[float] = None
        weigh: Optional[WeighSpec] = None
        n_cases = 10
        description = ""
        cites: List[str] = []
        ungrounded = False
        jurisdiction = ""
        decider = ""
        quote = ""
        source_url = ""
        effective_from = ""
        effective_until = ""

        while self.peek().kind != "RBRACE":
            tok = self.peek()
            if tok.kind == "WHEN":
                self.advance()
                self.expect("COLON")
                when_expr = self.parse_expr()
            elif tok.kind == "PRIORITY":
                self.advance()
                self.expect("COLON")
                priority = int(self.parse_signed_number())
            elif tok.kind == "SETS":
                self.advance()
                self.expect("COLON")
                sets.update(self.parse_assignments())
            elif tok.kind == "YIELDS":
                self.advance()
                self.expect("COLON")
                yields = self.expect_name().value
                if self.match("ELSE"):
                    self.expect("COLON")
                    else_yields = self.expect_name().value
            elif tok.kind == "ELSE":
                self.advance()
                self.expect("COLON")
                else_yields = self.expect_name().value
            elif tok.kind == "PROB":
                self.advance()
                self.expect("COLON")
                prob = float(self.parse_signed_number())
            elif tok.kind == "WEIGH":
                weigh, yields, else_yields = self.parse_weigh_clause()
            elif tok.kind == "N_CASES":
                self.advance()
                self.expect("COLON")
                n_cases = int(self.parse_signed_number())
            elif tok.kind == "DESCRIPTION":
                self.advance()
                self.expect("COLON")
                description = self.expect("STRING").value
            elif tok.kind == "CITE":
                self.advance()
                self.expect("COLON")
                cites.extend(self.parse_cite_list())
            elif tok.kind == "UNGROUNDED":
                self.advance()
                self.expect("COLON")
                val = self.parse_literal_value()
                ungrounded = bool(val)
            elif tok.kind == "JURISDICTION":
                self.advance()
                self.expect("COLON")
                jurisdiction = self.expect("STRING").value
            elif tok.kind == "DECIDER":
                self.advance()
                self.expect("COLON")
                decider = self.advance().value if self.peek().kind == "STRING" else self.expect_name().value
            elif tok.kind == "QUOTE":
                self.advance()
                self.expect("COLON")
                quote = self.expect("STRING").value
            elif tok.kind == "SOURCE_URL":
                self.advance()
                self.expect("COLON")
                source_url = self.expect("STRING").value
            elif tok.kind == "EFFECTIVE_FROM":
                self.advance()
                self.expect("COLON")
                effective_from = self.expect("STRING").value
            elif tok.kind == "EFFECTIVE_UNTIL":
                self.advance()
                self.expect("COLON")
                effective_until = self.expect("STRING").value
            else:
                raise ParseError(f"Unexpected field {tok.value!r} in rule block", tok.span)
            self.match("COMMA", "SEMI")
        self.expect("RBRACE")

        if when_expr is None:
            when_expr = LiteralExpr(True, kw.span)

        return RuleDecl(
            name=name,
            when=when_expr,
            overrides=overrides,
            priority=priority,
            sets=sets,
            yields=yields,
            else_yields=else_yields,
            prob=prob,
            weigh=weigh,
            n_cases=n_cases,
            description=description,
            cites=cites,
            ungrounded=ungrounded,
            jurisdiction=jurisdiction,
            decider=decider,
            quote=quote,
            source_url=source_url,
            effective_from=effective_from,
            effective_until=effective_until,
            span=kw.span,
        )

    def parse_weigh_spec(self) -> WeighSpec:
        kw = self.expect("WEIGH")
        self.expect("COLON")
        self.expect("LBRACE")
        terms: List[WeighTerm] = []
        bias = 0.0
        while self.peek().kind != "RBRACE":
            if self.peek().kind == "BIAS":
                self.advance()
                self.expect("COLON")
                bias = self.parse_signed_number()
            else:
                term_span = self.peek().span
                weight = self.parse_signed_number()
                self.expect("STAR", "Expected '*' between weight and factor expression")
                expr = self.parse_expr()
                terms.append(WeighTerm(weight=weight, expr=expr, span=term_span))
            self.match("COMMA", "SEMI")
        self.expect("RBRACE")
        self.expect("ARROW")
        self.expect("LOGISTIC")
        return WeighSpec(terms=terms, bias=bias, span=kw.span)

    def parse_weigh_clause(self) -> Tuple[WeighSpec, str, Optional[str]]:
        spec = self.parse_weigh_spec()
        self.expect("ARROW")
        self.expect("YIELDS")
        self.expect("COLON")
        yields = self.expect_name().value
        else_yields: Optional[str] = None
        if self.match("ELSE"):
            self.expect("COLON")
            else_yields = self.expect_name().value
        return spec, yields, else_yields

    def parse_scenario(self) -> ScenarioDecl:
        kw = self.expect("SCENARIO")
        if self.peek().kind == "STRING":
            name = self.advance().value
        else:
            name = self.expect_name().value
        self.expect("LBRACE")
        observations: List[Observation] = []
        moves: List[str] = []
        description = ""
        as_of = ""
        while self.peek().kind != "RBRACE":
            tok = self.peek()
            if tok.kind == "DESCRIPTION":
                self.advance()
                self.expect("COLON")
                description = self.expect("STRING").value
            elif tok.kind == "AS_OF":
                self.advance()
                self.expect("COLON")
                as_of = self.expect("STRING").value
            elif tok.kind == "OBSERVE":
                self.advance()
                self.expect("COLON")
                self.expect("LBRACE")
                while self.peek().kind != "RBRACE":
                    obs_tok = self.expect_name()
                    if self.match("EQ"):
                        val = self.parse_literal_value()
                        observations.append(Observation(name=obs_tok.value, value=val, span=obs_tok.span))
                    elif self.match("TILDE"):
                        dist = self.parse_distribution()
                        observations.append(
                            Observation(name=obs_tok.value, distribution=dist, span=obs_tok.span)
                        )
                    else:
                        raise ParseError("Expected '=' or '~' in observe block", self.peek().span)
                    self.match("COMMA", "SEMI")
                self.expect("RBRACE")
            elif tok.kind == "MOVES":
                self.advance()
                self.expect("COLON")
                moves = self.parse_ident_list()
            else:
                raise ParseError(f"Unexpected field {tok.value!r} in scenario block", tok.span)
            self.match("COMMA", "SEMI")
        self.expect("RBRACE")
        return ScenarioDecl(
            name=name,
            observations=observations,
            moves=moves,
            description=description,
            as_of=as_of,
            span=kw.span,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def parse_type(self) -> str:
        tok = self.peek()
        if tok.kind in ("BOOL", "FLOAT", "ENUM"):
            return self.advance().value
        raise ParseError(f"Expected type (bool, float, enum), got {tok.value!r}", tok.span)

    def parse_distribution(self) -> Distribution:
        tok = self.expect_name()
        kind = tok.value.lower()
        self.expect("LPAREN")
        params: List[Any] = []
        if kind == "categorical":
            while self.peek().kind != "RPAREN":
                label = self.expect("STRING").value if self.peek().kind == "STRING" else self.expect_name().value
                self.expect("COLON")
                p = self.parse_signed_number()
                params.append((label, p))
                self.match("COMMA")
        elif kind == "const":
            params.append(self.parse_literal_value())
        else:
            while self.peek().kind != "RPAREN":
                params.append(self.parse_signed_number())
                self.match("COMMA")
        self.expect("RPAREN")
        return Distribution(kind=kind, params=tuple(params), span=tok.span)

    def parse_ident_list(self) -> List[str]:
        self.expect("LBRACKET")
        items: List[str] = []
        while self.peek().kind != "RBRACKET":
            items.append(self.expect_name().value)
            if not self.match("COMMA"):
                break
        self.expect("RBRACKET")
        return items

    def parse_cite_list(self) -> List[str]:
        if self.peek().kind == "STRING":
            return [self.advance().value]
        self.expect("LBRACKET")
        cites: List[str] = []
        while self.peek().kind != "RBRACKET":
            cites.append(self.expect("STRING").value)
            if not self.match("COMMA"):
                break
        self.expect("RBRACKET")
        return cites

    def parse_assignments(self) -> Dict[str, Expr]:
        result: Dict[str, Expr] = {}
        if self.match("LBRACE"):
            while self.peek().kind != "RBRACE":
                key = self.expect_name().value
                self.expect("EQ")
                result[key] = self.parse_expr()
                self.match("COMMA", "SEMI")
            self.expect("RBRACE")
        else:
            key = self.expect_name().value
            self.expect("EQ")
            result[key] = self.parse_expr()
        return result

    def parse_signed_number(self) -> float:
        neg = bool(self.match("MINUS"))
        tok = self.expect("NUMBER")
        val = float(tok.value)
        return -val if neg else val

    def parse_literal_value(self) -> Any:
        tok = self.peek()
        if tok.kind == "TRUE":
            self.advance()
            return True
        if tok.kind == "FALSE":
            self.advance()
            return False
        if tok.kind == "STRING":
            self.advance()
            return tok.value
        if tok.kind in ("NUMBER", "MINUS"):
            return self.parse_signed_number()
        raise ParseError(f"Expected literal value, got {tok.kind} ({tok.value!r})", tok.span)

    # ------------------------------------------------------------------
    # Expressions (precedence climbing)
    # ------------------------------------------------------------------

    def parse_expr(self) -> Expr:
        return self.parse_or()

    def parse_or(self) -> Expr:
        left = self.parse_and()
        while tok := self.match("OR"):
            right = self.parse_and()
            left = BinaryExpr("or", left, right, tok.span)
        return left

    def parse_and(self) -> Expr:
        left = self.parse_not()
        while tok := self.match("AND"):
            right = self.parse_not()
            left = BinaryExpr("and", left, right, tok.span)
        return left

    def parse_not(self) -> Expr:
        if tok := self.match("NOT"):
            return UnaryExpr("not", self.parse_not(), tok.span)
        return self.parse_comparison()

    def parse_comparison(self) -> Expr:
        left = self.parse_additive()
        if tok := self.match("EQEQ", "NEQ", "LT", "LTE", "GT", "GTE"):
            right = self.parse_additive()
            return BinaryExpr(tok.value, left, right, tok.span)
        return left

    def parse_additive(self) -> Expr:
        left = self.parse_multiplicative()
        while tok := self.match("PLUS", "MINUS"):
            right = self.parse_multiplicative()
            left = BinaryExpr(tok.value, left, right, tok.span)
        return left

    def parse_multiplicative(self) -> Expr:
        left = self.parse_unary()
        while tok := self.match("STAR", "SLASH"):
            right = self.parse_unary()
            left = BinaryExpr(tok.value, left, right, tok.span)
        return left

    def parse_unary(self) -> Expr:
        if tok := self.match("MINUS"):
            return UnaryExpr("-", self.parse_unary(), tok.span)
        return self.parse_primary()

    def parse_primary(self) -> Expr:
        tok = self.peek()
        if tok.kind == "TRUE":
            self.advance()
            return LiteralExpr(True, tok.span)
        if tok.kind == "FALSE":
            self.advance()
            return LiteralExpr(False, tok.span)
        if tok.kind == "NUMBER":
            self.advance()
            return LiteralExpr(float(tok.value), tok.span)
        if tok.kind == "STRING":
            self.advance()
            return LiteralExpr(tok.value, tok.span)
        if tok.kind == "LPAREN":
            self.advance()
            expr = self.parse_expr()
            self.expect("RPAREN")
            return expr
        if tok.kind == "IDENT":
            self.advance()
            return IdentExpr(tok.value, tok.span)
        raise ParseError(f"Expected expression, got {tok.kind} ({tok.value!r})", tok.span)


def parse_lex(source: str) -> Program:
    """Parse a .lex source string into a Program AST."""
    try:
        tokens = tokenize(source)
    except LexError as exc:
        raise ParseError(exc.message, exc.span) from exc
    return Parser(tokens).parse_program()


def _merge_programs(parent: Program, child: Program) -> Program:
    """Merge an inherited parent Program with a child Program."""
    parent_jur = parent.domain.jurisdiction if parent.domain else ""

    # Stamp parent's domain jurisdiction onto parent declarations lacking explicit jurisdiction
    # so child's domain jurisdiction does not overwrite parent's binding court level.
    parent_moves = list(parent.moves)
    parent_sublemmas = list(parent.sublemmas)
    parent_rules = list(parent.rules)
    if parent_jur:
        for mv in parent_moves:
            if not mv.jurisdiction:
                mv.jurisdiction = parent_jur
        for sl in parent_sublemmas:
            if not sl.jurisdiction:
                sl.jurisdiction = parent_jur
        for r in parent_rules:
            if not r.jurisdiction:
                r.jurisdiction = parent_jur

    merged_domain: Optional[DomainDecl] = None
    if child.domain is not None and parent.domain is not None:
        outcomes = list(parent.domain.outcomes)
        for o in child.domain.outcomes:
            if o not in outcomes:
                outcomes.append(o)
        merged_domain = DomainDecl(
            name=child.domain.name,
            outcomes=outcomes,
            default_outcome=child.domain.default_outcome or parent.domain.default_outcome,
            description=child.domain.description or parent.domain.description,
            jurisdiction=child.domain.jurisdiction or parent.domain.jurisdiction,
            extends=child.domain.extends,
            law_type=child.domain.law_type or parent.domain.law_type,
            span=child.domain.span,
        )
    else:
        merged_domain = child.domain or parent.domain

    # Scenarios: child replaces same-named parent scenario, else appends
    scenarios = list(parent.scenarios)
    scen_idx = {s.name: i for i, s in enumerate(scenarios)}
    for sc in child.scenarios:
        if sc.name in scen_idx:
            scenarios[scen_idx[sc.name]] = sc
        else:
            scen_idx[sc.name] = len(scenarios)
            scenarios.append(sc)

    return Program(
        domain=merged_domain,
        facts=list(parent.facts) + list(child.facts),
        states=list(parent.states) + list(child.states),
        moves=parent_moves + list(child.moves),
        rules=parent_rules + list(child.rules),
        scenarios=scenarios,
        sublemmas=parent_sublemmas + list(child.sublemmas),
        correlations=list(parent.correlations) + list(child.correlations),
    )


def load_lex_file(path: Union[str, Path], _seen: Optional[Set[Path]] = None) -> Program:
    """Load a .lex file, recursively resolving any `extends` parent declarations."""
    resolved = Path(path).resolve()
    seen = set(_seen) if _seen is not None else set()
    if resolved in seen:
        raise ParseError(f"Circular extends chain detected involving '{resolved}'", Span(1, 1))
    seen.add(resolved)

    source = resolved.read_text(encoding="utf-8")
    prog = parse_lex(source)

    if prog.domain is not None and prog.domain.extends:
        parent_path = (resolved.parent / prog.domain.extends).resolve()
        if not parent_path.exists():
            raise ParseError(
                f"Extended file '{prog.domain.extends}' not found (resolved to '{parent_path}')",
                prog.domain.span,
            )
        parent_prog = load_lex_file(parent_path, _seen=seen)
        return _merge_programs(parent_prog, prog)

    return prog
