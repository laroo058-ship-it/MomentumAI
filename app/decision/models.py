from pydantic import BaseModel, ConfigDict


class Target(BaseModel):
    """One take-profit level in a `DecisionRecord`'s `targets` list.

    `reward_multiple` is the R-multiple the level sits at (e.g. `2.0` for "2R" -- twice
    the entry-to-stop risk above entry); `price` is that level resolved to an actual
    price for the specific `DecisionRecord` it belongs to.
    """

    model_config = ConfigDict(frozen=True)

    label: str
    price: float
    reward_multiple: float
