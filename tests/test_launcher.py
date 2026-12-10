"""The signpost's argv builders, tunnel probes and guide."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from argoproxy import launcher


@pytest.fixture()
def legacy(tmp_path: Path) -> Path:
    path = tmp_path / "config.yaml"
    path.write_text("config_version: '3'\nuser: me\n", encoding="utf-8")
    return path


def test_find_legacy_prefers_config_yaml_in_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.yaml").write_text("user: me\n")
    assert launcher.find_legacy_config() == tmp_path / "config.yaml"


def test_an_explicit_path_is_returned_even_when_missing(tmp_path: Path) -> None:
    missing = tmp_path / "nope.yaml"
    assert launcher.find_legacy_config(missing) == missing


def test_install_argv_names_the_extension_and_index() -> None:
    argv = launcher.install_argv(launcher.EXT_INDEX_URL)
    assert "ext" in argv and "install" in argv and launcher.EXT_ID in argv
    assert launcher.EXT_INDEX_URL in argv


def test_tunnel_argv_is_the_extension_command() -> None:
    argv = launcher.tunnel_argv("status")
    assert argv[-3:] == ["argo", "tunnel", "status"]


def test_migrate_argv_carries_the_proxy() -> None:
    argv = launcher.migrate_argv(
        Path("old.yaml"), Path("new.jsonc"), force=True, proxy="socks5://h:1"
    )
    assert "asksage" not in argv
    assert "migrate" in argv and "argo" in argv
    assert "old.yaml" in argv and "new.jsonc" in argv
    assert "--force" in argv and "--proxy" in argv
    assert "socks5://h:1" in argv


def test_serve_argv_carries_host_and_port() -> None:
    argv = launcher.serve_argv(Path("new.jsonc"), host="0.0.0.0", port=44497)
    assert "gateway" in argv and "serve" in argv
    assert "--host" in argv and "--port" in argv


def test_extension_installed_parses_the_listing() -> None:
    class Proc:
        returncode = 0
        stdout = json.dumps({"extensions": [{"id": "argo"}, {"id": "asksage"}]})

    assert launcher.extension_installed(run=lambda *a, **k: Proc()) is True


def test_extension_installed_is_false_for_other_ids_or_errors() -> None:
    class Proc:
        returncode = 0
        stdout = json.dumps({"extensions": [{"id": "asksage"}]})

    assert launcher.extension_installed(run=lambda *a, **k: Proc()) is False

    class Failed:
        returncode = 2
        stdout = ""

    assert launcher.extension_installed(run=lambda *a, **k: Failed()) is False


def test_tunnel_status_lowercases_the_answer() -> None:
    class Proc:
        returncode = 0
        stdout = "Forwarding\n"

    assert launcher.tunnel_status(run=lambda *a, **k: Proc()) == "forwarding"


def test_tunnel_proxy_url_reads_only_a_socks_url() -> None:
    class Proc:
        returncode = 0
        stdout = "socks5://127.0.0.1:10801\n"

    assert launcher.tunnel_proxy_url(run=lambda *a, **k: Proc()) == (
        "socks5://127.0.0.1:10801"
    )

    class Garbage:
        returncode = 0
        stdout = "not a url\n"

    assert launcher.tunnel_proxy_url(run=lambda *a, **k: Garbage()) is None


def test_guide_names_the_legacy_file_and_the_tunnel(legacy: Path) -> None:
    config = Path("/tmp/argo.jsonc")
    text = launcher.guide(
        legacy=legacy, config=config, index=launcher.EXT_INDEX_URL, port=44497
    )
    assert "ext install argo" in text
    assert "argo tunnel auth" in text
    assert str(legacy) in text
    assert "--proxy" in text
    assert "gateway serve" in text


def test_guide_omits_the_proxy_when_the_host_is_inside(legacy: Path) -> None:
    text = launcher.guide(
        legacy=legacy,
        config=Path("/tmp/argo.jsonc"),
        index="i",
        no_tunnel=True,
    )
    assert "--proxy socks5" not in text
    assert "argo tunnel auth" not in text


def test_run_steps_installs_then_migrates_then_execs(
    legacy: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "argo.jsonc"
    calls: list[list[str]] = []

    def fake_call(argv: list[str]) -> int:
        calls.append(argv)
        if "migrate" in argv:
            config.write_text("{}", encoding="utf-8")
        return 0

    monkeypatch.setattr(launcher.subprocess, "call", fake_call)
    monkeypatch.setattr(launcher.os, "execvp", lambda *a: calls.append(["exec"]))

    code = launcher.run_steps(
        installed=False,
        legacy=legacy,
        config=config,
        index="i",
        status=lambda: "forwarding",
        proxy_url=lambda: "socks5://127.0.0.1:10801",
    )

    assert code == 0
    assert "install" in calls[0] and "argo" in calls[0]
    assert "migrate" in calls[1] and "--proxy" in calls[1]
    assert calls[-1] == ["exec"]


def test_run_steps_refuses_without_a_forwarding_tunnel(
    legacy: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(
        launcher.subprocess, "call", lambda argv: calls.append(argv) or 0
    )

    code = launcher.run_steps(
        installed=True,
        legacy=legacy,
        config=tmp_path / "argo.jsonc",
        index="i",
        status=lambda: "idle",
        proxy_url=lambda: "socks5://127.0.0.1:10801",
    )

    assert code == 2
    assert calls == []


def test_run_steps_accepts_an_explicit_proxy_without_a_tunnel(
    legacy: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "argo.jsonc"

    def fake_call(argv: list[str]) -> int:
        if "migrate" in argv:
            config.write_text("{}", encoding="utf-8")
        return 0

    monkeypatch.setattr(launcher.subprocess, "call", fake_call)
    monkeypatch.setattr(launcher.os, "execvp", lambda *a: None)

    code = launcher.run_steps(
        installed=True,
        legacy=legacy,
        config=config,
        index="i",
        proxy="socks5://explicit:1",
        status=lambda: "idle",
        proxy_url=lambda: None,
    )

    assert code == 0


def test_guide_offers_init_when_there_is_no_legacy_file(tmp_path: Path) -> None:
    text = launcher.guide(
        legacy=None,
        config=tmp_path / "argo.jsonc",
        index="i",
        no_tunnel=True,
    )
    assert "llm-rosetta argo init" in text
    assert "argo migrate <legacy-config.yaml>" not in text
