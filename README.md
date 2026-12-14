# uv-doctor

Diagnose `uv` Python projects and workspaces for `.python-version` vs `requires-python` drift, stale `uv.lock` metadata or missing locked dependencies, non-portable local paths in `[tool.uv.sources]`, unpinned git sources, and deprecated `[tool.uv.dev-dependencies]` — with **zero runtime dependencies**.

## Quick Start

```bash
uvx uv-doctor
```

```bash
pip install uv-doctor
uv-doctor
```

## Checks

| Code | Severity | What it catches |
|---|---|---|
| `UVD001`–`UVD002` | `error` | Missing or invalid `pyproject.toml` |
| `UVD003`–`UVD004` | `warning`/`error` | `.python-version` unrecognized or violating `project.requires-python` |
| `UVD005` | `warning` | Deprecated `[tool.uv] dev-dependencies` (suggests PEP 735 `[dependency-groups]`) |
| `UVD006` | `error` | Absolute local path or `file://` URL in `[tool.uv.sources]` |
| `UVD007` | `warning` | Git dependency in `[tool.uv.sources]` without `rev`, `tag`, or `branch` |
| `UVD008`–`UVD011` | `warning`/`error` | Missing, unparseable, or stale `uv.lock` (`requires-python` or declared dependencies out of sync) |

## License

MIT
