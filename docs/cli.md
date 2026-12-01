# CLI reference

Every command and option of `goldilocks`. To install it, see
[Install](install.md); for a walk-through, see [First
calculation](quickstart.md). In a source checkout, put `uv run` in front of
each command. `goldilocks <command> --help` prints the full syntax.

## Commands

| Command | What it does |
| --- | --- |
| `goldilocks run my_structure.cif --out my-run` | Generate the input files and write them to a new folder |
| `goldilocks explain my_structure.cif` | Show every decision and its source, without writing files |
| `goldilocks inspect my_structure.cif` | Show the structure Goldilocks read, with its site labels |
| `goldilocks magnetic-orderings my_structure.cif` | List candidate magnetic orderings |
| `goldilocks settings` | List every setting you can change |
| `goldilocks capabilities` | List codes, tasks, settings, tables, HPC profiles, models and warnings |
| `goldilocks models --json list` | List the installed models |
| `goldilocks assets install default` | Install models and pseudopotential tables |
| `goldilocks examples path` | Print the folder of the bundled example structures |
| `goldilocks serve http` | Start the Workbench and the HTTP API |
| `goldilocks serve mcp` | Start the MCP server for AI assistants |

## run and explain

`run` and `explain` take the same options:

| Option | What it does |
| --- | --- |
| `structure` | The CIF or POSCAR file |
| `--task {scf_single_point,dos,band,relax,vc-relax,phonon,relax-phonon,vc-relax-phonon}` | The calculation; default `scf_single_point` |
| `--set KEY=VALUE` | Change one setting; repeat it for more |
| `--config FILE.toml` | Read settings from a TOML file of `KEY = VALUE` lines |
| `--hpc NAME` | The HPC profile; optional while only one is installed (`scarf`, today) |
| `--code NAME` | The code; only `quantum_espresso` exists |
| `--fetch-missing` | Install a missing pseudopotential table instead of stopping |
| `--json` | Print JSON instead of text |
| `-o`, `--out PATH` | `run` only: write a new folder, or a `.zip` file |

The tasks:

| Task | What runs |
| --- | --- |
| `scf_single_point` | One SCF |
| `relax`, `vc-relax` | Relax the atoms, or the atoms and the cell |
| `dos` | SCF, a denser NSCF, then `dos.x` |
| `band` | SCF, a bands run along a high-symmetry path, then `bands.x` |
| `phonon` | SCF, then phonons: `ph.x`, `q2r.x`, and `matdyn.x` for the phonon DOS and dispersion |
| `relax-phonon`, `vc-relax-phonon` | The same, after a relaxation |

`explain` prints each decision with its source. When `run` would refuse, it
prints a `blocked:` line with the cause and a `try:` line with the `--set`
that fixes it; `explain` still succeeds. `run` prints the same lines and
stops.

## Output

| You pass | You get |
| --- | --- |
| `--out my-run` | A new folder |
| `--out my-run.zip` | A ZIP file with the same contents |
| nothing | A preview: each file's name and size. Nothing is written |

Goldilocks never overwrites: the folder or file must not exist.

The folder holds the input files, `pseudo/`, `licences/`, `submit.sh`,
`goldilocks.json` (every setting with its source, and the warnings),
`README.md` (how to run it) and `CITATIONS.md`.

With `--json`, a command that succeeds prints one JSON document on stdout;
anything else printed while it runs goes to stderr. A command that fails or
refuses exits with an error, writes nothing to stdout, and prints the message
on stderr. To read a refusal as JSON, run `explain --json` and look at
`blocking`.

| Command | JSON keys |
| --- | --- |
| `explain --json` | `records`, `warnings`, `blocking`, `layout` |
| `run --json` (preview) | `files`, `records`, `warnings`, `layout` |
| `run --json --out ...` | `files`, `kind`, `path` |

`blocking` lists what `run` would refuse, each with a `code`, a `message`
and `remedies` (settings that fix it). `layout` groups the records by step.

## Settings

Every scientific setting goes through `--set KEY=VALUE` or `--config`; there
are no per-setting flags.

```bash
goldilocks settings
goldilocks run my_structure.cif --set functional=PBE --set 'k_grid=[6,6,6]' --out my-run
goldilocks run my_structure.cif --task dos --set 'steps.nscf.k_grid=[20,20,20]' --out my-dos
```

The PBE table is not in the `default` assets: install `all`, or add
`--fetch-missing`.

- Quote values with brackets or braces, so the shell leaves them alone.
  Arrays and objects must be valid JSON.
- Numbers must be finite: `inf`, `nan` and `1e999` are refused.
- `steps.<step>.KEY` sets one step of the task. [Override
  precedence](conventions.md#override-precedence) gives the rules.
- [How settings are chosen](science.md) explains each setting, topic by
  topic.

A `--config` file holds the same pairs:

```toml
functional = "PBE"
k_grid = [6, 6, 6]

[steps.nscf]
k_grid = [20, 20, 20]
```

## Magnetic orderings

```bash
goldilocks magnetic-orderings my_structure.cif
goldilocks magnetic-orderings my_structure.cif --rank-with-mmace --json
goldilocks run my_structure.cif --set magnetic_ordering=afm-2 --out my-afm2
```

The first command lists `fm` and the antiferromagnetic (`afm-<n>`) and
ferrimagnetic (`fim-<n>`) candidates, at most 16 of each kind. `--rank-with-mmace` ranks them by
mMACE energy; without mMACE it lists them unranked, with a warning. Each
candidate's `overrides` generate it. See
[Magnetism](science.md#magnetic-orderings).

## Assets

```bash
goldilocks assets install default
goldilocks assets status default
goldilocks assets verify default
```

Each takes a profile (`default` or `all`), a model id such as
`models/qrf-kpoints`, or a table id such as `sssp-pbe-efficiency-sr`.
`install` downloads only what is missing, and repairs a damaged install.
[Install](install.md#models-and-pseudopotential-tables) lists the profiles.

## Serve

```bash
goldilocks serve http
goldilocks serve mcp
```

| Command | Options |
| --- | --- |
| `serve http` | `--host` (default 127.0.0.1), `--port` (default 8000), `--static-root DIR` |
| `serve mcp` | `--transport {stdio,streamable-http}`, `--host`, `--port` (default 8001), `--publish-root DIR` |

`serve http` serves the Workbench at http://127.0.0.1:8000 and needs the
`http` extra. `serve mcp` needs the `mcp` extra. [Use from an
agent](agents.md) covers both APIs, and their security.

## Submit and resume a phonon job

A phonon task's `submit.sh` runs every step in one job, and stops pw.x or
ph.x cleanly at 95% of the walltime. It checks each step, and stops with a
`goldilocks:` line on stderr when one did not finish.

If ph.x did not finish every q-point, the message says why and prints the
command that resumes the job at the ph step:

```bash
sbatch --export=ALL,GOLDILOCKS_FROM_STEP=ph submit.sh
```

ph.x continues from the data it saved. The steps before it are skipped, so
the relaxation does not run again.

- `GOLDILOCKS_FROM_STEP` must be one of the job's steps, which `submit.sh`
  lists in `goldilocks_steps`.
- `GOLDILOCKS_FROM_STEP=dispersion` reruns only the dispersion, for example
  after you edit `dispersion.in` for another `k_path_distance`.
- A plain `sbatch submit.sh` starts again from the first step, and deletes
  ph.x's old data first.
- A pw.x step stopped by the timer cannot resume: raise `walltime_h` and
  start again.

## Environment variables

| Variable | What it does |
| --- | --- |
| `GOLDILOCKS_ASSET_ROOT` | Where models and tables are stored. Default `~/.local/share/goldilocks/assets`, or `$XDG_DATA_HOME/goldilocks/assets` |
| `GOLDILOCKS_MMACE_DEVICE` | `cpu` (default) or `cuda`, for mMACE |
| `GOLDILOCKS_MMACE_MAX_ATOMS` | The largest structure mMACE runs on; default 200 |
| `GOLDILOCKS_MACE_BACKBONE` | A path to another copy of the mMACE checkpoint |
| `GOLDILOCKS_FROM_STEP` | In `submit.sh` of a phonon task: the step to start at |
