import pytest
from pydantic import ValidationError

from app.decision.models import Target


def test_target_holds_label_price_and_reward_multiple() -> None:
    target = Target(label="2R", price=112.0, reward_multiple=2.0)
    assert target.label == "2R"
    assert target.price == 112.0
    assert target.reward_multiple == 2.0


def test_target_is_immutable() -> None:
    target = Target(label="1R", price=110.0, reward_multiple=1.0)
    with pytest.raises(ValidationError):
        target.price = 999.0  # type: ignore[misc]
