"""CLI for uv-doctor."""
import argparse
import sys
from typing import Optional, Sequence

from . import __version__
from .checker import check_project
from .formatters import format_result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uv-doctor",
        description="Diagnose uv workspaces for .python-version drift, stale uv.lock, and CI pitfalls.",
    )
    parser.add_argument("--cwd", default=".", help="Project root directory (default: .)")
    parser.add_argument(
        "--format",
        dest="fmt",
        choices=("pretty", "json", "github"),
        default="pretty",
        help="Output format (default: pretty)",
    )
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        result = check_project(args.cwd, strict=args.strict)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    out = format_result(result, fmt=args.fmt)
    if out:
        print(out)
    return 0 if result.ok else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
