---
name: use-goldilocks
description: Use goldilocks-core quickly for DFT input recommendation workflows. Trigger when running or scripting recommendations, extracting parameters from structures, generating or publishing Quantum ESPRESSO inputs (SCF, DOS, band structure, relaxation, phonons), listing magnetic orderings, or manually writing inputs from Goldilocks-selected records.
---

# Use Goldilocks

goldilocks-core recommends DFT settings for a crystal structure and writes
Quantum ESPRESSO inputs (`quantum_espresso`, the only code) for eight tasks:
`scf_single_point` (scf), `dos` (scf, nscf, `dos.x`), `band` (scf, `pw.x`
along a high-symmetry path, `bands.x`), `relax`, `vc-relax`, and the phonon
tasks `phonon`, `relax-phonon` and `vc-relax-phonon` (an scf, relax or
vc-relax, then `d3hess.x` under DFT-D3, `ph.x` on a q-point mesh, `q2r.x`,
and `matdyn.x` for the phonon DOS and for the dispersion along the band
task's path). It also lists a structure's candidate magnetic orderings,
optionally ranked by mMACE. It prepares inputs; it does not run DFT.

Install the runtime assets once with `goldilocks assets install default`: the
k-point model, the metallicity and magnetism classifiers and the default
pseudopotential table, `pseudodojo-pbesol-efficiency-sr`. Without the models,
those decisions fall back to heuristics. `goldilocks assets install <table-id>`
installs another table, and `--fetch-missing` on `explain` or `run` installs a
missing pseudopotential table and nothing else. HTTP and MCP requests never
install anything.

## Progressive disclosure

- `references/workflows.md` — Python, CLI, HTTP, and MCP workflows.
- `references/qe-scf-template.md` — mechanical QE SCF template for manually
  writing an input from trusted records.

Pair with `use-uv` for execution and `dft-basics` for physics-bearing choices.

## Pipeline

```text
normalize_structure -> advise -> check -> generate -> render_submission -> to_bundle_input -> publish
```

`advise` decides every record and never raises for one it cannot decide
(`Unavailable`/`Blocked`); `check` lists the `blocking` findings; `generate`
raises `AdviceIncomplete` on a report that is not `ok`. Each task has five
service functions, `advise`, `check`, `generate`, `render_submission` and
`to_bundle_input`, suffixed `_dos`, `_band`, `_relax` or `_phonon` for those
tasks (the three phonon tasks share one set, `advise_phonon(..., task=...)`);
`goldilocks_core.service.TASK_PHASES[task]` holds them by task name, with the
task bound.

## Inputs to identify

1. Structure: a file path (CLI, Python `PathStructureSource`), file text
   (HTTP/MCP `structure_content`, never a path), or a `pymatgen.Structure`.
2. Task (`--task`/`task`) and HPC profile (`--hpc`/`hpc`, from
   `capabilities`' `hpc_profiles`; optional when exactly one is installed).
3. Overrides: only values the user gave, since each is recorded as the
   user's choice (source `human`). Keys are `goldilocks settings` (the
   `settings[].key` of `capabilities`) and the overridable facts `is_metal`,
   `is_magnetic` and `needs_correlation`; `steps.<step>.<key>` sets one step.
   Pass them as `--set KEY=VALUE` or `--config FILE.toml`, as HTTP/MCP
   `overrides`, or to `build_overrides(assignments, task=...)` in Python.
   `pseudo_table_id` pins a registered table; only `efficiency` tables are
   accepted, and own UPF files are not supported.
4. Output: CLI `--out DIR` or `--out FILE.zip`; HTTP `POST /run` with
   `"respond_with": "archive"` for a ZIP; MCP `run` with `bundle_name` on a
   server started with `--publish-root DIR`; Python `bundle.publish`.

## Canonical entry points

```python
from goldilocks_core.inputs.hpc import load_hpc_profile
from goldilocks_core.inputs.structure import PathStructureSource, normalize_structure
from goldilocks_core.service import advise, check, generate

structure = normalize_structure(PathStructureSource("structure.cif")).structure
hpc = load_hpc_profile("scarf")

advice = advise(structure, hpc=hpc)
report = check(advice)
if report.ok:
    steps = generate(advice, report)
```

```bash
uv run goldilocks capabilities --json
uv run goldilocks inspect STRUCTURE --json
uv run goldilocks explain STRUCTURE --task band --json
uv run goldilocks run STRUCTURE --task band --out RUN_DIR --json
uv run goldilocks explain STRUCTURE --task relax-phonon --json
uv run goldilocks magnetic-orderings STRUCTURE --rank-with-mmace --json
```

HTTP (`goldilocks serve http`) routes: `GET /capabilities`, `POST /inspect`,
`POST /explain`, `POST /run`, `POST /magnetic-orderings`, the ranking jobs
`POST /magnetic-orderings/rank`, `GET /magnetic-orderings/rank/{job_id}`
(poll at least every 120 s) and `DELETE /magnetic-orderings/rank/{job_id}`,
plus `GET /health`, `GET /ready` and `GET /openapi.json`.

MCP tools: `capabilities`, `inspect_structure`, `magnetic_orderings`,
`explain` and `run`, served by `goldilocks serve mcp` over stdio or with
`--transport streamable-http`. Arguments are flat: `structure_content`,
`task`, `hpc`, `overrides`. The MCP `run` tool returns the file list,
records, warnings and layout, never file contents.

Both transports answer a failure with `{"error": {"kind", "message",
"details"}}`. A refused `run` has kind `advice_incomplete` and
`details.findings`, each with `remedies`: override patches that resolve it
(`null` clears a key). Apply the one the user chooses, then `explain` again.

## Completion check

For prepared input data, report the structure, functional, code and task,
k-grid and shift, pseudopotentials and cutoffs, smearing, spin/SOC,
convergence controls, for a `band` task the path (`k_path`: its
`lattice_type`, `n_kpoints` and `primitive_cells`, above 1 for folded bands),
for a phonon task the q-point mesh (`q_sampling`: `mesh`, `n_irr_q`, `work`),
the first step's k-mesh raised against it, any FFT grid written for ph.x
(`fft_grid.written`), the dispersion path (`k_path`: its `lattice_type` and
`n_kpoints`) and the `blocking` findings, every warning as it is, generated
paths, and publication path. A stopped phonon job resumes with
`sbatch --export=ALL,GOLDILOCKS_FROM_STEP=ph submit.sh`.
