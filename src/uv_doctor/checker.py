"""Diagnostic checks for uv Python projects and workspaces."""
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import tomllib
from typing import Any, Dict, List, Optional, Sequence, Tuple

SPECIFIER_PART_RE = re.compile(r"^\s*(===|==|~=|!=|<=|>=|<|>)\s*([0-9]+(?:\.[0-9]+)*)(?:\.\*)?\s*$")
PY_VER_RE = re.compile(r"^([0-9]+)\.([0-9]+)")
DEP_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: str  # "error" | "warning"
    path: str
    message: str
    suggestion: str


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    files_checked: int
    errors: int
    warnings: int
    diagnostics: List[Diagnostic]

    def to_dict(self) -> Dict[str, object]:
        return {
            "ok": self.ok,
            "files_checked": self.files_checked,
            "errors": self.errors,
            "warnings": self.warnings,
            "diagnostics": [asdict(d) for d in self.diagnostics],
        }


def _normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _parse_version_tuple(raw: str) -> Optional[Tuple[int, ...]]:
    m = PY_VER_RE.match(raw.strip())
    if not m:
        return None
    parts = [int(p) for p in raw.strip().split(".")[:3] if p.isdigit()]
    return tuple(parts) if parts else None


def _version_satisfies_spec(ver: Tuple[int, ...], spec_str: str) -> bool:
    """Evaluate common PEP 440 requires-python specifiers against major.minor(.patch)."""
    v_mm = (ver[0], ver[1] if len(ver) > 1 else 0)
    for part in spec_str.split(","):
        part = part.strip()
        if not part:
            continue
        m = SPECIFIER_PART_RE.match(part)
        if not m:
            continue
        op, raw_num = m.group(1), m.group(2)
        nums = tuple(int(x) for x in raw_num.split("."))
        t_mm = (nums[0], nums[1] if len(nums) > 1 else 0)
        if op == ">=" and not (v_mm >= t_mm):
            return False
        elif op == ">" and not (v_mm > t_mm):
            return False
        elif op == "<=" and not (v_mm <= t_mm):
            return False
        elif op == "<" and not (v_mm < t_mm):
            return False
        elif op in ("==", "===") and not (v_mm == t_mm):
            return False
        elif op == "!=" and not (v_mm != t_mm):
            return False
        elif op == "~=":
            upper = (t_mm[0] + 1, 0) if len(nums) <= 2 else (t_mm[0], t_mm[1] + 1)
            if not (t_mm <= v_mm < upper):
                return False
    return True


def _extract_dep_names(items: Any) -> List[str]:
    names: List[str] = []
    if not isinstance(items, list):
        return names
    for item in items:
        if isinstance(item, str):
            m = DEP_NAME_RE.match(item)
            if m:
                names.append(_normalize_name(m.group(1)))
    return names


def _is_absolute_local_path(raw: str) -> bool:
    if raw.startswith("file://"):
        return True
    if raw.startswith("/") or raw.startswith("\\"):
        return True
    if len(raw) >= 3 and raw[1] == ":" and raw[2] in ("/", "\\"):
        return True
    return False


def check_project(root_dir: str, strict: bool = False) -> CheckResult:
    """Run uv workspace diagnostics on `root_dir`."""
    root = Path(root_dir).resolve()
    if not root.is_dir():
        raise ValueError(f"Directory does not exist: {root_dir}")

    diagnostics: List[Diagnostic] = []
    files_checked = 0

    pyproject_path = root / "pyproject.toml"
    if not pyproject_path.is_file():
        diagnostics.append(
            Diagnostic(
                code="UVD001",
                severity="error",
                path="pyproject.toml",
                message="Missing pyproject.toml in project root.",
                suggestion="Run `uv init` to create a pyproject.toml.",
            )
        )
        return CheckResult(ok=False, files_checked=0, errors=1, warnings=0, diagnostics=diagnostics)

    files_checked += 1
    try:
        pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        diagnostics.append(
            Diagnostic(
                code="UVD002",
                severity="error",
                path="pyproject.toml",
                message=f"Failed to parse pyproject.toml: {exc}",
                suggestion="Fix TOML syntax errors in pyproject.toml.",
            )
        )
        return CheckResult(ok=False, files_checked=1, errors=1, warnings=0, diagnostics=diagnostics)

    project = pyproject.get("project") if isinstance(pyproject.get("project"), dict) else {}
    tool = pyproject.get("tool") if isinstance(pyproject.get("tool"), dict) else {}
    uv_cfg = tool.get("uv") if isinstance(tool.get("uv"), dict) else {}
    dep_groups = pyproject.get("dependency-groups") if isinstance(pyproject.get("dependency-groups"), dict) else {}

    project_name = project.get("name") if isinstance(project.get("name"), str) else ""
    req_python = project.get("requires-python") if isinstance(project.get("requires-python"), str) else None

    # 1. Check .python-version vs requires-python
    py_ver_file = root / ".python-version"
    if py_ver_file.is_file():
        files_checked += 1
        try:
            raw_py_ver = py_ver_file.read_text(encoding="utf-8").splitlines()[0].strip()
        except (OSError, IndexError, UnicodeDecodeError):
            raw_py_ver = ""
        parsed_ver = _parse_version_tuple(raw_py_ver)
        if parsed_ver is None and raw_py_ver:
            diagnostics.append(
                Diagnostic(
                    code="UVD003",
                    severity="warning",
                    path=".python-version",
                    message=f"Unrecognized Python version '{raw_py_ver}' in .python-version.",
                    suggestion="Use a standard version like `3.12` or `3.13`.",
                )
            )
        elif parsed_ver is not None and req_python and not _version_satisfies_spec(parsed_ver, req_python):
            diagnostics.append(
                Diagnostic(
                    code="UVD004",
                    severity="error",
                    path=".python-version",
                    message=f".python-version ({raw_py_ver}) does not satisfy requires-python='{req_python}'.",
                    suggestion="Update .python-version or widen project.requires-python in pyproject.toml.",
                )
            )

    # 2. Check deprecated [tool.uv.dev-dependencies]
    if "dev-dependencies" in uv_cfg:
        msg = "Deprecated `[tool.uv] dev-dependencies` is configured."
        if "dev" in dep_groups:
            msg = "Both `[tool.uv] dev-dependencies` and `[dependency-groups] dev` are set."
        diagnostics.append(
            Diagnostic(
                code="UVD005",
                severity="warning",
                path="pyproject.toml",
                message=msg,
                suggestion="Migrate `[tool.uv] dev-dependencies` to PEP 735 `[dependency-groups]` `dev = [...]`.",
            )
        )

    # 3. Check [tool.uv.sources] for non-portable local paths and unpinned git sources
    sources = uv_cfg.get("sources") if isinstance(uv_cfg.get("sources"), dict) else {}
    for dep_key, src_val in sources.items():
        entries = src_val if isinstance(src_val, list) else [src_val]
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            path_val = entry.get("path")
            if isinstance(path_val, str) and _is_absolute_local_path(path_val):
                diagnostics.append(
                    Diagnostic(
                        code="UVD006",
                        severity="error",
                        path="pyproject.toml",
                        message=f"tool.uv.sources.{dep_key} uses absolute local path '{path_val}'.",
                        suggestion="Use a relative path or workspace member so CI and teammates can resolve it.",
                    )
                )
            url_val = entry.get("url")
            if isinstance(url_val, str) and url_val.startswith("file://"):
                diagnostics.append(
                    Diagnostic(
                        code="UVD006",
                        severity="error",
                        path="pyproject.toml",
                        message=f"tool.uv.sources.{dep_key} uses local file:// URL '{url_val}'.",
                        suggestion="Replace local file:// URLs with relative path or registry dependencies.",
                    )
                )
            git_val = entry.get("git")
            if isinstance(git_val, str) and not any(k in entry for k in ("rev", "tag", "branch")):
                diagnostics.append(
                    Diagnostic(
                        code="UVD007",
                        severity="warning",
                        path="pyproject.toml",
                        message=f"tool.uv.sources.{dep_key} references git '{git_val}' without rev, tag, or branch.",
                        suggestion="Pin a `rev` or `tag` for reproducible builds.",
                    )
                )

    # 4. Collect declared dependencies and verify against uv.lock
    declared_deps = set(_extract_dep_names(project.get("dependencies")))
    for items in dep_groups.values():
        declared_deps.update(_extract_dep_names(items))
    declared_deps.update(_extract_dep_names(uv_cfg.get("dev-dependencies")))

    lock_path = root / "uv.lock"
    if not lock_path.is_file():
        if declared_deps:
            diagnostics.append(
                Diagnostic(
                    code="UVD008",
                    severity="warning",
                    path="uv.lock",
                    message="Dependencies are declared in pyproject.toml, but uv.lock is missing.",
                    suggestion="Run `uv lock` and commit uv.lock for reproducible installs.",
                )
            )
    else:
        files_checked += 1
        try:
            lock_data = tomllib.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
            diagnostics.append(
                Diagnostic(
                    code="UVD009",
                    severity="error",
                    path="uv.lock",
                    message=f"Failed to parse uv.lock: {exc}",
                    suggestion="Regenerate uv.lock with `uv lock`.",
                )
            )
            lock_data = None

        if isinstance(lock_data, dict):
            lock_req_py = lock_data.get("requires-python")
            if req_python and isinstance(lock_req_py, str) and lock_req_py != req_python:
                diagnostics.append(
                    Diagnostic(
                        code="UVD010",
                        severity="error",
                        path="uv.lock",
                        message=f"uv.lock requires-python='{lock_req_py}' differs from pyproject.toml '{req_python}'.",
                        suggestion="Run `uv lock` to refresh uv.lock.",
                    )
                )

            if declared_deps:
                packages = lock_data.get("package") if isinstance(lock_data.get("package"), list) else []
                locked_names = {
                    _normalize_name(pkg["name"])
                    for pkg in packages
                    if isinstance(pkg, dict) and isinstance(pkg.get("name"), str)
                }
                # Also allow self-reference removal.
                if project_name:
                    declared_deps.discard(_normalize_name(project_name))
                missing_from_lock = sorted(declared_deps - locked_names)
                if missing_from_lock:
                    diagnostics.append(
                        Diagnostic(
                            code="UVD011",
                            severity="error",
                            path="uv.lock",
                            message=f"uv.lock is missing declared dependencies: {', '.join(missing_from_lock)}.",
                            suggestion="Run `uv lock` (or `uv sync`) to update uv.lock.",
                        )
                    )

    if strict:
        diagnostics = [
            Diagnostic(
                code=d.code,
                severity="error",
                path=d.path,
                message=d.message,
                suggestion=d.suggestion,
            )
            for d in diagnostics
        ]

    errors = sum(1 for d in diagnostics if d.severity == "error")
    warnings = sum(1 for d in diagnostics if d.severity == "warning")
    return CheckResult(
        ok=(errors == 0),
        files_checked=files_checked,
        errors=errors,
        warnings=warnings,
        diagnostics=diagnostics,
    )
