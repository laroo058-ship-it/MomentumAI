"""Research Profiles: named bundles of scanner-universe overrides for re-running the
same deterministic pipeline under a different research hypothesis (e.g. "what if we'd
screened for a much bigger gap and a much smaller float?").

Exists to support historical validation, replay, parameter tuning, and
experimentation -- **not** to recommend a trading style. `aggressive`/`conservative`
name how loose or strict a hypothesis' screening criteria are, not an endorsement of
either as a real trading approach. Nothing downstream of `apply_profile()` (the
scanner stages, `PatternEngine`, any detector) knows a profile concept exists at all --
a profile resolves into an ordinary `ScannerSettings` before anything is constructed,
so the same deterministic, replay-compatible engines run under any profile completely
unmodified. See `docs/CORE_SPEC.md`'s Configuration Philosophy section.
"""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from app.config.settings import ScannerSettings

DEFAULT_PROFILES_PATH = Path(__file__).parent / "research_profiles.yaml"


class ResearchProfile(BaseModel):
    """A named research hypothesis -- only configurable parameters, never trading
    logic. Every field is optional; an unset field falls through to whatever
    `ScannerSettings` already has (see `apply_profile()`), so a profile only needs to
    specify what it actually changes. Field names match `ScannerSettings` exactly, by
    design, so applying a profile is a plain `model_copy(update=...)`.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    description: str = ""
    price_min: float | None = None
    price_max: float | None = None
    gap_min_pct: float | None = None
    rvol_min: float | None = None
    float_max: int | None = None


DEFAULT_PROFILE = ResearchProfile(
    name="default",
    description="No overrides -- preserves ScannerSettings' own configured behavior unchanged.",
)


def apply_profile(scanner_settings: ScannerSettings, profile: ResearchProfile) -> ScannerSettings:
    """Resolve `profile`'s overrides onto `scanner_settings`, returning a new
    `ScannerSettings` -- never mutates the input, and only overrides fields `profile`
    actually sets (non-`None`). The `default` profile changes nothing."""
    overrides = {
        field: value
        for field, value in profile.model_dump(exclude={"name", "description"}).items()
        if value is not None
    }
    return scanner_settings.model_copy(update=overrides)


class ResearchProfileRegistry:
    """Holds the set of named `ResearchProfile`s available at runtime.

    Mirrors `app.patterns.PatternRegistry`'s exact convention
    (`register`/`unregister`/`get`/`all`) -- profiles are loaded through registration,
    not hardcoded conditionals.
    """

    def __init__(self) -> None:
        self._profiles: dict[str, ResearchProfile] = {}

    def register(self, profile: ResearchProfile) -> None:
        """Register `profile` under its `name`, replacing any prior profile with
        that name."""
        self._profiles[profile.name] = profile

    def unregister(self, name: str) -> None:
        """Remove the profile registered as `name`, if any (no-op otherwise)."""
        self._profiles.pop(name, None)

    def get(self, name: str) -> ResearchProfile | None:
        """Return the profile registered as `name`, or `None` if there isn't one."""
        return self._profiles.get(name)

    def all(self) -> list[ResearchProfile]:
        """Every registered profile, in registration order."""
        return list(self._profiles.values())


def load_profiles_from_yaml(path: Path) -> list[ResearchProfile]:
    """Parse a YAML file of named profiles (see `app/config/research_profiles.yaml`
    for the shape) into a list of `ResearchProfile`. Returns `[]` if `path` doesn't
    exist -- YAML profiles are optional, never required for the system to run (see
    `build_profile_registry()`'s built-in `default` profile)."""
    if not path.exists():
        return []
    raw = yaml.safe_load(path.read_text()) or {}
    profiles_section = raw.get("profiles", {})
    return [ResearchProfile(name=name, **fields) for name, fields in profiles_section.items()]


def build_profile_registry(path: Path | None = None) -> ResearchProfileRegistry:
    """Build a `ResearchProfileRegistry` seeded with the built-in `default` profile
    plus whatever's defined in the YAML file at `path` (defaults to
    `app/config/research_profiles.yaml`). A YAML-defined profile named `default`
    replaces the built-in one; every other name is additive."""
    registry = ResearchProfileRegistry()
    registry.register(DEFAULT_PROFILE)
    for profile in load_profiles_from_yaml(path if path is not None else DEFAULT_PROFILES_PATH):
        registry.register(profile)
    return registry
