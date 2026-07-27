"""Home for a unified orchestration layer -- one `*_engine.py` per engine,
instead of engine classes colocated with their domain package.

Every file here is still a placeholder: the real, working, tested implementations
remain where they are today -- `app/regime/engine.py` (`MarketRegimeEngine`),
`app/scanner/scoring.py` (`ScoringEngine`), and `app.patterns.PatternEngine` (chart
patterns -- `app/scanner/pattern_engine.py::PatternTaggingStage` is a thin adapter over
it for the scanner pipeline, not a second implementation; see docs/ROADMAP.md's
Pattern Subsystem Consolidation section). `scanner_engine.py` and `risk_engine.py` are
net-new -- today's scanner is composed via `app/scanner/pipeline.py::build_scan_stages()`
rather than a single class, and risk management has no implementation yet (see
Sprint 7 in the roadmap).

`confidence_engine.py` used to be the one real inhabitant -- its `ConfidenceEngine`
(a geometric mean of five 0-100 factors, no per-point explanation) was replaced by the
explainable `app.confidence.ConfidenceEngine` (every awarded point is a
`ConfidenceReason`, every caution a warning). See *Confidence Engine* in the roadmap.
"""

__all__: list[str] = []
