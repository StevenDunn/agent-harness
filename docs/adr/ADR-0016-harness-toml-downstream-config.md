# ADR-0016: Additive-Only `.harness.toml` Downstream Extension Point

- **Status:** Accepted
- **Date:** 2026-12-29

## Context
Downstream repositories generated from `agent-harness` receive updates to `scripts/verify.py` via Copier (`scripts/fleet_sync.py` / `copier update`). Today, if a downstream repository needs to validate additional project-specific JSON/TOML config files, skip additional build/vendor directories during static walks, or run language/stack-specific gates (such as `go test ./...`, `npm run lint`, or custom schema checks), engineers must edit `scripts/verify.py` directly. Modifying a template-managed engine file introduces 3-way merge conflicts on every subsequent Fleet Copier Sync release and couples repository-specific workflows to the shared verification engine.

## Decision
Introduce an optional, strictly **additive-only** `.harness.toml` configuration file at the repository root, parsed by `scripts/verify.py` using Python 3.12 stdlib `tomllib` (preserving `ADR-0015`) and protected under `_skip_if_exists` in `copier.yaml`:

1. **Engine vs. Configuration Separation:** `scripts/verify.py` remains 100% template-owned and overwrite-safe during `copier update`; downstream repositories customize verification behavior exclusively in `.harness.toml`.
2. **Additive-Only Security Invariant:** `.harness.toml` may only **add** extra skip directories (`[verify].extra_skip_dirs`), extra JSON/TOML config paths (`[verify].extra_json_configs`, `[verify].extra_toml_configs`), and additional verification gates (`[[verify.extra_gates]]` with `name`, exec-style `command: list[str]`, optional `scope` in `{"hook", "unit", "integration"}` defaulting to `"unit"`, and optional `required_tool`). It **cannot** disable, bypass, or weaken any built-in security, secret-scanning, FinOps, or compliance gate.
3. **Fail-Closed Schema & Execution:**
   - Unknown keys, malformed TOML, wrong types, or empty `command` lists fail closed with an actionable diagnostic and exit code `1`.
   - Every `[[verify.extra_gates]]` command executes via `subprocess.run(argv, shell=False)` (never `shell=True`) and uses the same `required_tool` local `[skip]` / CI `VERIFY_STRICT_TOOLS=true` semantics as built-in gates.
   - Absence of `.harness.toml` is valid and resolves to empty defaults for full backwards compatibility.

## Consequences
- **Positive:** Downstream repositories extend `scripts/verify.py` cleanly without ever editing `scripts/verify.py`, eliminating Fleet Copier Sync merge conflicts while preserving fail-closed security guarantees and zero third-party dependencies.
- **Negative / Trade-offs:** Adds a small, strictly validated TOML schema to `scripts/verify.py` and starter `.harness.toml` under `_skip_if_exists`.
