from app.core.pipeline import Pipeline, Stage


class _Double(Stage[int, int]):
    name = "double"

    def apply(self, items: list[int]) -> list[int]:
        return [item * 2 for item in items]


class _EvenOnly(Stage[int, int]):
    name = "even_only"

    def apply(self, items: list[int]) -> list[int]:
        return [item for item in items if item % 2 == 0]


class _ToStr(Stage[int, str]):
    name = "to_str"

    def apply(self, items: list[int]) -> list[str]:
        return [f"n={item}" for item in items]


class _CountingStage(Stage[int, int]):
    name = "counting"

    def __init__(self) -> None:
        self.call_count = 0

    def apply(self, items: list[int]) -> list[int]:
        self.call_count += 1
        return items


def test_pipeline_threads_output_into_next_stage() -> None:
    pipeline = Pipeline([_Double(), _EvenOnly()])

    assert pipeline.run([1, 2, 3]) == [2, 4, 6]


def test_pipeline_supports_type_changing_terminal_stage() -> None:
    pipeline = Pipeline([_Double(), _ToStr()])

    assert pipeline.run([1, 2]) == ["n=2", "n=4"]


def test_pipeline_stops_early_when_a_stage_empties_the_list() -> None:
    downstream = _CountingStage()
    pipeline = Pipeline([_EvenOnly(), downstream])

    result = pipeline.run([1, 3, 5])

    assert result == []
    assert downstream.call_count == 0


def test_pipeline_runs_every_stage_when_items_survive() -> None:
    downstream = _CountingStage()
    pipeline = Pipeline([_EvenOnly(), downstream])

    result = pipeline.run([1, 2, 3, 4])

    assert result == [2, 4]
    assert downstream.call_count == 1
