"""LexProb: A probabilistic legal verification language and compiler."""

from lexprob.parser import parse_lex, load_lex_file, ParseError
from lexprob.verifier import verify_program, VerificationResult, Diagnostic
from lexprob.engine import evaluate_scenario, EvaluationResult

__all__ = [
    "parse_lex",
    "load_lex_file",
    "ParseError",
    "verify_program",
    "VerificationResult",
    "Diagnostic",
    "evaluate_scenario",
    "EvaluationResult",
]
__version__ = "0.1.0"
