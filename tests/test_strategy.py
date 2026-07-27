from app.core.schemas.session import MarketSession
from app.strategy import MomentumWindowStrategy


def test_momentum_window_strategy_allows_opening_drive() -> None:
    strategy = MomentumWindowStrategy()
    assert strategy.can_trade(MarketSession.OPENING_DRIVE) is True


def test_momentum_window_strategy_allows_momentum_window() -> None:
    strategy = MomentumWindowStrategy()
    assert strategy.can_trade(MarketSession.MOMENTUM_WINDOW) is True


def test_momentum_window_strategy_disallows_other_sessions() -> None:
    strategy = MomentumWindowStrategy()
    disallowed = set(MarketSession) - {MarketSession.OPENING_DRIVE, MarketSession.MOMENTUM_WINDOW}

    for session in disallowed:
        assert strategy.can_trade(session) is False
