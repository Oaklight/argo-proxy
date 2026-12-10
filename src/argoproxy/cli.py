"""Command line entry point for ``argo-proxy``.

Since 4.0 the package is a migration helper.  The proxy is
``llm-rosetta-gateway``; the Argo shims, the SSH tunnel and the config
translation are the ``argo`` extension.  This command finds the old
``config.yaml`` and prints what to run: install the extension, open the
tunnel, migrate, stop the old server, start the gateway.  ``--run`` performs
the non-interactive steps for you.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__, launcher

EXIT_CONFIG = 2
#: Verbs the 3.x command accepted.  Each one is answered with the command that
#: replaced it, or delegated when the new command is a straight rename.
LEGACY_VERBS = frozenset({"serve", "config", "logs", "update", "models"})


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser."""
    parser = argparse.ArgumentParser(
        prog="argo-proxy",
        description=(
            "Migrate an Argo proxy deployment to llm-rosetta and print the "
            "gateway start command. The proxy itself is llm-rosetta-gateway."
        ),
        epilog=(
            "Docs: https://github.com/Oaklight/argo-openai-proxy\n"
            "The gateway's admin panel is at http://<host>:<port>/admin."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "config",
        nargs="?",
        help="Path to the legacy config.yaml (optional; searched if omitted)",
    )
    parser.add_argument(
        "--output",
        "-o",
        help="where the migration writes (default: ~/.config/llm-rosetta/argo.jsonc)",
    )
    parser.add_argument(
        "--index",
        help=f"extension index URL (default: {launcher.EXT_INDEX_URL})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="regenerate the gateway config even if it already exists",
    )
    parser.add_argument(
        "--proxy",
        help="tunnel proxy URL written to every provider (default: ask the tunnel)",
    )
    parser.add_argument(
        "--no-tunnel",
        action="store_true",
        help="this host is inside the Argonne network; use no tunnel",
    )
    parser.add_argument("--host", "-H", help="Listening host passed to the gateway")
    parser.add_argument(
        "--port", "-p", type=int, help="Listening port passed to the gateway"
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Use debug logging when running"
    )
    parser.add_argument(
        "--path",
        action="store_true",
        help="Print where the migrated gateway config lives and exit",
    )
    parser.add_argument(
        "--show",
        "-s",
        action="store_true",
        help="Print the migrated gateway config and exit",
    )
    parser.add_argument(
        "--edit",
        "-e",
        action="store_true",
        help="Open the migrated gateway config in $EDITOR",
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Install, migrate and start the gateway (default: print only)",
    )
    parser.add_argument(
        "--version",
        "-V",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _output_path(args: argparse.Namespace) -> Path:
    """Return the gateway config path the command reads or writes."""
    return (
        Path(args.output).expanduser()
        if args.output
        else launcher.default_gateway_config()
    )


def _delegate(argv: list[str]) -> int:
    """Run an ``llm-rosetta`` command and return its exit code."""
    import subprocess

    return subprocess.call(argv)


def _retired(message: str) -> int:
    """Print the replacement for a command the 3.x CLI no longer has."""
    print(message, flush=True)
    return 0


def _need_extension() -> int | None:
    """Return an error code when the Argo extension is missing, else ``None``."""
    if launcher.extension_installed():
        return None
    return launcher.fail(
        "The Argo extension is not installed; run:\n  "
        + " ".join(launcher.install_argv(launcher.EXT_INDEX_URL))
    )


def _legacy_config(rest: list[str]) -> int:
    """Answer ``argo-proxy config ...`` with its ``llm-rosetta`` replacement."""
    sub = rest[0] if rest else "show"
    tail = rest[1:]

    if sub == "init":
        missing = _need_extension()
        return (
            missing
            if missing is not None
            else _delegate(
                [*launcher.llm_rosetta_command(), launcher.EXT_ID, "init", *tail]
            )
        )
    if sub == "migrate":
        missing = _need_extension()
        return (
            missing
            if missing is not None
            else _delegate(
                [*launcher.llm_rosetta_command(), launcher.EXT_ID, "migrate", *tail]
            )
        )
    if sub in ("show", "edit"):
        missing = _need_extension()
        config = (
            Path(tail[0]).expanduser() if tail else launcher.default_gateway_config()
        )
        return (
            missing
            if missing is not None
            else _delegate(
                launcher.config_argv(config, show=sub == "show", edit=sub == "edit")
            )
        )
    if sub == "list":
        lines = ["Legacy files are read by `llm-rosetta argo migrate`:"]
        lines += [f"  {name}" for name in launcher.LEGACY_NAMES]
        lines += [
            "",
            f"The gateway config is {launcher.default_gateway_config()}.",
            "  llm-rosetta argo config --path",
        ]
        return _retired("\n".join(lines))
    if sub == "validate":
        return _retired(
            "There is no separate validator: the gateway validates the document "
            "when it loads it.\n  llm-rosetta gateway serve --config "
            f'"{launcher.default_gateway_config()}"\n'
            "Provider connectivity is the admin panel's Test action."
        )
    if sub == "env":
        return _retired(
            "The prod/dev/test switch is gone: each provider carries its own "
            "base_url.\nSet it with `llm-rosetta argo init --base-url ...` or edit "
            "the generated config."
        )
    return _retired(
        f"`argo-proxy config {sub}` is retired. Use `llm-rosetta argo config` "
        "(show/edit/path), `llm-rosetta argo init`, or `llm-rosetta argo migrate`."
    )


def _legacy(argv: list[str]) -> int:
    """Answer a 3.x subcommand that is not part of the signpost's own parser."""
    verb = argv[0]
    rest = argv[1:]
    if verb == "serve":
        print(
            "`argo-proxy serve` is retired; the proxy is llm-rosetta-gateway.",
            file=sys.stderr,
        )
        return main(rest)
    if verb == "config":
        return _legacy_config(rest)
    if verb == "logs":
        return _retired(
            "Gateway logs live under the server data directory and in the admin "
            "panel's Logs view; the old `logs collect` bundle is gone."
        )
    if verb == "models":
        return _retired(
            "Ask the running gateway: `GET /v1/models`, or use Fetch models in "
            "the admin panel."
        )
    if verb == "update":
        return _retired(
            "Update with pip:\n  pip install -U 'llm-rosetta[gateway] argo-proxy'\n"
            "  llm-rosetta ext update"
        )
    raise AssertionError(f"unhandled legacy verb {verb!r}")  # pragma: no cover


def main(argv: Sequence[str] | None = None) -> int:
    """Print the migration guide, or run it with ``--run``."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] in LEGACY_VERBS:
        return _legacy(arguments)
    args = build_parser().parse_args(arguments)
    config = _output_path(args)
    legacy = launcher.find_legacy_config(args.config)

    if args.path:
        print(config)
        return 0
    if args.show or args.edit:
        if not launcher.extension_installed():
            return launcher.fail(
                "The Argo extension is not installed; run:\n  "
                + " ".join(launcher.install_argv(args.index or launcher.EXT_INDEX_URL))
            )
        return _delegate(launcher.config_argv(config, show=args.show, edit=args.edit))

    if legacy is not None and not legacy.is_file():
        return launcher.fail(f"Config file not found: {legacy}")

    print(
        launcher.guide(
            legacy=legacy,
            config=config,
            index=args.index or launcher.EXT_INDEX_URL,
            host=args.host,
            port=args.port,
            no_tunnel=args.no_tunnel,
            proxy=args.proxy,
        ),
        flush=True,
    )
    if not args.run:
        return 0

    if not launcher.have_llm_rosetta():
        return launcher.fail(
            "llm-rosetta is not installed; pip install 'llm-rosetta[gateway]'"
        )

    return launcher.run_steps(
        installed=launcher.extension_installed(),
        legacy=legacy,
        config=config,
        index=args.index or launcher.EXT_INDEX_URL,
        force=args.force,
        host=args.host,
        port=args.port,
        log_level="debug" if args.verbose else None,
        no_tunnel=args.no_tunnel,
        proxy=args.proxy,
    )


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())


__all__ = ["build_parser", "main"]
