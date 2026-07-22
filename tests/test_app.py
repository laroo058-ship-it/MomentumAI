import pytest

from app.main import main


def test_main_outputs_text(capfd):
    main()
    captured = capfd.readouterr()
    assert "App initialized" in captured.out
