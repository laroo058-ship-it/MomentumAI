from datetime import date

from app.core.schemas.scanner import ScanCandidate
from app.providers.interfaces.float_data import FloatData
from app.scanner.stages import (
    FloatFilter,
    GapFilter,
    MarketCapFilter,
    MarketDataStage,
    NewsFilter,
    PriceFilter,
    RVOLFilter,
    UniverseBuilderStage,
)
from tests.conftest import make_bar, make_intraday_bar, make_news_item


def test_market_data_stage_attaches_bars(fake_market_data) -> None:
    bars = [make_bar("2026-07-22", open=10, high=11, low=9, close=10.5, volume=1000)]
    fake_market_data.bars_by_symbol["AAPL"] = bars
    stage = MarketDataStage(fake_market_data)

    result = stage.apply(["AAPL", "UNKNOWN"])

    assert [c.symbol for c in result] == ["AAPL", "UNKNOWN"]
    assert result[0].bars == bars
    assert result[1].bars == []


def test_market_data_stage_computes_vwap_from_regular_session_bars(fake_market_data) -> None:
    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-22T09:00:00", open=9, high=9.5, low=8.5, close=9.0, volume=100),
        make_intraday_bar(
            "2026-07-22T09:31:00", open=10, high=10.4, low=9.9, close=10.2, volume=200
        ),
        make_intraday_bar(
            "2026-07-22T09:32:00", open=10.2, high=10.6, low=10.1, close=10.4, volume=200
        ),
    ]
    stage = MarketDataStage(fake_market_data)

    result = stage.apply(["AAPL"])[0]

    # only the two >= 9:30 bars count; premarket bar is excluded from VWAP
    expected_vwap = (((10.4 + 9.9 + 10.2) / 3) * 200 + ((10.6 + 10.1 + 10.4) / 3) * 200) / 400
    assert result.vwap == expected_vwap


def test_market_data_stage_computes_premarket_high(fake_market_data) -> None:
    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-22T08:00:00", open=9, high=9.5, low=8.5, close=9.0, volume=100),
        make_intraday_bar(
            "2026-07-22T09:00:00", open=9.5, high=11.0, low=9.4, close=10.8, volume=150
        ),
        make_intraday_bar(
            "2026-07-22T09:31:00", open=10.8, high=12.0, low=10.7, close=11.5, volume=200
        ),
    ]
    stage = MarketDataStage(fake_market_data)

    result = stage.apply(["AAPL"])[0]

    assert result.premarket_high == 11.0


def test_market_data_stage_leaves_vwap_and_premarket_high_none_without_intraday_data(
    fake_market_data,
) -> None:
    stage = MarketDataStage(fake_market_data)

    result = stage.apply(["AAPL"])[0]

    assert result.vwap is None
    assert result.premarket_high is None


def test_universe_builder_drops_candidates_with_too_little_history() -> None:
    stage = UniverseBuilderStage(min_bars=2)
    one_bar = make_bar("2026-07-21", open=10, high=10, low=10, close=10, volume=1)
    enough = ScanCandidate(symbol="AAPL", bars=[one_bar, one_bar])
    not_enough = ScanCandidate(symbol="UNKNOWN", bars=[one_bar])

    result = stage.apply([enough, not_enough])

    assert [c.symbol for c in result] == ["AAPL"]


def test_price_filter_keeps_within_range() -> None:
    candidate = ScanCandidate(
        symbol="AAPL",
        bars=[make_bar("2026-07-22", open=10, high=11, low=9, close=10.5, volume=1000)],
    )
    stage = PriceFilter(min_price=5.0, max_price=20.0)

    result = stage.apply([candidate])

    assert len(result) == 1
    assert result[0].price == 10.5


def test_price_filter_excludes_out_of_range() -> None:
    candidate = ScanCandidate(
        symbol="AAPL",
        bars=[make_bar("2026-07-22", open=100, high=101, low=99, close=100.5, volume=1000)],
    )
    stage = PriceFilter(min_price=5.0, max_price=20.0)

    assert stage.apply([candidate]) == []


def test_gap_filter_keeps_large_gap() -> None:
    candidate = ScanCandidate(
        symbol="AAPL",
        bars=[
            make_bar("2026-07-21", open=10, high=10, low=10, close=10.0, volume=1000),
            make_bar("2026-07-22", open=10.5, high=11, low=10.4, close=10.8, volume=1000),
        ],
    )
    stage = GapFilter(min_gap_pct=2.0)

    result = stage.apply([candidate])

    assert len(result) == 1
    assert result[0].gap_pct == 5.0


def test_gap_filter_excludes_small_gap() -> None:
    candidate = ScanCandidate(
        symbol="AAPL",
        bars=[
            make_bar("2026-07-21", open=10, high=10, low=10, close=10.0, volume=1000),
            make_bar("2026-07-22", open=10.05, high=10.2, low=10.0, close=10.1, volume=1000),
        ],
    )
    stage = GapFilter(min_gap_pct=2.0)

    assert stage.apply([candidate]) == []


def test_rvol_filter_keeps_high_rvol() -> None:
    history = [
        make_bar(f"2026-06-{i:02d}", open=10, high=10, low=10, close=10, volume=1000)
        for i in range(1, 21)
    ]
    today = make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=3000)
    candidate = ScanCandidate(symbol="AAPL", bars=[*history, today])
    stage = RVOLFilter(min_rvol=1.5, lookback_days=20)

    result = stage.apply([candidate])

    assert len(result) == 1
    assert result[0].rvol == 3.0


def test_rvol_filter_excludes_low_rvol() -> None:
    history = [
        make_bar(f"2026-06-{i:02d}", open=10, high=10, low=10, close=10, volume=1000)
        for i in range(1, 21)
    ]
    today = make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=1000)
    candidate = ScanCandidate(symbol="AAPL", bars=[*history, today])
    stage = RVOLFilter(min_rvol=1.5, lookback_days=20)

    assert stage.apply([candidate]) == []


def test_float_filter_enriches_without_filtering_when_max_float_not_set(fake_float_data) -> None:
    fake_float_data.float_by_symbol["AAPL"] = FloatData(
        symbol="AAPL", shares_float=5_000_000, shares_outstanding=6_000_000, as_of=date(2026, 7, 22)
    )
    stage = FloatFilter(fake_float_data, max_float=None)

    result = stage.apply([ScanCandidate(symbol="AAPL")])

    assert len(result) == 1
    assert result[0].shares_float == 5_000_000
    assert result[0].shares_outstanding == 6_000_000


def test_float_filter_excludes_over_max_float(fake_float_data) -> None:
    fake_float_data.float_by_symbol["AAPL"] = FloatData(
        symbol="AAPL",
        shares_float=50_000_000,
        shares_outstanding=60_000_000,
        as_of=date(2026, 7, 22),
    )
    stage = FloatFilter(fake_float_data, max_float=10_000_000)

    assert stage.apply([ScanCandidate(symbol="AAPL")]) == []


def test_float_filter_keeps_under_max_float(fake_float_data) -> None:
    fake_float_data.float_by_symbol["AAPL"] = FloatData(
        symbol="AAPL", shares_float=5_000_000, shares_outstanding=6_000_000, as_of=date(2026, 7, 22)
    )
    stage = FloatFilter(fake_float_data, max_float=10_000_000)

    result = stage.apply([ScanCandidate(symbol="AAPL")])

    assert len(result) == 1
    assert result[0].shares_float == 5_000_000


def test_float_filter_passes_through_when_provider_not_implemented() -> None:
    from app.providers.implementations.null_float_data import NullFloatDataProvider

    stage = FloatFilter(NullFloatDataProvider(), max_float=10_000_000)
    candidates = [ScanCandidate(symbol="AAPL")]

    assert stage.apply(candidates) == candidates


def test_market_cap_filter_computes_from_price_and_shares_outstanding() -> None:
    stage = MarketCapFilter()
    candidate = ScanCandidate(symbol="AAPL", price=10.0, shares_outstanding=1_000_000)

    result = stage.apply([candidate])

    assert len(result) == 1
    assert result[0].market_cap == 10_000_000.0


def test_market_cap_filter_excludes_over_max_market_cap() -> None:
    stage = MarketCapFilter(max_market_cap=5_000_000.0)
    candidate = ScanCandidate(symbol="AAPL", price=10.0, shares_outstanding=1_000_000)

    assert stage.apply([candidate]) == []


def test_market_cap_filter_passes_through_when_inputs_missing() -> None:
    stage = MarketCapFilter(max_market_cap=5_000_000.0)
    candidate = ScanCandidate(symbol="AAPL")

    result = stage.apply([candidate])

    assert result == [candidate]
    assert result[0].market_cap is None


def test_news_filter_enriches_without_filtering_by_default(fake_news) -> None:
    fake_news.headlines_by_symbol["AAPL"] = [make_news_item("AAPL", title="FDA grants approval")]
    stage = NewsFilter(fake_news)

    result = stage.apply([ScanCandidate(symbol="AAPL")])

    assert len(result) == 1
    assert result[0].catalyst == "FDA"
    assert "has_recent_news" in result[0].matched_criteria


def test_news_filter_does_not_exclude_when_no_headlines_and_not_required(fake_news) -> None:
    stage = NewsFilter(fake_news, require_headline=False)

    result = stage.apply([ScanCandidate(symbol="AAPL")])

    assert len(result) == 1
    assert result[0].catalyst is None


def test_news_filter_excludes_symbols_without_headlines_when_required(fake_news) -> None:
    stage = NewsFilter(fake_news, require_headline=True)

    assert stage.apply([ScanCandidate(symbol="AAPL")]) == []


def test_news_filter_keeps_symbols_with_headlines_when_required(fake_news) -> None:
    fake_news.headlines_by_symbol["AAPL"] = [make_news_item("AAPL")]
    stage = NewsFilter(fake_news, require_headline=True)

    result = stage.apply([ScanCandidate(symbol="AAPL")])

    assert len(result) == 1
    assert "has_recent_news" in result[0].matched_criteria


def test_news_filter_passes_through_when_provider_not_implemented() -> None:
    from app.providers.implementations.null_news import NullNewsProvider

    stage = NewsFilter(NullNewsProvider(), require_headline=True)
    candidates = [ScanCandidate(symbol="AAPL")]

    assert stage.apply(candidates) == candidates


def test_news_filter_tags_unknown_catalyst_as_none(fake_news) -> None:
    fake_news.headlines_by_symbol["AAPL"] = [make_news_item("AAPL", title="Stock moves higher")]
    stage = NewsFilter(fake_news)

    result = stage.apply([ScanCandidate(symbol="AAPL")])

    assert result[0].catalyst is None
