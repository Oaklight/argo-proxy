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
from collections.abc import Sequence
from pathlib import Path

from . import __version__, launcher

EXIT_CONFIG = 2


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


def main(argv: Sequence[str] | None = None) -> int:
    """Print the migration guide, or run it with ``--run``."""
    args = build_parser().parse_args(argv)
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
