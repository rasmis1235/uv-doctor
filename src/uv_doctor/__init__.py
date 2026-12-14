"""uv-doctor: Diagnostic checks for uv Python projects and workspaces."""
from .checker import CheckResult, Diagnostic, check_project
from .formatters import format_result

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "CheckResult",
    "Diagnostic",
    "check_project",
    "format_result",
]
