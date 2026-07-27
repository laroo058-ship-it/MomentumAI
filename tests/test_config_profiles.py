from app.config.profiles import (
    DEFAULT_PROFILE,
    ResearchProfile,
    ResearchProfileRegistry,
    apply_profile,
    build_profile_registry,
    load_profiles_from_yaml,
)
from app.config.settings import ScannerSettings


def test_default_profile_has_no_overrides() -> None:
    assert DEFAULT_PROFILE.name == "default"
    assert DEFAULT_PROFILE.price_min is None
    assert DEFAULT_PROFILE.price_max is None
    assert DEFAULT_PROFILE.gap_min_pct is None
    assert DEFAULT_PROFILE.rvol_min is None
    assert DEFAULT_PROFILE.float_max is None


def test_apply_profile_with_no_overrides_preserves_settings() -> None:
    base = ScannerSettings()
    resolved = apply_profile(base, DEFAULT_PROFILE)
    assert resolved == base


def test_apply_profile_only_overrides_set_fields() -> None:
    base = ScannerSettings(price_min=1.0, price_max=20.0, gap_min_pct=2.0)
    profile = ResearchProfile(name="test", gap_min_pct=20.0)

    resolved = apply_profile(base, profile)

    assert resolved.gap_min_pct == 20.0
    assert resolved.price_min == 1.0  # untouched
    assert resolved.price_max == 20.0  # untouched


def test_apply_profile_does_not_mutate_the_input() -> None:
    base = ScannerSettings(gap_min_pct=2.0)
    apply_profile(base, ResearchProfile(name="test", gap_min_pct=20.0))
    assert base.gap_min_pct == 2.0


def test_apply_profile_matches_the_worked_example_thresholds() -> None:
    base = ScannerSettings()
    aggressive = ResearchProfile(
        name="aggressive", gap_min_pct=20.0, rvol_min=5.0, float_max=30_000_000
    )

    resolved = apply_profile(base, aggressive)

    assert resolved.gap_min_pct == 20.0
    assert resolved.rvol_min == 5.0
    assert resolved.float_max == 30_000_000


def test_registry_register_and_get() -> None:
    registry = ResearchProfileRegistry()
    profile = ResearchProfile(name="aggressive", gap_min_pct=20.0)
    registry.register(profile)

    assert registry.get("aggressive") is profile


def test_registry_get_returns_none_for_unregistered_name() -> None:
    registry = ResearchProfileRegistry()
    assert registry.get("nope") is None


def test_registry_register_replaces_existing_profile_with_same_name() -> None:
    registry = ResearchProfileRegistry()
    first = ResearchProfile(name="aggressive", gap_min_pct=10.0)
    second = ResearchProfile(name="aggressive", gap_min_pct=20.0)
    registry.register(first)
    registry.register(second)

    assert registry.get("aggressive") is second
    assert len(registry.all()) == 1


def test_registry_unregister_removes_a_profile() -> None:
    registry = ResearchProfileRegistry()
    registry.register(ResearchProfile(name="aggressive"))
    registry.unregister("aggressive")

    assert registry.get("aggressive") is None
    assert registry.all() == []


def test_registry_unregister_unknown_name_is_a_no_op() -> None:
    registry = ResearchProfileRegistry()
    registry.unregister("nope")  # should not raise


def test_registry_all_returns_every_registered_profile_in_order() -> None:
    registry = ResearchProfileRegistry()
    registry.register(ResearchProfile(name="a"))
    registry.register(ResearchProfile(name="b"))

    assert [p.name for p in registry.all()] == ["a", "b"]


def test_load_profiles_from_yaml_returns_empty_list_when_file_missing(tmp_path) -> None:
    assert load_profiles_from_yaml(tmp_path / "does-not-exist.yaml") == []


def test_load_profiles_from_yaml_parses_named_profiles(tmp_path) -> None:
    path = tmp_path / "profiles.yaml"
    path.write_text(
        """
profiles:
  aggressive:
    description: A loose hypothesis.
    gap_min_pct: 20.0
    rvol_min: 5.0
    float_max: 30000000
  small_cap:
    price_max: 20.0
"""
    )

    profiles = load_profiles_from_yaml(path)
    by_name = {p.name: p for p in profiles}

    assert set(by_name) == {"aggressive", "small_cap"}
    assert by_name["aggressive"].gap_min_pct == 20.0
    assert by_name["aggressive"].description == "A loose hypothesis."
    assert by_name["small_cap"].price_max == 20.0
    assert by_name["small_cap"].gap_min_pct is None


def test_build_profile_registry_always_includes_default_even_without_a_yaml_file(
    tmp_path,
) -> None:
    registry = build_profile_registry(tmp_path / "does-not-exist.yaml")
    assert registry.get("default") is not None
    assert registry.get("default") == DEFAULT_PROFILE


def test_build_profile_registry_loads_the_shipped_yaml_by_default() -> None:
    registry = build_profile_registry()
    names = {p.name for p in registry.all()}
    assert names == {
        "default",
        "aggressive",
        "conservative",
        "small_cap",
        "large_cap",
        "gap20_rvol5",
        "gap30_rvol8",
        "float10m",
        "float20m",
    }


def test_shipped_named_experiment_profiles_isolate_their_own_variables() -> None:
    registry = build_profile_registry()
    base = ScannerSettings()

    gap20_rvol5 = apply_profile(base, registry.get("gap20_rvol5"))
    assert gap20_rvol5.gap_min_pct == 20.0
    assert gap20_rvol5.rvol_min == 5.0
    assert gap20_rvol5.float_max == base.float_max  # untouched

    float10m = apply_profile(base, registry.get("float10m"))
    assert float10m.float_max == 10_000_000
    assert float10m.gap_min_pct == base.gap_min_pct  # untouched


def test_build_profile_registry_lets_yaml_override_the_default_profile(tmp_path) -> None:
    path = tmp_path / "profiles.yaml"
    path.write_text(
        """
profiles:
  default:
    description: A custom default.
    gap_min_pct: 5.0
"""
    )

    registry = build_profile_registry(path)

    assert registry.get("default").description == "A custom default."
    assert registry.get("default").gap_min_pct == 5.0
