# Scientific conventions

Units, formulas, and the rules that decide which value wins. For how each
setting is chosen, see [How settings are chosen](science.md).

## Units

| Quantity | Unit | Settings |
| --- | --- | --- |
| k-point, q-point and path spacing | 1/Å, with 2π included | `k_distance`, `q_distance`, `dos_q_distance`, `k_path_distance` |
| Energy cutoffs | Ry | `ecutwfc_ry`, `ecutrho_ry` |
| Smearing width | Ry | `degauss` |
| SCF and energy thresholds | Ry | `conv_thr`, `etot_conv_thr` |
| Force threshold | Ry/Bohr | `forc_conv_thr` |
| Hubbard U | eV | `u_by_element` |
| DOS energy step and window | eV | `delta_e`, `emin`, `emax` |
| Walltime | hours | `walltime_h` |
| Phonon frequencies | cm⁻¹ | in `pwscf.phdos` and `pwscf.freq` |

Energies follow Quantum ESPRESSO's Rydberg convention: 1 Ha = 2 Ry.

## K-point spacing and shifts

`k_distance` uses reciprocal lattice vectors with the 2π factor, as
aiida-quantumespresso does. For each reciprocal vector `b_i`:

```text
N_i = max(1, ceil(round(L_i / k_distance, 5)))   along a periodic lattice vector
N_i = 1                                          along a vacuum axis
```

`L_i` is the longest `|b_j|` among the vectors that the crystal's point group
mixes with `b_i`, `b_i` included. Related directions therefore get the same
count, the larger one. Rounding to five decimals avoids noise at integer
boundaries.

A vacuum axis is a lattice vector with an atom-free gap wider than 5 Å. An
explicit `k_grid` is written as given.

The mesh is Γ-centred (`shift` `[0,0,0]`) unless you set `shift`. In Quantum
ESPRESSO's `K_POINTS automatic`, a shift of 1 moves that axis by half a step.

A phonon task's q-mesh (`q_distance`) and phonon-DOS mesh (`dos_q_distance`)
follow the same formula.

## Band path spacing

Each segment of a band path, of length `L`, takes

```text
n = max(1, ceil(round(L / k_path_distance, 5)))
```

equal steps, so no step is longer than `k_path_distance`. The default is
0.025 Å⁻¹ (aiida-quantumespresso's `bands.yaml`); the lower bound is
0.001 Å⁻¹.

## Defaults

| Setting | Default |
| --- | --- |
| Code and task | Quantum ESPRESSO, `scf_single_point` |
| Functional | `PBEsol` |
| Pseudopotentials | The `efficiency` table for the functional (see [Pseudopotentials](pseudopotentials.md)) |
| Occupations | Smearing (`cold`, 0.01 Ry) unless the structure is a confirmed insulator |
| k-point spacing | The `qrf-kpoints` model's median (the phonon tasks: its lower interval end); without the model, 0.15 Å⁻¹ (metal or unknown) or 0.30 Å⁻¹ (insulator) |
| `conv_thr` | Number of atoms × 0.2e-9 Ry |
| `etot_conv_thr` | Number of atoms × 1e-5 Ry |
| `mixing_beta`, `electron_maxstep` | 0.4, 80 |
| `forc_conv_thr` | 1e-3 Ry/Bohr; 1e-4 Ry/Bohr in the phonon tasks |
| Band path | `k_path_distance` 0.025 Å⁻¹, three times the occupied bands |
| Phonons | `q_distance` 0.3 Å⁻¹, `asr` `simple`, `dos_q_distance` 0.10 Å⁻¹ |
| Walltime | The partition's maximum (set `walltime_h`) |

`conv_thr` for silicon's 8-atom cell is therefore 1.6e-9 Ry.

Only the `efficiency` pseudopotential tier can be used today. Pinning a
`precision` table is refused.

## Override precedence

You set a value with `--set KEY=VALUE`, a `--config` file, the Workbench, or
`overrides` over HTTP, MCP or Python. The rules are the same everywhere.

- **Your value wins.** For each setting, the order is: your value (`human`),
  then a model (`ml`), then an AI assistant's suggestion (`llm`), then a rule
  (`heuristic`). `goldilocks settings` shows which of these each setting can
  use.
- **Each setting reaches the steps that read it.** In a multi-step task, a
  setting given without a step reaches every step that reads it. A
  `dos` task's `k_grid`, for example, sets both the SCF and the NSCF step, and
  a notice says so.
- **`steps.<step>.KEY` sets one step only**, and wins over the plain key for
  that step: `--task dos --set 'steps.nscf.k_grid=[30,30,30]'`. In a
  `--config` file, a `[steps.nscf]` table does the same.
- **System and job settings are set once per task**: the functional,
  cutoffs, magnetism, and `partition`, `nodes`, `ntasks`, `walltime_h`,
  `account`. `steps.<step>.` is refused for them.
- **A setting no step of the task reads is refused**, such as `press` on an
  SCF.
- **Explicit beats derived.** `k_grid` beats `k_distance`, and `k_index`
  beats `k_distance`. `q_grid` beats `q_distance`. A notice says when you
  gave both.
- **Protocol defaults are not yours.** Some steps start from published
  protocols (aiida-quantumespresso): the DOS task's NSCF step (0.10 Å⁻¹,
  `tetrahedra_opt`), the band task's bands step, and the phonon tasks. They
  read `heuristic`, and each value you set replaces one of them.

The steps of each task:

| Task | Steps |
| --- | --- |
| `scf_single_point` | `scf` |
| `relax`, `vc-relax` | `relax` or `vc-relax` |
| `dos` | `scf`, `nscf`, `dos` |
| `band` | `scf`, `bands`, `bands_x` |
| `phonon`, `relax-phonon`, `vc-relax-phonon` | `scf`, `relax` or `vc-relax`, then `ph`, `q2r`, `phonon_dos`, `dispersion` |

## Relativistic modes

The relativistic treatment is not a setting. It follows
`spin_orbit_coupling`:

| `spin_orbit_coupling` | Treatment | Input |
| --- | --- | --- |
| false (default) | Scalar relativistic | Collinear `nspin = 2` when spin-polarized |
| true | Fully relativistic | `noncolin = .true.`, `lspinorb = .true.` |

A pinned table must match the treatment. A fully relativistic table alone
does not turn spin-orbit coupling on. `tot_magnetization` belongs to
collinear runs only, so it is refused with spin-orbit coupling.
