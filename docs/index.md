# goldilocks-core

Give Goldilocks a crystal structure and it sets up a Quantum ESPRESSO
calculation for you. It chooses the settings, tells you why it chose each one,
and writes input files that are ready to run.

- **In:** a CIF or POSCAR file.
- **Out:** a folder with the input files, the pseudopotentials, a SLURM
  script, and a record of every setting and the reason for it.

It sets up SCF, relaxation, density of states, band structure and phonon
calculations. Treat the settings as a starting point: read the warnings, and
check convergence for your property.

## Start here

- [Install](install.md): Docker, or pip.
- [First calculation](quickstart.md): generate, check and run an input.
- [Workbench](workbench.md): do the same in your browser.

## Understand the choices

- [How settings are chosen](science.md): every setting, topic by topic, with
  the warnings you may see.
- [Pseudopotentials](pseudopotentials.md): the tables, and how to pick one.
- [mMACE](mmace-setup.md): the magnetic machine-learning model.

## Reference

- [CLI reference](cli.md): commands and options.
- [Python API](tutorial.md): use Goldilocks in a script.
- [Use from an agent](agents.md): MCP and the HTTP API.
- [Scientific conventions](conventions.md): units, formulas and override
  rules.
- [Contributing](architecture.md): code layout and development checks.

The source code is on [GitHub](https://github.com/stfc/goldilocks-core).
