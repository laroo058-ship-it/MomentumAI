"""Future home for one detector per chart pattern, instead of one pattern_engine.py.

Maps to Sprint 6 (Pattern Recognition) in docs/ROADMAP.md -- not yet scoped
or implemented. `app/scanner/pattern_engine.py` remains the real, working,
tested Pattern Engine (NEW_HIGH, HIGHER_HIGHS_HIGHER_LOWS, RANGE_BREAKOUT,
BULL_FLAG) wired into the live pipeline; nothing here is used yet.
`bull_flag.py`, `orb.py`, `vwap_bounce.py`, `flat_top.py`, `pullback.py`,
and `gap_go.py` are placeholders reserving the package's intended shape --
one independently testable detector per file.
"""
