from datetime import date, datetime

import pytest

from app.confidence.models import ConfidenceGrade, ConfidenceReason, ConfidenceResult
from app.config.profiles import DEFAULT_PROFILE, ResearchProfile
from app.config.settings import RiskSettings
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.market_data import IntradayBar, PriceBar
from app.core.schemas.news import NewsItem
from app.core.schemas.regime import RegimeType
from app.core.schemas.scanner import PatternType, ScanResult
from app.core.schemas.strategy import StrategyMatch
from app.decision.models import Target
from app.decision.record import DecisionRecord
from app.patterns.models import PatternMatch
from app.providers.interfaces.float_data import FloatData, FloatDataProvider
from app.providers.interfaces.market_data import MarketDataProvider
from app.providers.interfaces.news import NewsProvider


class FakeMarketDataProvider(MarketDataProvider):
    """Returns canned daily/intraday bar series per symbol, set up by the test."""

    def __init__(self) -> None:
        self.bars_by_symbol: dict[str, list[PriceBar]] = {}
        self.intraday_bars_by_symbol: dict[str, list[IntradayBar]] = {}

    def get_price_history(
        self, symbol: str, *, period: str = "6mo", interval: str = "1d"
    ) -> list[PriceBar]:
        return self.bars_by_symbol.get(symbol, [])

    def get_intraday_bars(
        self, symbol: str, *, interval: str = "1m", include_premarket: bool = True
    ) -> list[IntradayBar]:
        return self.intraday_bars_by_symbol.get(symbol, [])


class FakeFloatDataProvider(FloatDataProvider):
    """Returns canned float data per symbol, set up by the test.

    Raises `NotImplementedError` for unconfigured symbols (like `NullFloatDataProvider`
    would for everything), so stages exercise the same pass-through-unfiltered path.
    """

    def __init__(self) -> None:
        self.float_by_symbol: dict[str, FloatData] = {}

    def get_float(self, symbol: str) -> FloatData:
        if symbol not in self.float_by_symbol:
            raise NotImplementedError(f"No fake float data configured for {symbol}")
        return self.float_by_symbol[symbol]


class FakeNewsProvider(NewsProvider):
    """Returns canned headlines per symbol, set up by the test."""

    def __init__(self) -> None:
        self.headlines_by_symbol: dict[str, list[NewsItem]] = {}

    def get_recent_headlines(self, symbol: str, *, limit: int = 10) -> list[NewsItem]:
        return self.headlines_by_symbol.get(symbol, [])[:limit]


def make_bar(
    day: str, *, open: float, high: float, low: float, close: float, volume: int
) -> PriceBar:
    return PriceBar(
        date=date.fromisoformat(day), open=open, high=high, low=low, close=close, volume=volume
    )


def make_intraday_bar(
    timestamp: str, *, open: float, high: float, low: float, close: float, volume: int
) -> IntradayBar:
    return IntradayBar(
        timestamp=datetime.fromisoformat(timestamp),
        open=open,
        high=high,
        low=low,
        close=close,
        volume=volume,
    )


def make_news_item(symbol: str, *, title: str = "headline") -> NewsItem:
    return NewsItem(
        title=title,
        url=f"https://example.com/{symbol}",
        source="test",
        published_at=datetime(2026, 7, 23, 9, 0),
    )


def make_scan_result(
    symbol: str = "AAPL",
    *,
    price: float | None = 10.0,
    gap_pct: float | None = None,
    rvol: float | None = None,
    shares_float: int | None = None,
    market_cap: float | None = None,
    catalyst: str | None = None,
    vwap: float | None = None,
    above_vwap: bool | None = None,
    ema9: float | None = None,
    ema20: float | None = None,
    atr: float | None = None,
    matched_criteria: list[str] | None = None,
    patterns: list[PatternType] | None = None,
    score: float = 0.0,
    scanned_at: datetime | None = None,
) -> ScanResult:
    return ScanResult(
        symbol=symbol,
        price=price,
        gap_pct=gap_pct,
        rvol=rvol,
        shares_float=shares_float,
        market_cap=market_cap,
        catalyst=catalyst,
        vwap=vwap,
        above_vwap=above_vwap,
        ema9=ema9,
        ema20=ema20,
        atr=atr,
        matched_criteria=matched_criteria or [],
        patterns=patterns or [],
        score=score,
        scanned_at=scanned_at or datetime(2026, 7, 23, 10, 0),
    )


def make_indicator_snapshot(
    symbol: str = "AAPL",
    *,
    ema9: float | None = None,
    ema20: float | None = None,
    atr: float | None = None,
    vwap: float | None = None,
    rvol: float | None = None,
    timestamp: datetime | None = None,
) -> IndicatorSnapshot:
    return IndicatorSnapshot(
        symbol=symbol,
        ema9=ema9,
        ema20=ema20,
        atr=atr,
        vwap=vwap,
        rvol=rvol,
        timestamp=timestamp or datetime(2026, 7, 23, 10, 0),
    )


def make_strategy_match(
    symbol: str = "AAPL",
    *,
    strategy_name: str = "MomentumWindowStrategy",
    matched: bool = True,
    win_rate: float | None = None,
    timestamp: datetime | None = None,
) -> StrategyMatch:
    return StrategyMatch(
        symbol=symbol,
        strategy_name=strategy_name,
        matched=matched,
        win_rate=win_rate,
        timestamp=timestamp or datetime(2026, 7, 23, 10, 0),
    )


def make_confidence_result(
    symbol: str = "AAPL",
    *,
    score: float = 80.0,
    confidence: float = 80.0,
    grade: ConfidenceGrade = ConfidenceGrade.B,
    reasons: list[ConfidenceReason] | None = None,
    warnings: list[str] | None = None,
    timestamp: datetime | None = None,
) -> ConfidenceResult:
    return ConfidenceResult(
        symbol=symbol,
        score=score,
        confidence=confidence,
        grade=grade,
        reasons=reasons or [],
        warnings=warnings or [],
        timestamp=timestamp or datetime(2026, 7, 23, 10, 0),
    )


def make_decision_record(
    symbol: str = "AAPL",
    *,
    strategy: str = "MomentumWindowStrategy",
    confidence: float = 80.0,
    market_regime: RegimeType = RegimeType.BULL,
    entry: float | None = 10.0,
    stop: float | None = 9.7,
    targets: list[Target] | None = None,
    reasons: list[str] | None = None,
    warnings: list[str] | None = None,
    timestamp: datetime | None = None,
) -> DecisionRecord:
    return DecisionRecord(
        symbol=symbol,
        strategy=strategy,
        confidence=confidence,
        market_regime=market_regime,
        entry=entry,
        stop=stop,
        targets=targets or [],
        reasons=reasons or [],
        warnings=warnings or [],
        timestamp=timestamp or datetime(2026, 7, 23, 10, 0),
    )


def make_pattern_match(
    symbol: str = "AAPL",
    *,
    pattern_name: str = "gap_and_go",
    confidence: float = 80.0,
    reasons: list[str] | None = None,
    warnings: list[str] | None = None,
    timestamp: datetime | None = None,
) -> PatternMatch:
    return PatternMatch(
        symbol=symbol,
        pattern_name=pattern_name,
        confidence=confidence,
        reasons=reasons or [],
        warnings=warnings or [],
        timestamp=timestamp or datetime(2026, 7, 23, 10, 0),
    )


def make_strategy_context(
    *,
    decision: DecisionRecord | None = None,
    pattern_matches: list[PatternMatch] | None = None,
    confidence: ConfidenceResult | None = None,
    market_regime: RegimeType = RegimeType.BULL,
    research_profile: ResearchProfile = DEFAULT_PROFILE,
    risk_settings: RiskSettings | None = None,
    timestamp: datetime | None = None,
):
    from app.strategy.context import StrategyContext

    return StrategyContext(
        decision=decision or make_decision_record(market_regime=market_regime),
        pattern_matches=pattern_matches or [],
        confidence=confidence or make_confidence_result(),
        market_regime=market_regime,
        research_profile=research_profile,
        risk_settings=risk_settings or RiskSettings(),
        timestamp=timestamp or datetime(2026, 7, 23, 10, 0),
    )


@pytest.fixture
def fake_market_data() -> FakeMarketDataProvider:
    return FakeMarketDataProvider()


@pytest.fixture
def fake_float_data() -> FakeFloatDataProvider:
    return FakeFloatDataProvider()


@pytest.fixture
def fake_news() -> FakeNewsProvider:
    return FakeNewsProvider()
