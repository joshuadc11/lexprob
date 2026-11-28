"""Auto-generate official Gemini Decisions API question schemas directly from any .lex Program."""

from __future__ import annotations

from typing import Any, Dict, List

from lexprob.ast_nodes import Program


def _humanize(ident: str) -> str:
    return ident.replace("_", " ").strip()


def _default_score_criteria(name: str, description: str) -> List[str]:
    label = description.rstrip(".") if description else _humanize(name)
    return [
        f"Very low / absent ({label}).",
        f"Low / weak ({label}).",
        f"Moderate / mixed ({label}).",
        f"Strong / substantial ({label}).",
        f"Very strong / overwhelming ({label}).",
    ]


def generate_decision_questions_from_lex(program: Program) -> Dict[str, Dict[str, Any]]:
    """Generate an official `gemini-decision-1` questions dict directly from a parsed `.lex` AST.

    Supports any domain without custom Python pack boilerplate:
    - `bool` facts -> `noul`
    - `float` facts -> 5-level 0-indexed `score` rubric
    - `enum` facts -> `choice`
    - `move`s -> `move_<name>` (`noul`)
    - probabilistic `sublemma`s (non-`expr`) -> `sublemma_<name>` (`noul`)
    - `domain.outcomes` -> `outcome` (`choice`)
    """
    questions: Dict[str, Dict[str, Any]] = {}

    for f in program.facts:
        desc = f.description.strip() if f.description else f"Whether {_humanize(f.name)} holds in this case."
        if f.var_type == "bool":
            questions[f.name] = {
                "type": "noul",
                "instructions": desc,
            }
        elif f.var_type == "float":
            questions[f.name] = {
                "type": "score",
                "instructions": f.description.strip()
                if f.description
                else f"Rate the strength of {_humanize(f.name)} in this opinion.",
                "criteria": _default_score_criteria(f.name, f.description),
            }
        elif f.var_type == "enum" and f.prior.kind == "categorical":
            criteria = {
                str(label): f"Case falls into category '{label}' for {_humanize(f.name)}."
                for label, _ in f.prior.params
            }
            questions[f.name] = {
                "type": "choice",
                "instructions": desc,
                "criteria": criteria,
            }

    for m in program.moves:
        desc = m.description.strip() if m.description else f"Did {m.actor} execute {_humanize(m.name)}?"
        questions[f"move_{m.name}"] = {
            "type": "noul",
            "instructions": desc,
        }

    for sl in getattr(program, "sublemmas", []) or []:
        # Derived deterministic sublemmas (`expr:`) are computed from leaves, not extracted directly
        if sl.expr is not None:
            continue
        desc = (
            sl.description.strip()
            if sl.description
            else f"Did the court find that {_humanize(sl.name)} was satisfied?"
        )
        questions[f"sublemma_{sl.name}"] = {
            "type": "noul",
            "instructions": desc,
        }

    if program.domain and program.domain.outcomes:
        questions["outcome"] = {
            "type": "choice",
            "instructions": f"What was the court's disposition in this {program.domain.name} opinion?",
            "criteria": {
                o: f"Disposition is '{o}' ({_humanize(o)})."
                for o in program.domain.outcomes
            },
        }

    return questions
