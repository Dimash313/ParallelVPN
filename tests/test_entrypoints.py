import json
from collections.abc import Callable

import pytest
from parallel_bot.__main__ import main as bot_main
from parallel_worker.__main__ import main as worker_main


@pytest.mark.parametrize(("main", "component"), [(bot_main, "bot"), (worker_main, "worker")])
def test_offline_check(
    main: Callable[[], None],
    component: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("sys.argv", [component, "--check"])
    main()
    assert json.loads(capsys.readouterr().out) == {
        "component": component,
        "mode": "synthetic",
        "status": "ok",
    }


@pytest.mark.parametrize("main", [bot_main, worker_main])
@pytest.mark.parametrize("arguments", [[], ["--poll"], ["--check", "--production"]])
def test_cli_fails_closed_for_unsupported_modes(
    main: Callable[[], None], arguments: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.argv", ["synthetic-check", *arguments])
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 2
