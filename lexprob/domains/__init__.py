"""Domain Pack plugin registry with automatic module discovery for lexprob."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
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


def discover_domain_packs() -> List[DomainPack]:
    """Auto-discover and register every concrete DomainPack subclass under `lexprob.domains`."""
    discovered: List[DomainPack] = []
    for module_info in pkgutil.iter_modules(__path__):
        mod_name = module_info.name
        if mod_name.startswith("_") or mod_name == "base":
            continue
        mod = importlib.import_module(f"{__name__}.{mod_name}")
        for _, obj in inspect.getmembers(mod, inspect.isclass):
            if (
                issubclass(obj, DomainPack)
                and obj is not DomainPack
                and not inspect.isabstract(obj)
                and obj.__module__ == mod.__name__
            ):
                pack = obj()
                register_domain_pack(pack)
                discovered.append(pack)
    return discovered


# Auto-discover all domain packs on import (no manual registration needed for new packs!)
discover_domain_packs()

__all__ = [
    "AppellatePack",
    "CaseRecord",
    "CivilPleadingPack",
    "ContractsPack",
    "DomainPack",
    "TortsPack",
    "_fit_beta_prior",
    "discover_domain_packs",
    "fit_logistic_weights",
    "get_domain_pack",
    "list_domain_packs",
    "register_domain_pack",
]
