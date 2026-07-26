"""Placeholder for a possible future move of pattern detection into this package.

The real, working, tested implementation is `app.patterns.PatternEngine` (a plugin
registry of `PatternDetector`s) -- `app.scanner.pattern_engine.PatternTaggingStage` is
a thin adapter over it for the scanner pipeline's `ScanCandidate`/`PatternType`
contract, not a second implementation (see docs/ROADMAP.md's Pattern Subsystem
Consolidation section). This file would only matter if pattern detection ends up
consolidated into a single orchestration-layer class instead. Not moved here.
"""
