"""Extensible ECG pattern registry designed to scale cleanly to ~40 patterns."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from cardiotrace.core.models import PatternMetadata, SimulationConfig


@dataclass(frozen=True)
class RegisteredPattern:
    """Declarative bundle linking pattern metadata with its default config factory."""

    metadata: PatternMetadata
    default_config_factory: Callable[[], SimulationConfig]


class PatternRegistry:
    """Central registry decoupling clinical pattern definitions from the core synthesis engine."""

    def __init__(self) -> None:
        self._patterns: dict[str, RegisteredPattern] = {}

    def register(
        self,
        metadata: PatternMetadata,
        default_config_factory: Callable[[], SimulationConfig],
    ) -> None:
        pid = metadata.pattern_id
        if pid in self._patterns:
            raise ValueError(f"Pattern '{pid}' is already registered.")
        self._patterns[pid] = RegisteredPattern(
            metadata=metadata,
            default_config_factory=default_config_factory,
        )

    def list_ids(self) -> list[str]:
        return list(self._patterns.keys())

    def list_metadata(self) -> list[PatternMetadata]:
        return [entry.metadata for entry in self._patterns.values()]

    def get(self, pattern_id: str) -> RegisteredPattern:
        if pattern_id not in self._patterns:
            known = ", ".join(self._patterns.keys())
            raise KeyError(f"Unknown pattern_id {pattern_id!r}. Available patterns: {known}")
        return self._patterns[pattern_id]

    def build_config(self, pattern_id: str, **overrides: object) -> SimulationConfig:
        """Instantiate a validated SimulationConfig from a preset with optional overrides."""
        entry = self.get(pattern_id)
        base = entry.default_config_factory()
        if not overrides:
            return base
        data = base.model_dump()
        adv_overrides = overrides.pop("advanced", None)
        data.update(overrides)
        if isinstance(adv_overrides, dict):
            data["advanced"].update(adv_overrides)
        return SimulationConfig.model_validate(data)


default_registry = PatternRegistry()
