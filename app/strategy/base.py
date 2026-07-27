from abc import ABC, abstractmethod

from app.core.schemas.session import MarketSession


class Strategy(ABC):
    """Decides whether trading is currently allowed, based on the market session.

    `TradingDayEngine.get_session()` resolves the current time to a `MarketSession`;
    each strategy answers "can I trade now?" for that session on its own terms.
    """

    @abstractmethod
    def can_trade(self, session: MarketSession) -> bool:
        """Return True if this strategy is allowed to trade during `session`."""


class MomentumWindowStrategy(Strategy):
    """Example strategy: only trades during the Opening Drive and Momentum Window.

    Those are the two sessions right after the open where gap/momentum setups
    typically play out fastest; this strategy stays flat the rest of the day.
    """

    _ALLOWED_SESSIONS = frozenset({MarketSession.OPENING_DRIVE, MarketSession.MOMENTUM_WINDOW})

    def can_trade(self, session: MarketSession) -> bool:
        """True only during the Opening Drive and Momentum Window sessions."""
        return session in self._ALLOWED_SESSIONS
