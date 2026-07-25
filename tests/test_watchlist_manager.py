from datetime import datetime

from app.config.settings import ScannerSettings
from app.core.schemas.session import MarketSession
from app.strategy.base import Strategy
from app.watchlist.alerts import AlertEngine, ScoreThresholdRule
from app.watchlist.history import WatchlistHistory
from app.watchlist.manager import WatchlistManager, build_watchlist_manager
from tests.conftest import make_bar, make_intraday_bar


class _AlwaysTradeStrategy(Strategy):
    def can_trade(self, session: MarketSession) -> bool:
        return True


class _NeverTradeStrategy(Strategy):
    def can_trade(self, session: MarketSession) -> bool:
        return False


def _seed_uptrend(fake_market_data, symbol: str) -> None:
    bars = [
        make_bar(
            f"2026-06-{i:02d}",
            open=10 + i * 0.1,
            high=10 + i * 0.1,
            low=10 + i * 0.1,
            close=10 + i * 0.5,
            volume=1000,
        )
        for i in range(1, 25)
    ]
    fake_market_data.bars_by_symbol[symbol] = bars
    fake_market_data.intraday_bars_by_symbol[symbol] = [
        make_intraday_bar(
            "2026-07-23T09:30:00",
            open=bars[-1].close,
            high=bars[-1].close + 1,
            low=bars[-1].close,
            close=bars[-1].close + 0.5,
            volume=500,
        ),
    ]


def test_add_and_remove_symbol(fake_market_data) -> None:
    manager = WatchlistManager(fake_market_data)

    manager.add_symbol("aapl")
    manager.add_symbol("TSLA")
    assert manager.symbols == ["AAPL", "TSLA"]

    manager.remove_symbol("aapl")
    assert manager.symbols == ["TSLA"]


def test_refresh_builds_entry_with_quote_and_indicators(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    manager = WatchlistManager(fake_market_data)
    manager.add_symbol("AAPL")

    entries = manager.refresh(now=datetime(2026, 7, 23, 10, 0))

    assert len(entries) == 1
    entry = entries[0]
    assert entry.symbol == "AAPL"
    assert entry.quote.price == fake_market_data.intraday_bars_by_symbol["AAPL"][-1].close
    assert entry.indicators.ema9 is not None
    assert entry.indicators.ema20 is not None
    assert entry.score > 0
    assert entry.reasons
    assert entry.timestamp == datetime(2026, 7, 23, 10, 0)


def test_refresh_leaves_can_trade_none_without_strategy(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    manager = WatchlistManager(fake_market_data)
    manager.add_symbol("AAPL")

    entries = manager.refresh(now=datetime(2026, 7, 23, 10, 0))

    assert entries[0].can_trade is None


def test_refresh_sets_can_trade_from_configured_strategy(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    manager = WatchlistManager(fake_market_data, strategy=_AlwaysTradeStrategy())
    manager.add_symbol("AAPL")

    entries = manager.refresh(now=datetime(2026, 7, 23, 10, 0))

    assert entries[0].can_trade is True


def test_refresh_reflects_strategy_disallowing_trade(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    manager = WatchlistManager(fake_market_data, strategy=_NeverTradeStrategy())
    manager.add_symbol("AAPL")

    entries = manager.refresh(now=datetime(2026, 7, 23, 10, 0))

    assert entries[0].can_trade is False


def test_get_alerts_combines_refresh_and_alert_engine(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    alert_engine = AlertEngine(rules=[ScoreThresholdRule(threshold=1.0)])
    manager = WatchlistManager(fake_market_data, alert_engine=alert_engine)
    manager.add_symbol("AAPL")

    alerts = manager.get_alerts(now=datetime(2026, 7, 23, 10, 0))

    assert len(alerts) == 1
    assert alerts[0].symbol == "AAPL"
    assert alerts[0].rule_name == "score_threshold"


def test_refresh_with_no_symbols_returns_empty_list(fake_market_data) -> None:
    manager = WatchlistManager(fake_market_data)
    assert manager.refresh() == []


def _seed_flat(fake_market_data, symbol: str) -> None:
    bars = [
        make_bar(f"2026-06-{i:02d}", open=10, high=10, low=10, close=10, volume=1000)
        for i in range(1, 25)
    ]
    fake_market_data.bars_by_symbol[symbol] = bars
    fake_market_data.intraday_bars_by_symbol[symbol] = [
        make_intraday_bar("2026-07-23T09:30:00", open=10, high=10, low=10, close=10, volume=500),
    ]


def test_refresh_ranks_entries_by_score_descending(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "ZZZ")  # strong bullish signal -> high score
    _seed_flat(fake_market_data, "AAA")  # no signal -> score 0
    manager = WatchlistManager(fake_market_data)
    manager.add_symbol("AAA")
    manager.add_symbol("ZZZ")

    entries = manager.refresh(now=datetime(2026, 7, 23, 10, 0))

    # ranked by score, not alphabetically (AAA < ZZZ alphabetically, but ZZZ scores higher)
    assert [entry.symbol for entry in entries] == ["ZZZ", "AAA"]
    assert entries[0].score > entries[1].score


def test_refresh_records_into_history_when_configured(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    history = WatchlistHistory()
    manager = WatchlistManager(fake_market_data, history=history)
    manager.add_symbol("AAPL")

    manager.refresh(now=datetime(2026, 7, 23, 10, 0))
    manager.refresh(now=datetime(2026, 7, 23, 10, 5))

    recorded = history.for_symbol("AAPL")
    assert len(recorded) == 2
    assert recorded[0].timestamp == datetime(2026, 7, 23, 10, 0)
    assert recorded[1].timestamp == datetime(2026, 7, 23, 10, 5)


def test_refresh_does_not_require_history(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    manager = WatchlistManager(fake_market_data)
    manager.add_symbol("AAPL")

    manager.refresh(now=datetime(2026, 7, 23, 10, 0))  # should not raise


def test_build_watchlist_manager_uses_default_settings_weights(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    manager = build_watchlist_manager(fake_market_data)
    manager.add_symbol("AAPL")

    entries = manager.refresh(now=datetime(2026, 7, 23, 10, 0))

    # default weights sum to 100; this candidate hits full bullish alignment
    assert entries[0].score == 100.0


def test_build_watchlist_manager_respects_custom_settings(fake_market_data) -> None:
    _seed_uptrend(fake_market_data, "AAPL")
    settings = ScannerSettings(
        watchlist_above_ema9_points=10.0,
        watchlist_above_ema20_points=10.0,
        watchlist_bullish_alignment_points=10.0,
    )
    manager = build_watchlist_manager(fake_market_data, settings=settings)
    manager.add_symbol("AAPL")

    entries = manager.refresh(now=datetime(2026, 7, 23, 10, 0))

    assert entries[0].score == 30.0
