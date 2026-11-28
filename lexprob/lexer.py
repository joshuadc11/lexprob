"""Lexer for the .lex probabilistic legal DSL."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from lexprob.ast_nodes import Span


class LexError(Exception):
    def __init__(self, message: str, span: Span):
        super().__init__(f"{span}: {message}")
        self.message = message
        self.span = span


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    span: Span


KEYWORDS = {
    "domain",
    "extends",
    "outcomes",
    "default_outcome",
    "description",
    "jurisdiction",
    "law_type",
    "decider",
    "quote",
    "source_url",
    "effective_from",
    "effective_until",
    "as_of",
    "fact",
    "state",
    "move",
    "sublemma",
    "correlate",
    "rho",
    "rule",
    "scenario",
    "actor",
    "precondition",
    "sets",
    "cite",
    "when",
    "overrides",
    "priority",
    "yields",
    "else",
    "prob",
    "weigh",
    "bias",
    "logistic",
    "expr",
    "n_cases",
    "ungrounded",
    "observe",
    "moves",
    "bool",
    "float",
    "enum",
    "true",
    "false",
    "and",
    "or",
    "not",
}

TWO_CHAR_OPS = {
    "==": "EQEQ",
    "!=": "NEQ",
    "<=": "LTE",
    ">=": "GTE",
    "->": "ARROW",
}

ONE_CHAR_TOKENS = {
    "{": "LBRACE",
    "}": "RBRACE",
    "[": "LBRACKET",
    "]": "RBRACKET",
    "(": "LPAREN",
    ")": "RPAREN",
    ":": "COLON",
    ",": "COMMA",
    ";": "SEMI",
    "=": "EQ",
    "~": "TILDE",
    "+": "PLUS",
    "-": "MINUS",
    "*": "STAR",
    "/": "SLASH",
    "<": "LT",
    ">": "GT",
}


def tokenize(source: str) -> List[Token]:
    tokens: List[Token] = []
    i = 0
    n = len(source)
    line = 1
    col = 1

    while i < n:
        ch = source[i]

        # Whitespace
        if ch in " \t\r":
            i += 1
            col += 1
            continue
        if ch == "\n":
            i += 1
            line += 1
            col = 1
            continue

        # Comments
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            while i < n and source[i] != "\n":
                i += 1
                col += 1
            continue
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            start_span = Span(line, col)
            i += 2
            col += 2
            closed = False
            while i + 1 < n:
                if source[i] == "*" and source[i + 1] == "/":
                    i += 2
                    col += 2
                    closed = True
                    break
                if source[i] == "\n":
                    line += 1
                    col = 1
                else:
                    col += 1
                i += 1
            if not closed:
                raise LexError("Unterminated block comment", start_span)
            continue

        span = Span(line, col)

        # String literal
        if ch == '"':
            i += 1
            col += 1
            buf: List[str] = []
            closed = False
            while i < n:
                c = source[i]
                if c == "\\":
                    if i + 1 >= n:
                        raise LexError("Unterminated escape sequence", span)
                    nxt = source[i + 1]
                    if nxt == "u":
                        if i + 6 > n:
                            raise LexError("Incomplete \\uXXXX unicode escape", span)
                        hex_digits = source[i + 2 : i + 6]
                        try:
                            buf.append(chr(int(hex_digits, 16)))
                        except ValueError:
                            raise LexError(f"Invalid \\uXXXX unicode escape: \\u{hex_digits}", span)
                        i += 6
                        col += 6
                        continue
                    escape_map = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}
                    buf.append(escape_map.get(nxt, nxt))
                    i += 2
                    col += 2
                    continue
                if c == '"':
                    i += 1
                    col += 1
                    closed = True
                    break
                if c == "\n":
                    line += 1
                    col = 1
                else:
                    col += 1
                buf.append(c)
                i += 1
            if not closed:
                raise LexError("Unterminated string literal", span)
            tokens.append(Token("STRING", "".join(buf), span))
            continue

        # Number literal
        if ch.isdigit() or (ch == "." and i + 1 < n and source[i + 1].isdigit()):
            start = i
            has_dot = False
            while i < n and (source[i].isdigit() or (source[i] == "." and not has_dot)):
                if source[i] == ".":
                    has_dot = True
                i += 1
                col += 1
            tokens.append(Token("NUMBER", source[start:i], span))
            continue

        # Two-char operators
        if i + 1 < n and source[i : i + 2] in TWO_CHAR_OPS:
            op = source[i : i + 2]
            tokens.append(Token(TWO_CHAR_OPS[op], op, span))
            i += 2
            col += 2
            continue

        # Single-char tokens
        if ch in ONE_CHAR_TOKENS:
            tokens.append(Token(ONE_CHAR_TOKENS[ch], ch, span))
            i += 1
            col += 1
            continue

        # Identifier or keyword
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (source[i].isalnum() or source[i] == "_"):
                i += 1
                col += 1
            word = source[start:i]
            kind = word.upper() if word in KEYWORDS else "IDENT"
            tokens.append(Token(kind, word, span))
            continue

        raise LexError(f"Unexpected character {ch!r}", span)

    tokens.append(Token("EOF", "", Span(line, col)))
    return tokens
