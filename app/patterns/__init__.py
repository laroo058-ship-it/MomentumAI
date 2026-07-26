"""A plugin architecture for chart-pattern detection -- `PatternEngine` evaluates
whatever's registered in a `PatternRegistry`, and adding a new pattern means adding a
new `PatternDetector` and registering it (see `registry.build_pattern_registry()`),
never touching the engine itself.

Delivered in Sprint 5 ("Research Engine Foundation"); consolidated with the scanner's
own pattern tagging in a follow-on architecture-refinement round (see docs/ROADMAP.md's
Pattern Subsystem Consolidation section) so this is now the **single** pattern
implementation in the codebase -- `app.scanner.pattern_engine.PatternTaggingStage` is a
thin adapter that delegates here, translating between `ScanCandidate`/`PatternType`
(the scanner pipeline's typed contract) and `PatternContext`/`PatternMatch` (this
package's), not a second independent implementation. `app.patterns` still depends only
on `app.core`/`app.config`, never `app.scanner` -- the adapter lives on the scanner
side of that boundary, keeping this package a leaf.

Full pattern library (11 detectors, each an intentionally simple v1 heuristic -- see
each detector's own docstring, not tuned/backtested trading rules):
`NewHighDetector`, `HigherHighsHigherLowsDetector`, `RangeBreakoutDetector`,
`BullFlagDetector` (these four are also what `PatternTaggingStage` surfaces through
`ScanCandidate.patterns`, since they're the ones with a `PatternType` equivalent),
plus `OpeningRangeBreakoutDetector`, `VwapBounceDetector`, `GapAndGoDetector`,
`EmaPullbackDetector`, `HighTightFlagDetector`, `FlatTopBreakoutDetector`,
`AbcdDetector` (research-only for now -- no `PatternType` equivalent, and several need
`indicators`/`intraday_bars` the scanner pipeline doesn't build).
"""

from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.engine import PatternEngine
from app.patterns.models import PatternMatch
from app.patterns.registry import PatternRegistry, build_pattern_registry

__all__ = [
    "PatternContext",
    "PatternDetector",
    "PatternEngine",
    "PatternMatch",
    "PatternRegistry",
    "build_pattern_registry",
]
