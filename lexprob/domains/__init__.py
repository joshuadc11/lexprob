"""Domain Pack plugin registry for lexprob."""

from __future__ import annotations

from typing import Dict, List

from lexprob.domains.appellate import AppellatePack
from lexprob.domains.base import (
    CaseRecord,
    DomainPack,
    _fit_beta_prior,
    fit_logistic_weights,
)
from lexprob.domains.civpro_12b6 import CivilPleadingPack
from lexprob.domains.contracts import ContractsPack
from lexprob.domains.torts import TortsPack

_REGISTRY: Dict[str, DomainPack] = {}


def register_domain_pack(pack: DomainPack) -> None:
    """Register a DomainPack plugin under its canonical lowercase name."""
    key = pack.name.strip().lower()
    if not key:
        raise ValueError("DomainPack.name must be a non-empty string")
    _REGISTRY[key] = pack


def get_domain_pack(name: str) -> DomainPack:
    """Look up a registered DomainPack by name (case-insensitive)."""
    key = name.strip().lower()
    if key not in _REGISTRY:
        available = ", ".join(sorted(_REGISTRY.keys()))
        raise ValueError(f"Unknown domain pack {name!r}. Available packs: {available}")
    return _REGISTRY[key]


def list_domain_packs() -> List[DomainPack]:
    """Return all registered DomainPacks in deterministic name order."""
    return [_REGISTRY[k] for k in sorted(_REGISTRY.keys())]


# Register built-in domain packs
register_domain_pack(AppellatePack())
register_domain_pack(CivilPleadingPack())
register_domain_pack(ContractsPack())
register_domain_pack(TortsPack())

__all__ = [
    "AppellatePack",
    "CaseRecord",
    "CivilPleadingPack",
    "ContractsPack",
    "TortsPack",
    "DomainPack",
    "_fit_beta_prior",
    "fit_logistic_weights",
    "get_domain_pack",
    "list_domain_packs",
    "register_domain_pack",
]
