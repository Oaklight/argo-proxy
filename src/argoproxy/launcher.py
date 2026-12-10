"""The ``argo-proxy`` → ``llm-rosetta`` migration signpost.

Since 3.0 this distribution carries no server: the proxy is
``llm-rosetta-gateway`` and the Argo shims, the tunnel and the migration live
in the ``argo`` extension.  This module owns only what the old command still
needs to say: where the legacy file is, the ``llm-rosetta`` commands that
migrate and start the gateway, and how to run them for ``--run``.

Nothing here parses YAML or writes a config.  ``llm-rosetta argo migrate``
owns the translation, so there is one implementation and the extension is the
only place it changes.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from collections.abc import Callable

#: The extension that ships the Argo shims and the tunnel commands.
EXT_ID = "argo"
#: The official extension index.  Core's default points at ``ext-contrib``,
#: which does not carry this vendor, so the signpost always names this one.
EXT_INDEX_URL = (
    "https://github.com/Oaklight/llm-rosetta-ext-argonne/"
    "releases/latest/download/index.json"
)
#: File names the old server read, in its documented search order.
LEGACY_NAMES = (
    "config.yaml",
    "~/.config/argoproxy/config.yaml",
    "~/.argoproxy/config.yaml",
)
#: What the migration writes when no ``--output`` is given.
GATEWAY_CONFIG_NAME = "argo.jsonc"
#: The tunnel state in which a request can be served.
FORWARDING = "forwarding"


def default_gateway_config() -> Path:
    """Return the path ``llm-rosetta argo migrate`` writes by default.

    The gateway keeps one per-user ROOT; ``LLM_ROSETTA_HOME`` moves it and the
    command's own default follows the same resolver.  The file sits beside the
    gateway's ``config.jsonc`` and its ``extensions/``, ``data/`` and
    ``state/`` directories.
    """
    from llm_rosetta.api import paths

    return paths.root() / GATEWAY_CONFIG_NAME


def find_legacy_config(explicit: str | os.PathLike[str] | None = None) -> Path | None:
    """Return the legacy YAML file to migrate, or ``None``.

    An explicit path is returned even when it is missing: a caller that turns
    that into an error reports the typo instead of silently searching
    elsewhere.
    """
    if explicit:
        return Path(explicit).expanduser()
    for name in LEGACY_NAMES:
        candidate = Path(name).expanduser()
        if candidate.is_file():
            return candidate.resolve()
    return None


def llm_rosetta_command() -> list[str]:
    """Return the argv prefix that runs core, preferring the console script."""
    found = shutil.which("llm-rosetta")
    if found:
        return [found]
    return [sys.executable, "-m", "llm_rosetta"]


def have_llm_rosetta() -> bool:
    """Whether ``llm_rosetta`` is importable in this interpreter."""
    try:
        return importlib.util.find_spec("llm_rosetta") is not None
    except (ImportError, ValueError, AttributeError):  # pragma: no cover - exotic
        return False


def extension_installed(run: Callable[..., Any] = subprocess.run) -> bool:
    """Whether the ``argo`` extension appears in ``ext list --json``."""
    argv = [*llm_rosetta_command(), "ext", "list", "--json"]
    try:
        proc = run(argv, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    if getattr(proc, "returncode", 1) != 0:
        return False
    try:
        document = json.loads(proc.stdout)
    except (TypeError, ValueError):
        return False
    rows = document.get("extensions") if isinstance(document, Mapping) else None
    return any(
        isinstance(row, Mapping) and row.get("id") == EXT_ID for row in rows or ()
    )


def install_argv(index: str | None = None) -> list[str]:
    """Return the argv that installs the extension."""
    argv = [*llm_rosetta_command(), "ext", "install", EXT_ID]
    if index:
        argv += ["--index", index]
    return argv


def tunnel_argv(verb: str) -> list[str]:
    """Return ``llm-rosetta argo tunnel <verb>``."""
    return [*llm_rosetta_command(), EXT_ID, "tunnel", verb]


def tunnel_status(run: Callable[..., Any] = subprocess.run) -> str | None:
    """Return the tunnel state, or ``None`` when the probe cannot answer."""
    try:
        proc = run(tunnel_argv("status"), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    text = (getattr(proc, "stdout", "") or "").strip()
    return text.lower() if getattr(proc, "returncode", 1) == 0 and text else None


def tunnel_proxy_url(run: Callable[..., Any] = subprocess.run) -> str | None:
    """Return the socks5 URL the tunnel publishes, or ``None``."""
    try:
        proc = run(tunnel_argv("proxy-url"), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    text = (getattr(proc, "stdout", "") or "").strip()
    return (
        text
        if getattr(proc, "returncode", 1) == 0 and text.startswith("socks")
        else None
    )


def migrate_argv(
    legacy: Path,
    config: Path,
    *,
    force: bool = False,
    proxy: str | None = None,
) -> list[str]:
    """Return the argv that migrates *legacy* into *config*."""
    argv = [
        *llm_rosetta_command(),
        EXT_ID,
        "migrate",
        str(legacy),
        "--output",
        str(config),
    ]
    if force:
        argv.append("--force")
    if proxy:
        argv += ["--proxy", proxy]
    return argv


def config_argv(config: Path, *, show: bool = False, edit: bool = False) -> list[str]:
    """Return the argv that reads the migrated document."""
    argv = [*llm_rosetta_command(), EXT_ID, "config", str(config)]
    if edit:
        argv.append("--edit")
    elif show:
        argv.append("--show")
    return argv


def serve_argv(
    config: Path,
    *,
    host: str | None = None,
    port: int | None = None,
    log_level: str | None = None,
) -> list[str]:
    """Return the argv that serves *config*."""
    argv = [
        *llm_rosetta_command(),
        "gateway",
        "serve",
        "--config",
        str(config),
        "--no-banner",
    ]
    if host:
        argv += ["--host", str(host)]
    if port:
        argv += ["--port", str(port)]
    if log_level:
        argv += ["--log-level", log_level]
    return argv


def stop_service_notice(port: int | None = None) -> str:
    """Return the instruction for retiring the old server."""
    where = f" on port {port}" if port else ""
    shown = port or 44497
    return (
        f"The old Argo proxy is not the gateway; if it still runs{where},\n"
        "stop it first:\n"
        "  systemctl --user stop argo-proxy    # or: sudo systemctl stop argo-proxy\n"
        f"  ss -ltnp | grep ':{shown}'         # find a process nobody owns\n"
        "Nothing in this package stops a service for you."
    )


def guide(
    *,
    legacy: Path | None,
    config: Path,
    index: str,
    host: str | None = None,
    port: int | None = None,
    no_tunnel: bool = False,
    proxy: str | None = None,
) -> str:
    """Return the full migration guide, as text."""
    install = "llm-rosetta ext install argo --index " + index
    proxy_hint = proxy or "socks5://127.0.0.1:10801"
    if legacy is not None:
        config_step = "Migrate the legacy config:"
        config_command = f'llm-rosetta argo migrate "{legacy}" --output "{config}"'
    else:
        config_step = "Create the gateway config (interactive):"
        config_command = f'llm-rosetta argo init --output "{config}"'
    if not no_tunnel:
        config_command += f" --proxy {proxy_hint}"

    serve = f'llm-rosetta gateway serve --config "{config}"'
    if host:
        serve += f" --host {host}"
    if port:
        serve += f" --port {port}"

    lines = [
        "",
        "argo-proxy is now a migration helper; the proxy is llm-rosetta-gateway.",
        "",
    ]
    if config.is_file() and legacy is None:
        lines += [f"(already migrated: {config})", ""]

    steps: list[str] = []

    def add(title: str, *body: str) -> None:
        steps.append(f"{len(steps) + 1}. {title}")
        steps.extend(f"   {line}" for line in body)
        steps.append("")

    add("Install the Argo extension (once):", install)
    if not no_tunnel:
        add(
            "Outside the Argonne network, open the tunnel (the first command",
            "asks for your ANL password and a Duo approval):",
            "llm-rosetta argo tunnel auth",
            "llm-rosetta argo tunnel start",
            f"llm-rosetta argo tunnel proxy-url   # the URL --proxy takes ({proxy_hint})",
        )
    add(config_step, config_command)
    add("Stop the old server:", *stop_service_notice(port).splitlines())
    add("Start the gateway:", serve)

    lines += steps
    lines += [
        "`argo-proxy --run` installs the extension, migrates when needed and starts",
        "the gateway; it needs an already-forwarding tunnel unless you pass",
        "--no-tunnel or --proxy. The admin panel is at http://<host>:<port>/admin.",
    ]
    return "\n".join(lines)


def fail(message: str, code: int = 2) -> int:
    """Write *message* to stderr and return *code*."""
    print(message, file=sys.stderr, flush=True)
    return code


def run_steps(
    *,
    installed: bool,
    legacy: Path | None,
    config: Path,
    index: str,
    force: bool = False,
    host: str | None = None,
    port: int | None = None,
    log_level: str | None = None,
    no_tunnel: bool = False,
    proxy: str | None = None,
    status: Callable[[], str | None] = tunnel_status,
    proxy_url: Callable[[], str | None] = tunnel_proxy_url,
) -> int:
    """Install, check the tunnel, migrate and exec the gateway."""
    if not installed:
        code = subprocess.call(install_argv(index))
        if code != 0:
            return code

    if no_tunnel:
        proxy = None
    elif proxy is None:
        state = status()
        if state != FORWARDING:
            return fail(
                "The Argo tunnel is not forwarding "
                f"(state: {state or 'unknown'}). Run:\n"
                "  llm-rosetta argo tunnel auth\n"
                "  llm-rosetta argo tunnel start\n"
                "or pass --no-tunnel when this host is inside the Argonne network."
            )
        proxy = proxy_url()
        if proxy is None:
            return fail(
                "The tunnel is forwarding but its proxy URL could not be read; "
                "run `llm-rosetta argo tunnel proxy-url` and pass it with --proxy."
            )

    if legacy is not None and (force or not config.is_file()):
        code = subprocess.call(migrate_argv(legacy, config, force=force, proxy=proxy))
        if code != 0:
            return code
    if not config.is_file():
        return fail(
            f"No gateway config at {config}. Pass the legacy config.yaml, or "
            "create one with `llm-rosetta gateway init`."
        )
    argv = serve_argv(config, host=host, port=port, log_level=log_level)
    os.execvp(argv[0], argv)
    return 0  # pragma: no cover - execvp never returns


__all__ = [
    "EXT_ID",
    "EXT_INDEX_URL",
    "FORWARDING",
    "GATEWAY_CONFIG_NAME",
    "LEGACY_NAMES",
    "config_argv",
    "default_gateway_config",
    "extension_installed",
    "fail",
    "find_legacy_config",
    "guide",
    "have_llm_rosetta",
    "install_argv",
    "llm_rosetta_command",
    "migrate_argv",
    "run_steps",
    "serve_argv",
    "stop_service_notice",
    "tunnel_argv",
    "tunnel_proxy_url",
    "tunnel_status",
]
