from datetime import UTC, datetime

from app.confidence.models import ConfidenceResult
from app.config.settings import RiskSettings
from app.decision.record import DecisionRecord
from app.patterns.models import PatternMatch
from app.trade_planner.models import TradePlan


class TradePlanner:
    """Synthesizes a `DecisionRecord`'s price levels with pattern/confidence context
    into one final `TradePlan` -- an idea/plan only, never an order. No broker/order
    execution of any kind, same as `DecisionEngine`/`PositionSizer`.

    Deliberately doesn't recompute entry/stop/targets -- those come straight from the
    `DecisionRecord` (already gated by `DecisionEngine`'s price/confidence/regime
    checks). `TradePlanner`'s own job is narrower: express `target_2`'s reward
    multiple as `expected_r`, and compose a human-readable `rationale` from the
    `DecisionRecord`'s reasons/warnings, the `PatternMatch` (if one fired), and whether
    `RiskSettings` caps are configured -- never re-deriving what those upstream objects
    already explain.
    """

    def plan(
        self,
        decision: DecisionRecord,
        pattern_match: PatternMatch | None,
        confidence: ConfidenceResult,
        risk_settings: RiskSettings,
        *,
        now: datetime | None = None,
    ) -> TradePlan:
        """Compose `decision`/`pattern_match`/`confidence`/`risk_settings` into one
        `TradePlan`."""
        targets = decision.targets
        target_1 = targets[0].price if len(targets) > 0 else None
        target_2 = targets[1].price if len(targets) > 1 else None
        expected_r = (
            targets[1].reward_multiple
            if len(targets) > 1
            else (targets[0].reward_multiple if targets else None)
        )

        return TradePlan(
            symbol=decision.symbol,
            suggested_entry=decision.entry,
            suggested_stop=decision.stop,
            target_1=target_1,
            target_2=target_2,
            expected_r=expected_r,
            confidence=confidence.confidence,
            rationale=self._build_rationale(decision, pattern_match, risk_settings),
            timestamp=now or datetime.now(UTC),
        )

    @staticmethod
    def _build_rationale(
        decision: DecisionRecord,
        pattern_match: PatternMatch | None,
        risk_settings: RiskSettings,
    ) -> str:
        parts: list[str] = []
        if decision.reasons:
            parts.append("; ".join(decision.reasons))
        if pattern_match is not None:
            parts.append(
                f"Matches {pattern_match.pattern_name} pattern "
                f"(confidence {pattern_match.confidence:.0f})"
            )
        if decision.warnings:
            parts.append("Warnings: " + "; ".join(decision.warnings))
        if risk_settings.max_shares is not None or risk_settings.max_position_value is not None:
            parts.append(
                "Position sizing caps are configured -- see PositionSizer for the "
                "actual share count"
            )
        return " | ".join(parts) if parts else "No supporting reasons available."
