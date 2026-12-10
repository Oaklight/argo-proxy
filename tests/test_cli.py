"""CLI-level tests: the migration guide, delegation and exit codes."""

from __future__ import annotations

from pathlib import Path

import pytest

from argoproxy import cli, launcher


@pytest.fixture()
def legacy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A legacy YAML the guide can name."""
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "config.yaml"
    path.write_text("config_version: '3'\nuser: me\n", encoding="utf-8")
    return path


def test_version_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])

    assert exc.value.code == 0
    assert "argo-proxy" in capsys.readouterr().out


def test_default_prints_the_guide_and_does_not_start(
    legacy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    started: list[object] = []
    monkeypatch.setattr(
        launcher, "run_steps", lambda **kwargs: started.append(kwargs) or 0
    )

    assert cli.main([]) == 0

    out = capsys.readouterr().out
    assert "stop it first" in out
    assert "ext install argo" in out
    assert "argo tunnel auth" in out
    assert "argo migrate" in out
    assert "gateway serve --config" in out
    assert started == []


def test_path_prints_the_gateway_config_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "mine.jsonc"
    assert cli.main(["--path", "--output", str(target)]) == 0
    assert capsys.readouterr().out.strip() == str(target)


def test_show_without_the_extension_names_the_install_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(launcher, "extension_installed", lambda: False)

    assert cli.main(["--show"]) == cli.EXIT_CONFIG
    assert "ext install argo" in capsys.readouterr().err


def test_run_without_llm_rosetta_is_reported(
    legacy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(launcher, "have_llm_rosetta", lambda: False)

    assert cli.main(["--run"]) == cli.EXIT_CONFIG
    assert "pip install" in capsys.readouterr().err


def test_run_delegates_with_the_tunnel_flags(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}

    monkeypatch.setattr(launcher, "have_llm_rosetta", lambda: True)
    monkeypatch.setattr(launcher, "extension_installed", lambda: True)
    monkeypatch.setattr(
        launcher, "run_steps", lambda **kwargs: seen.update(kwargs) or 0
    )

    assert (
        cli.main(["--run", "--host", "127.0.0.1", "--port", "44497", "--no-tunnel"])
        == 0
    )
    assert seen["installed"] is True
    assert seen["legacy"] == legacy
    assert seen["host"] == "127.0.0.1"
    assert seen["port"] == 44497
    assert seen["no_tunnel"] is True
