# Python API

Generate inputs from a script. First [install Goldilocks and its
assets](install.md#pip). Run the examples in order in one Python session, or
save them as a script.

The steps are the same as on the command line: **advise** (decide every
setting), **check** (find what would stop the run), **generate** (write the
inputs), then **publish** (write the folder).

## Generate inputs

```python
from goldilocks_core.examples.structures import structure
from goldilocks_core.inputs.hpc import load_hpc_profile
from goldilocks_core.inputs.structure import PathStructureSource, normalize_structure
from goldilocks_core.service import advise

source = PathStructureSource(structure("Si.cif"))
normalized = normalize_structure(source)
silicon = normalized.structure
hpc = load_hpc_profile("scarf")

advice = advise(silicon, hpc=hpc)
```

Replace `structure("Si.cif")` with the path to your own CIF or POSCAR.
`load_hpc_profile` loads the same profiles `--hpc` names. `advise()` never
raises for a decision it cannot make; it marks it instead, so you can look
before you generate anything.

## Read a recommendation

Each decision is `Resolved` (with a value), `Unavailable` (with a reason) or
`Blocked` (by another decision):

```python
from goldilocks_core.resolution import Resolved

functional = advice.system.functional
if isinstance(functional, Resolved):
    print(functional.value, functional.source)

k_sampling = advice.step.kpoints.k_sampling
if isinstance(k_sampling, Resolved):
    print(k_sampling.value.mesh)
```

`source` is `human`, `ml`, `llm` or `heuristic` (see [Read a
recommendation](science.md#read-a-recommendation)). `advice.records()` returns
every decision at once, and `advice.warnings()` every warning.

## Choose settings yourself

`build_overrides` checks your settings the same way `--set` does. Name the
task, since each setting reaches the steps of that task that read it:

```python
from goldilocks_core.set_overrides import build_overrides

assignments = {"k_grid": (4, 4, 4)}
overrides = build_overrides(assignments, task="scf_single_point")
advice = advise(silicon, hpc=hpc, overrides=overrides)

k_sampling = advice.step.kpoints.k_sampling
if isinstance(k_sampling, Resolved):
    print(k_sampling.value.mesh, k_sampling.source)
```

The mesh is now `(4, 4, 4)`, with source `human`. `goldilocks settings` lists
every key.

## Check, then generate

`check()` finds what would stop the run. Each finding has a `message` and
`remedies`: override patches that fix it (`None` clears an override).
`generate()` refuses a report that is not `ok`.

```python
from goldilocks_core.service import check, generate
from goldilocks_core.steps import default_shared_context

report = check(advice)
if not report.ok:
    for finding in report.blocking:
        print("blocked:", finding.message)
        for remedy in finding.remedies:
            print("  try overrides:", remedy)
else:
    ctx = default_shared_context()
    steps = generate(advice, report, ctx=ctx)
    print([step.name for step in steps])
```

## Choose an output

```python
from goldilocks_core.bundle import ArchiveOutput, DirectoryOutput, bundle_files, publish
from goldilocks_core.service import render_submission, to_bundle_input

script = render_submission(advice, hpc, "quantum_espresso", steps)
bundle_input = to_bundle_input(
    advice,
    steps,
    script,
    ctx,
    code="quantum_espresso",
    hpc=hpc,
    assignments=assignments,
    source=normalized.source,
)
```

The keywords describe the request, which `goldilocks.json` records.

| Call | Result |
| --- | --- |
| `bundle_files(bundle_input)` | The files, in memory |
| `publish(bundle_input, DirectoryOutput("si-run"))` | A new folder |
| `publish(bundle_input, ArchiveOutput("si-run.zip"))` | A ZIP file with the same contents |

`publish` never overwrites; it returns the path and the files written.

## Inspect structures

```python
inspection = normalize_structure(source).inspection
print(inspection["structure"]["reduced_formula"])
print(inspection["canonical_cif"])
```

## Multi-step tasks

The `dos`, `band` and phonon tasks run several steps. Each has its own five
functions, named after the task: `advise_dos`, `check_dos`, `generate_dos`,
`render_submission_dos` and `to_bundle_input_dos`, and the same for `band`.
The phonon tasks share `advise_phonon` ... `to_bundle_input_phonon`, with a
`task` argument. `TASK_PHASES` in `goldilocks_core.service` holds every
task's functions by name.

### Density of states

```python
from goldilocks_core.service import (
    advise_dos,
    check_dos,
    generate_dos,
    render_submission_dos,
    to_bundle_input_dos,
)

dos_assignments = {"steps.nscf.k_grid": (12, 12, 12), "delta_e": 0.05}
dos_overrides = build_overrides(dos_assignments, task="dos")
dos_advice = advise_dos(silicon, hpc=hpc, overrides=dos_overrides)
dos_report = check_dos(dos_advice)
if dos_report.ok:
    dos_steps = generate_dos(dos_advice, dos_report, ctx=ctx)
    dos_script = render_submission_dos(dos_advice, hpc, "quantum_espresso", dos_steps)
    dos_bundle = to_bundle_input_dos(
        dos_advice,
        dos_steps,
        dos_script,
        ctx,
        code="quantum_espresso",
        hpc=hpc,
        assignments=dos_assignments,
        source=normalized.source,
    )
    print([step.name for step in dos_steps])
```

The steps are `scf`, `nscf` and `dos`. `steps.nscf.k_grid` sets the NSCF mesh
only; `delta_e` is a `dos.x` setting. A plain `k_grid` would set both pw.x
steps.

### Band structure

```python
from goldilocks_core.service import (
    advise_band,
    check_band,
    generate_band,
    render_submission_band,
)

band_overrides = build_overrides({"k_path_distance": 0.05}, task="band")
band_advice = advise_band(silicon, hpc=hpc, overrides=band_overrides)
band_report = check_band(band_advice)
if band_report.ok:
    band_steps = generate_band(band_advice, band_report, ctx=ctx)
    band_script = render_submission_band(
        band_advice, hpc, "quantum_espresso", band_steps
    )
    print([step.name for step in band_steps])

k_path = band_advice.records()["k_path"]
if isinstance(k_path, Resolved):
    print(k_path.value.lattice_type, k_path.value.n_kpoints)
    print(k_path.value.primitive_cells)
```

The steps are `scf`, `bands` and `bands_x` (a collinear spin-polarized run has
`bands_x_up` and `bands_x_down`). The bundled `Si.cif` is diamond's 8-atom
conventional cell, so `primitive_cells` is 4 and the bands are folded. See
[Band structure](science.md#band-structure).

### Phonons

`advise_phonon(silicon, task="relax-phonon", hpc=hpc, overrides=...)`
advises a phonon task; `task` is `phonon`, `relax-phonon` or
`vc-relax-phonon`, and the overrides come from `build_overrides(...,
task="relax-phonon")`. `check_phonon`, `generate_phonon`,
`render_submission_phonon` and `to_bundle_input_phonon` take the advice it
returns. See [Phonons](science.md#phonons).
