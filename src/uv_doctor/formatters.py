"""Output formatters for uv-doctor."""
import json

from .checker import CheckResult


def _escape_github_data(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_github_prop(value: str) -> str:
    return _escape_github_data(value).replace(":", "%3A").replace(",", "%2C")


def format_result(result: CheckResult, fmt: str = "pretty") -> str:
    if fmt == "json":
        return json.dumps(result.to_dict(), indent=2)

    if fmt == "github":
        lines = []
        for d in result.diagnostics:
            level = "error" if d.severity == "error" else "warning"
            file_prop = _escape_github_prop(d.path)
            title_prop = _escape_github_prop(d.code)
            msg = _escape_github_data(f"{d.message} Fix: {d.suggestion}")
            lines.append(f"::{level} file={file_prop},title={title_prop}::{msg}")
        return "\n".join(lines)

    lines = []
    for d in result.diagnostics:
        tag = "ERROR" if d.severity == "error" else "WARN "
        lines.append(f"{tag} [{d.code}] {d.path}: {d.message}")
        lines.append(f"      -> {d.suggestion}")
    if lines:
        lines.append("")
    lines.append(
        f"Checked {result.files_checked} file(s): {result.errors} error(s), {result.warnings} warning(s)."
    )
    return "\n".join(lines)
