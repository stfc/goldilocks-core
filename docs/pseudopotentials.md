# Pseudopotentials

A pseudopotential table is a named set of pseudopotential files (UPF) with
recommended cutoffs. Goldilocks picks a table for you; this page explains the
choice and how to change it.

## Choose a table

**Default.** Goldilocks picks the `efficiency` table for your functional
(PBEsol by default):

- PseudoDojo, unless the structure holds a lanthanide or an actinide;
- SSSP for lanthanides and actinides. PseudoDojo's lanthanide files freeze the
  4f electrons for trivalent ions, and it has no actinides;
- the fully relativistic table when `spin_orbit_coupling` is on.

It picks by these rules, not by what you have installed. The default assets
include `pseudodojo-pbesol-efficiency-sr` only; `goldilocks assets install
all` installs every table.

| Provider | Functionals | Relativistic |
| --- | --- | --- |
| PseudoDojo 0.4 | PBEsol, PBE, LDA | Scalar (`-sr`) for all three; fully relativistic (`-fr`) for PBEsol and PBE |
| PseudoDojo 0.4 lanthanides | PBE | Scalar |
| SSSP 1.3.0 | PBE, PBEsol | Scalar |

`goldilocks capabilities --json` lists every table, with the elements it
covers, under `pseudopotential_tables`.

**Spin-orbit coupling.** With `spin_orbit_coupling=true` and no pinned table,
Goldilocks takes the fully relativistic table of the same provider,
functional and accuracy: fcc Pb under PBEsol goes from
`pseudodojo-pbesol-efficiency-sr` to `pseudodojo-pbesol-efficiency-fr`.
Nothing else needs setting. No registered table is fully relativistic for
lanthanides, actinides or LDA, so spin-orbit coupling cannot run there.

**Pin a table.** Set `pseudo_table_id` to use a particular table:

```bash
goldilocks run my_structure.cif --set pseudo_table_id=sssp-pbesol-efficiency-sr --out my-run
```

Install the table first (`goldilocks assets install all`), or add
`--fetch-missing`. A pinned table is never changed. It must match the functional, accuracy,
relativistic treatment and elements, or the run is refused with the reason.
Pinning the scalar table with spin-orbit coupling on, for example, says:
`relativistic treatment is scalar, requested full; matching tables:
pseudodojo-pbesol-efficiency-fr`. A fully relativistic table alone does not
turn spin-orbit coupling on.

Limits today:

- Only `efficiency` tables can be used. `precision` tables are registered but
  refused, pinned or not.
- SSSP's PBEsol tables reuse PBE cutoffs and were not tested with SSSP's
  convergence protocol.
- `pseudodojo-pbe-lanthanides-sr` is registered but never selected, because
  lanthanides need SSSP.
- You cannot use your own UPF files; only registered tables.

In the Workbench, the table menu lists the tables that cover every element of
your structure for the chosen functional. Changing the functional clears a
pinned table.

## Install and select it

This installs the fully relativistic PBEsol table and asks for spin-orbit
coupling, which selects it:

```bash
goldilocks assets install pseudodojo-pbesol-efficiency-fr
goldilocks explain my_structure.cif --set spin_orbit_coupling=true
```

Check an installed table:

```bash
goldilocks assets status pseudodojo-pbesol-efficiency-fr
goldilocks assets verify pseudodojo-pbesol-efficiency-fr
```

The status is `installed`, `missing` or `corrupt`; `assets install` repairs a
corrupt one. `verify` checks the files, not their accuracy.

If a run needs a table that is not installed, `goldilocks run` stops and
names it. Add `--fetch-missing` to install it instead.

## Cutoffs

The input gets the largest wavefunction and charge-density cutoffs among the
structure's elements, from the table. PseudoDojo publishes only a
wavefunction cutoff (Goldilocks uses its "high" hint), so for its tables the
charge-density cutoff is 4 × `ecutwfc`, with the notice
`cutoffs.ecutrho_derived_from_dual`. SSSP publishes both.

Neither is a convergence test for your structure. Test both cutoffs, or set
`ecutwfc_ry` and `ecutrho_ry`.

## Where files are stored

Assets live in `~/.local/share/goldilocks/assets`, or
`$XDG_DATA_HOME/goldilocks/assets`, or wherever `GOLDILOCKS_ASSET_ROOT`
points. A table sits in `pseudopotentials/<table-id>/<version>/`. Treat the
files as read-only and manage them with `goldilocks assets`.

A bundle copies the UPF files it needs into `pseudo/`, and records each by
table id and SHA-256, never by your local path.

## Licences and citations

UPF files keep their upstream licences; Goldilocks' BSD licence does not
cover them.

- [PseudoDojo](https://www.pseudo-dojo.org/): CC BY 4.0, as the project
  states in its
  [README](https://github.com/abinit/pseudo_dojo/blob/404896295771/README.md#license).
  Cite van Setten et al., _Computer Physics Communications_ 226, 39–54
  (2018). Goldilocks downloads an unmodified copy from PSDI
  ([record 8gc82-qm928](https://data-collections.psdi.ac.uk/records/8gc82-qm928)).
- [SSSP 1.3.0](https://archive.materialscloud.org/records/rcyfm-68h65): cite
  Prandini et al., _npj Computational Materials_ 4, 72 (2018), and the data
  record. Its files come from several families with their own licences (GBRV
  under GPL-3.0, for example): read its
  [`LICENSE.txt`](https://archive.materialscloud.org/records/rcyfm-68h65/files/LICENSE.txt?download=1)
  before you redistribute them.

Every bundle with UPF files also holds the table's licence file as
`licences/<table-id>.txt`, and names it in `CITATIONS.md`.
