from app.core.logger import logger


def test_logger_emits_to_added_sink() -> None:
    messages: list[str] = []
    sink_id = logger.add(messages.append, level="INFO")
    try:
        logger.info("hello from tests")
    finally:
        logger.remove(sink_id)

    assert any("hello from tests" in message for message in messages)
