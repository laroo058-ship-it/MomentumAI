## Summary

<!-- What changed, and why. Link the roadmap sprint/PR this maps to, if any
     (see docs/ROADMAP.md). -->

## Type of change

- [ ] New feature (engine, CLI command, schema)
- [ ] Bug fix
- [ ] Refactor / housekeeping (no behavior change)
- [ ] Documentation only

## Checklist

- [ ] `poetry run pytest` passes locally
- [ ] `poetry run ruff check .` and `poetry run ruff format --check .` pass locally
- [ ] New/changed public functions and classes have docstrings and type hints
- [ ] Any new threshold/weight is config-driven (`app/config/settings.py`), not hardcoded
- [ ] `docs/ROADMAP.md` and/or `README.md` updated if this changes documented behavior
- [ ] No broker/live-order integration introduced

## Target branch

<!-- Feature branches target `develop`, not `main` (see README's Branch Strategy).
     `main` only receives merges from `develop` via a release. -->
