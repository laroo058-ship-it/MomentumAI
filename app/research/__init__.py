"""Explainability and research outputs synthesized from the core engines, without
being part of them -- `app.confidence`/`app.decision`/`app.patterns` stay unchanged
(see `docs/CORE_SPEC.md`); this package only reads their already-computed results.

- `feature_attribution.py` -- `FeatureAttribution`: "why" a symbol scored the way it
  did, broken into named, individually explained features.
- `feature_vector.py` -- `FeatureVector`: the market state behind one decision, as a
  structured research dataset (not training data).
"""

from app.research.feature_attribution import (
    Feature,
    FeatureAttribution,
    FeatureContribution,
    build_feature_attribution,
)
from app.research.feature_vector import FeatureVector, build_feature_vector

__all__ = [
    "Feature",
    "FeatureAttribution",
    "FeatureContribution",
    "FeatureVector",
    "build_feature_attribution",
    "build_feature_vector",
]
