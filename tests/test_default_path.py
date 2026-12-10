"""The signpost names the same default the gateway's ROOT resolves."""

from __future__ import annotations


from argoproxy import launcher


def test_the_default_config_follows_the_root(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_ROSETTA_HOME", str(tmp_path / "root"))

    assert launcher.default_gateway_config() == tmp_path / "root" / "config.jsonc"
