# First calculation

Generate a Quantum ESPRESSO input for silicon, check it, and run it. For the
same steps in a browser, see [Workbench](workbench.md); in Python, see
[Python API](tutorial.md).

## 1. Install

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install goldilocks-core
goldilocks assets install default
```

The first two lines make a virtual environment; activate it again in each new
terminal. The last command downloads the models and the default
pseudopotential table, once. [Install](install.md) has the other ways, including Docker.

## 2. Generate an input

```bash
goldilocks run "$(goldilocks examples path)/Si.cif" --out si-run
```

Use your own CIF or POSCAR in place of the bundled silicon when you are
ready. The output folder must be new; Goldilocks never overwrites one.

`si-run/` holds:

| File | What it is |
| --- | --- |
| `scf.in` | The Quantum ESPRESSO input. A multi-step task has one input per step, such as `scf.in`, `nscf.in` and `dos.in` |
| `pseudo/` | The pseudopotential files |
| `licences/` | The pseudopotential table's licence |
| `submit.sh` | A SLURM script that runs every step and checks each one finished |
| `goldilocks.json` | Every setting, where it came from, and the warnings |
| `README.md` | How to run the folder on a cluster, step by step |
| `CITATIONS.md` | What to cite: the pseudopotentials, each model used, and any published method |

## 3. Check the settings

Read the `warnings` list in `si-run/goldilocks.json`, and open `si-run/scf.in`. Check the
k-point grid, cutoffs, occupations and spin settings against what you know
about your material.

To see every decision and why, without writing files:

```bash
goldilocks explain "$(goldilocks examples path)/Si.cif"
```

To choose a setting yourself, use `--set`:

```bash
goldilocks run "$(goldilocks examples path)/Si.cif" --set 'k_grid=[4,4,4]' --out si-grid-4
```

Array values are JSON; quote them so the shell leaves the brackets alone. The
4×4×4 grid only shows how to override; it is not converged for silicon.
`goldilocks settings` lists every setting, and [How settings are
chosen](science.md) explains them.

## 4. Run Quantum ESPRESSO

On your own machine, with Quantum ESPRESSO installed, run `pw.x` from inside
the folder, so it finds `./pseudo`:

```bash
cd si-run
pw.x -in scf.in > scf.out
```

Check in `scf.out` that the SCF converged.

On a cluster, copy the folder there and submit the script from inside it:

```bash
cd si-run
sbatch submit.sh
```

`submit.sh` stops with a `goldilocks:` message if a step did not finish, so an
SCF that did not converge fails the job. Two settings are worth giving when
you generate a folder for a cluster:

- `--set walltime_h=12`, or what the run needs. Otherwise the job asks for
  the longest time the partition allows (168 h on SCARF) and queues slowly.
- `--set account=<your project code>`, if your cluster needs one.

`submit.sh` is written for STFC's SCARF, the only cluster Goldilocks knows.
On another SLURM cluster, edit its `#SBATCH` lines and its `module load` line
first.

## Next

- [How settings are chosen](science.md): what each setting means, and where
  the choice is weak.
- [Pseudopotentials](pseudopotentials.md): change the functional or the table.
- [CLI reference](cli.md): every command and option.
