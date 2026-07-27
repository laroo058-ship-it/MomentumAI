# Contributing to MomentumAI

This is MomentumAI's engineering handbook — how the codebase is set up,
what's expected of a change, and how work moves from a branch to a
release. It applies whether there's one developer or ten; the goal is that
nothing about "how we work" lives only in someone's head.

For *what the system does* (engines, CLI, architecture), see
[README.md](README.md). For *what's being built next*, see
[docs/ROADMAP.md](docs/ROADMAP.md) — every session starts there.

## Development Environment Setup

Requires Python 3.12 and [Poetry](https://python-poetry.org/).

```bash
git clone https://github.com/laroo058-ship-it/MomentumAI
cd MomentumAI
poetry install
poetry run pre-commit install    # one-time — installs the git commit hook
```

Verify the setup:

```bash
poetry run pytest                       # should be all green
poetry run ruff check .                 # should report no issues
poetry run ruff format --check .        # should report no issues
```

Authenticate to GitHub via the CLI rather than a stored password or a
manually copy-pasted token:

```bash
gh auth login
```

Choose **GitHub.com** → **HTTPS** → **Yes** (authenticate Git with your
GitHub credentials) → **Login with a web browser**. `gh` opens a one-time
device code in your browser to complete sign-in, then registers itself as
git's credential helper — nothing to copy/paste or store by hand. Verify:

```bash
gh auth status
```

No credentials are stored in this repo or in any file committed to it.

## Coding Standards

These aren't aspirational — they're what every engine in this codebase
(Scoring, Confidence, Decision, Position Sizing, Journal, ...) already
does, and new code is expected to match:

- **Everything typed, nothing is a raw `dict`.** Every input/output is a
  frozen Pydantic model (`app/core/schemas/`, or a domain package's own
  `models.py`). If you find yourself passing a `dict[str, Any]` between
  functions, that's a sign a typed model is missing.
- **Config-driven, nothing hardcoded.** Every threshold/weight/points value
  lives in `app/config/settings.py` (see `ScannerSettings`,
  `ConfidenceSettings`, `DecisionSettings`, `RiskSettings`, `RegimeSettings`)
  — never a bare literal buried in engine logic. Classes still keep
  constructor defaults that mirror the settings defaults, so they stay
  directly usable/testable standalone; the pipeline/CLI wiring is what
  resolves from `get_settings()`.
- **Explainable, not a black box.** Anything that awards points or makes a
  decision should say why — see `ConfidenceReason`, `DecisionRecord.reasons`/
  `.warnings`, `ScoreReason`. A number with no explanation attached is a
  design smell here.
- **Dependency direction flows one way.** `app.config` → `app.core` → domain
  packages → composition roots (`app.main`, `app.pipeline`). A domain
  package should not import a sibling unless the dependency is genuinely
  intentional (e.g. `DecisionEngine` consuming a `ConfidenceResult`), and
  never the reverse of the direction described in README's *Architecture*
  section. If you're not sure whether a new import is going the right way,
  check that section before adding it.
- **Docstrings and type hints on every public class/function.** Private
  (`_leading_underscore`) helpers are exempt from the docstring
  requirement, not from type hints. One line is usually enough — say what
  isn't obvious from the signature, not what the code already says.
- **No comments that restate the code.** Only add one when the *why* is
  non-obvious: a hidden constraint, a workaround, a subtle invariant. If
  removing a comment wouldn't confuse a future reader, don't write it.
- **No broker/order execution, ever.** This is a recurring, explicit
  constraint across every sprint so far — every "engine" here produces a
  plan/idea/record, never places or manages a real order. Don't add
  broker/execution code without an explicit decision to change that scope.
- **Ruff is the formatter and linter** (line length 100, rule set
  `E, F, I, UP, B, SIM` — see `pyproject.toml`). Run `poetry run ruff format .`
  before committing rather than hand-formatting; pre-commit also runs it
  automatically.

## Testing Requirements

- Every engine/schema/CLI command gets unit tests in `tests/` — one test
  file per module (`test_confidence_engine.py`, `test_decision_engine.py`,
  ...), matching the module it tests. `poetry run pytest` must be green
  before opening a PR.
- **Prefer typed fakes over mocks.** `tests/conftest.py` has
  `FakeMarketDataProvider`/`FakeFloatDataProvider`/`FakeNewsProvider` and
  `make_*` factory helpers for constructing typed fixtures
  (`make_scan_result`, `make_decision_record`, etc.) — reuse or extend
  these rather than mocking. A fake that returns wrong data still exercises
  the real code path; a mock can hide an integration bug entirely.
- Add a CLI smoke test to `tests/test_cli.py` if your change adds or
  changes a CLI command (see the existing `test_scan_command_*` tests for
  the pattern: monkeypatch the data provider, invoke via `CliRunner`, assert
  on stdout).
- Cover the edge cases your engine actually gates on — missing data,
  threshold boundaries (at/above/below), and the "nothing fired" case —
  not just the happy path.

## Branch Naming Conventions

| Branch | Purpose |
|---|---|
| `main` | Stable, released code only — every commit on `main` corresponds to a tagged release. |
| `develop` | Integration branch — feature work lands and gets tested together here before a release. |
| `feature/<short-name>` | One branch per feature/sprint item, branched from `develop` (e.g. `feature/pattern-engine`, `feature/replay`). |
| `release/<version>` | Optional stabilization branch cut from `develop` when preparing a release — final fixes only, no new features. |
| `hotfix/<short-name>` | Urgent fixes branched from `main`, merged back into both `main` and `develop`. |

```
feature/pattern-engine ──┐
feature/replay ──────────┼──▶ develop ──▶ (tests pass) ──▶ main ──▶ tag ──▶ GitHub Release
feature/dashboard ───────┘
```

```bash
# One-time: create develop from the current main
git checkout main && git pull
git checkout -b develop
git push -u origin develop

# Per feature
git checkout develop && git pull
git checkout -b feature/pattern-engine
# ... commit work ...
git push -u origin feature/pattern-engine
# open a PR: feature/pattern-engine -> develop

# Hotfix against an already-released main
git checkout main && git pull
git checkout -b hotfix/scan-crash
# ... commit fix ...
git push -u origin hotfix/scan-crash
# open a PR: hotfix/scan-crash -> main, then merge main back into develop
```

Use lowercase, hyphenated, short names after the prefix (`feature/replay`,
not `feature/Add_The_Replay_Engine_v2`).

## Commit Message Guidelines

Following the style already used throughout this repo's history:

- **Subject line**: imperative mood, no trailing period, ideally under ~70
  characters (`Add Sprint 3 Live Watchlist Engine and Sprint 4 engines`,
  not `Added stuff for watchlist and other things.`).
- **Blank line**, then a **body** explaining *why*, not a restatement of the
  diff — what problem this solves, what tradeoff was made, what it replaces.
  Prose or a short bullet list, whichever fits. Reference the roadmap
  sprint/PR if this maps to one (e.g. "Sprint 4 PR #2").
- If AI-assisted, end with a trailer:
  ```
  Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>
  ```
- Prefer one focused commit per logical change over one giant commit or
  many tiny ones. Squash exploratory/fixup commits before merging a PR if
  they don't add historical value.
- Never rewrite history that's already been pushed and might be in someone
  else's local branch (no force-push over shared history without explicit
  agreement).

## Pull Request Checklist

Mirrors `.github/pull_request_template.md`, which auto-populates every PR:

- [ ] `poetry run pytest` passes locally
- [ ] `poetry run ruff check .` and `poetry run ruff format --check .` pass locally
- [ ] New/changed public functions and classes have docstrings and type hints
- [ ] Any new threshold/weight is config-driven (`app/config/settings.py`), not hardcoded
- [ ] `docs/ROADMAP.md` and/or `README.md` updated if this changes documented behavior
- [ ] No broker/live-order integration introduced
- [ ] PR targets `develop`, not `main` (unless it's a `hotfix/*` against a released `main`)

CI (`tests.yml` + `lint.yml`, see README's *CI* section) must pass before
merging regardless of the checklist above — the checklist covers what CI
can't check (docstrings' *content*, whether a threshold is genuinely
config-driven vs. just moved into a settings file, roadmap accuracy).

## Release Process

```
feature/* -> develop -> (CI: tests + lint) -> PR -> main -> tag vX.Y.Z -> GitHub Release
```

1. Feature branches merge into `develop` via PR; CI (Tests + Lint) must pass.
2. Once `develop` is stable and everything intended for the release has
   landed, open a PR from `develop` into `main`.
3. Merge to `main` only after CI passes on that PR too.
4. Tag the merge commit on `main` with a semantic version (below) and push
   the tag.
5. Create a GitHub Release from that tag, summarizing what changed — the
   per-sprint sections in `docs/ROADMAP.md` are a good source.

### Versioning

Semantic versioning, `vMAJOR.MINOR.PATCH`:

- **MAJOR** — breaking changes to typed schemas, CLI flags, or config keys.
- **MINOR** — new engines/CLI commands/backward-compatible features (most
  sprint deliveries land here — e.g. `v0.4.0` for the Confidence/Decision/
  Position Sizing/Trade Journal engines).
- **PATCH** — bug fixes, docs, housekeeping with no behavior change (e.g.
  `v0.5.0-foundation`'s dependency-audit cleanup).

Pre-1.0 (current state), a MINOR bump per sprint is the norm; `v1.0.0` is
reserved for once the full scanner → decision → journal pipeline is
considered stable enough for real (still paper-only) use.

## Engineering Review

Every sprint's narrative section in `docs/ROADMAP.md` ends with an
**Engineering Review** subsection before that sprint is considered done —
not a summary of *what* was built (the rest of the section already covers
that), but a record of *why*, answering five fixed questions:

1. **What architectural decisions were made?** — new packages, dependency
   direction choices, where something was deliberately kept a leaf vs.
   allowed to depend on something else.
2. **What tradeoffs were accepted?** — the alternative not taken, and why
   the chosen option won (e.g. "independent detector logic over reusing
   the scanner's, to avoid extending an existing layering wart").
3. **What technical debt remains?** — named specifically enough that a
   future reader (including a future you) can act on it, not "some things
   could be improved."
4. **What assumptions were introduced?** — anything taken as given without
   being verified (a threshold guessed rather than tuned, a data shape
   assumed rather than confirmed against a real provider).
5. **What should be validated before the next sprint?** — concrete,
   checkable items, not vague caution.

This exists because "why did we do it this way" is exactly the context
that evaporates first once a sprint is behind you — a running engineering
log makes decisions legible months later without having to reconstruct the
reasoning from the diff. Write it at the point the sprint's work is
otherwise complete (tests passing, docs updated), covering that sprint
specifically — it's a log entry, not a retrospective essay, and it should
stay honest about debt/assumptions rather than reading as a sales pitch for
the sprint's own work.
