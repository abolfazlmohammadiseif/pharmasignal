import pytest

from pharmasignal import main


def test_main_prints_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    main()

    assert "pharmasignal" in capsys.readouterr().out

    