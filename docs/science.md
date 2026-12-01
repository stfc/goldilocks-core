# How settings are chosen

Goldilocks gives you a well-informed starting point for a Quantum ESPRESSO
calculation. It does not prove that your result is converged: check the
warnings, and test the settings that matter for your property.

Each topic below follows the same pattern:

- **Default**: what Goldilocks does when you set nothing.
- **What you can change**: the settings for that topic. Pass them with
  `--set KEY=VALUE` on the command line, in the Workbench's Advisors card, or
  in `overrides` over HTTP, MCP or Python. `goldilocks settings` lists every
  setting with its type and default.
- **Messages**: the warnings and notices you may see, and what to do about
  them.

Units and formulas are on [Scientific conventions](conventions.md).

## Read a recommendation

`goldilocks explain` prints every decision without writing files. Each one
has:

- a **value**, or a reason why there is none;
- a **source**, which says who decided: `human` (you), `ml` (a model), `llm`
  (an AI assistant's suggestion) or `heuristic` (a rule). A higher source wins:
  `human`, then `ml`, then `llm`, then `heuristic`;
- for a model's decision, the model's name and what it returned, such as a
  classifier's score;
- a short note on why, and what to cite. A bundle's `CITATIONS.md` collects
  the citations.

If Goldilocks cannot write a sensible input, it refuses. The refusal names
the cause and suggests the `--set` that fixes it. `explain` shows the same
refusals as `blocked:` lines without failing, so you can fix them first.

Warnings are saved in the `warnings` list of `goldilocks.json`, returned by
`goldilocks explain --json`, and shown in the Workbench's Bundle card. A
warning means "check this"; a notice (`info`) only tells you what was done.

## Your structure and the written cell

**Default.** Goldilocks reads a CIF or POSCAR file and writes the same
crystal, in the orientation where Quantum ESPRESSO finds the most symmetry.

- Every site must hold one species. A structure with partial occupancies (an
  alloy, a vacancy) is refused. Order it first, for example as a supercell.
- Goldilocks idealizes the cell to the space group it finds within 1e-3 Å,
  which moves atoms by about 1e-5 Å.
- pw.x only tests a fixed set of rotations, so Goldilocks turns the cell
  rigidly when pw.x would otherwise miss symmetry, as it does for fcc, bcc and
  rhombohedral primitive cells. A slab with its vacuum along c is written with
  a along x and a, b in the xy plane. The origin can move to a symmetry
  centre.
- Turning the cell changes no physics: fractional coordinates, the k-point
  grid, site labels and settings keep their meaning, and the energy is the
  same. The input uses `ibrav = 0` with an explicit `CELL_PARAMETERS` card.
- A supercell, such as diamond's 8-atom conventional cell, keeps fewer
  symmetry operations in pw.x than its primitive cell. Upload the primitive
  cell when you can.

**What you can change.** Nothing directly. On a turned cell, a `cell_dofree`
that names Cartesian directions (`x`, `xy`, `z`, ...) is refused, because x,
y and z are not your cell's.

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `magnetic.cell_framed` | The cell was turned, its origin moved, or an atom moved by 1e-4 Å or more. The notice gives the rotation and the shift. | Nothing, unless you need the input in your own frame. |

## Metal or insulator

**Default.** The `is_metal` classifier, a machine-learning model installed
with the default assets, decides whether the structure is a metal. Without
the model, a rule decides: a structure made only of metals is a metal;
anything else is unknown.

| `is_metal` | Occupations |
| --- | --- |
| `metal`, or unknown | Smearing: `cold`, `degauss` 0.01 Ry |
| `non_metal` | Fixed occupations, where they can run (below); otherwise smearing |

Fixed occupations need a whole number of electrons in each spin channel. That
holds for an even electron count without spin polarization, for any count in a
spin-polarized run with spin-orbit coupling, and for a collinear
spin-polarized run with an integer `tot_magnetization`. Any other non-metal
runs on smearing.

The classifier is tuned to catch metals, so it calls some insulators metals.
That only costs smearing, which is safe. The rule can also be wrong: CsAu
contains only metals but is a semiconductor.

**What you can change.**

| Setting | What it does |
| --- | --- |
| `is_metal` | Correct the classification: `metal` or `non_metal` |
| `occupations` | `fixed`, `smearing` or `tetrahedra_opt` |
| `smearing_type` | `gaussian`, `mp` (Methfessel-Paxton), `cold` (Marzari-Vanderbilt) or `fd` (Fermi-Dirac) |
| `degauss` | Smearing width in Ry. Test it together with the k-points |
| `tot_magnetization` | Fix the total moment of a collinear spin-polarized run |

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `is_metal.model_warning` | The classifier's own caveat, such as "not externally validated". | Check the score in the `is_metal` record; a score near the threshold is a close call. |
| `occupations.fixed_spin_polarized_needs_integer_tot_magnetization` | You asked for fixed occupations on a collinear spin-polarized run without a total moment. The input is refused. | Set `tot_magnetization`, or use smearing. |

## k-points

**Default.** The `qrf-kpoints` model predicts the k-point spacing
(`k_distance`) your structure needs. Most tasks use its median. The phonon
tasks use the lower end of its interval (the 5% quantile) for their first
step (the SCF, `relax` or `vc-relax`), whose mesh ph.x also uses; that end
gives a denser mesh; the published model's interval is not calibrated, so that end
carries no coverage guarantee. Without the model, the spacing is
0.15 Å⁻¹ for a metal or an unknown structure, and 0.30 Å⁻¹ for an insulator.
Goldilocks turns the spacing into a Γ-centred mesh. Directions that the
crystal's symmetry relates get the same number of points, and a vacuum
direction gets one point (see [Slabs, wires and
molecules](#slabs-wires-and-molecules)). The formula is in [Scientific
conventions](conventions.md#k-point-spacing-and-shifts).

**What you can change.**

| Setting | What it does |
| --- | --- |
| `k_grid` | An explicit mesh, such as `--set 'k_grid=[8,8,8]'`. Written as given |
| `k_distance` | A spacing in Å⁻¹; smaller is denser |
| `k_index` | A rung on the ladder of distinct meshes, from Γ alone upwards |
| `shift` | A half-step shift per axis, such as `[1,1,1]` |

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `k_sampling.model_warning` | The model's own caveat. Its prediction interval has no coverage guarantee. | Test a denser mesh for your property. |
| `k_sampling.grid_and_distance_conflict` | You gave `k_grid` and a spacing; `k_grid` wins. | Give one of them. |
| `k_sampling.index_and_distance_conflict` | You gave `k_index` and `k_distance`; `k_index` wins. | Give one of them. |

## Pseudopotentials and cutoffs

**Default.** Goldilocks picks a pseudopotential table for the functional
(PBEsol by default): PseudoDojo efficiency, or SSSP for structures with a
lanthanide or an actinide. With spin-orbit coupling it picks the fully
relativistic table. The input gets the largest wavefunction and
charge-density cutoffs among your elements. PseudoDojo publishes no
charge-density cutoff, so for its tables `ecutrho` is 4 × `ecutwfc`.

The table's cutoffs are the authors' recommendation, not a convergence test
for your property. Test both cutoffs.

**What you can change.**

| Setting | What it does |
| --- | --- |
| `functional` | `PBEsol` (default), `PBE` or `LDA` |
| `pseudo_table_id` | Use a particular registered table |
| `ecutwfc_ry`, `ecutrho_ry` | The cutoffs, in Ry |

[Pseudopotentials](pseudopotentials.md) lists the tables and their rules.

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `cutoffs.ecutrho_derived_from_dual` | `ecutrho` is 4 × `ecutwfc`, because the table publishes no density cutoff. | Nothing; this is Quantum ESPRESSO's usual choice for these files. |

## Magnetism

**Default.** Goldilocks decides whether the structure is magnetic.

- The `is_magnetic` classifier answers when it is installed (it is, with the
  default assets; see [mMACE](mmace-setup.md)).
- Otherwise a rule answers. A transition metal with an open d shell, or a
  lanthanide or actinide with an open f shell, carries a moment. In an ionic
  compound the shell comes from the likely oxidation state: Ni²⁺ (d8) and
  Fe³⁺ (d5) carry a moment, Zn²⁺ (d10) and Ti⁴⁺ (d0) do not. In a metal,
  intermetallic, nitride or carbide, Cr, Mn, Fe, Co, Ni and Ce to Tm carry one,
  and so do Pa to Md in a compound such as UN.
- When it cannot tell, the run is spin-polarized. A spin-polarized run can
  lose a moment, but a non-spin-polarized run can never find one.
- A Hubbard U on an odd number of d or f electrons, such as Cu²⁺ (d9), also
  makes the run spin-polarized, even when the structure was called
  non-magnetic. Without spin polarization, +U cannot form the moment or open
  the gap.

A spin-polarized run starts ferromagnetic, with a starting magnetization for
each species. Goldilocks does not predict the magnetic order: that needs
total energies from several calculations. It helps you list and rank the
candidates.

Spin-orbit coupling is off unless you turn it on. Goldilocks flags heavy
elements (from Rb, Z = 37, with p, d or f valence electrons) where it may
matter.

**What you can change.**

| Setting | What it does |
| --- | --- |
| `spin_polarized` | Force spin polarization on or off |
| `is_magnetic` | Correct the classification: `magnetic` or `non_magnetic` |
| `starting_magnetization` | Starting moment per element or per site label, as a fraction of the valence electrons, between -1 and 1, such as `--set 'starting_magnetization={"Fe": 0.5}'` |
| `tot_magnetization` | Fix the total moment of a collinear run |
| `magnetic_ordering` | `fm` (default), `afm`, or a label such as `afm-2` or `fim-1` |
| `spin_orbit_coupling` | Turn spin-orbit coupling on |
| `moment_direction` | The direction moments start along with spin-orbit coupling, as a lattice direction `[u,v,w]` of your cell; default `[0,0,1]` |

`goldilocks inspect` lists the site labels that `starting_magnetization`
takes. A label wins over its element, so `{"Fe": 0.5, "Fe1": -0.5}` starts
`Fe1` at -0.5 and the other Fe sites at 0.5.

### Magnetic orderings

```bash
goldilocks magnetic-orderings my_structure.cif
goldilocks magnetic-orderings my_structure.cif --rank-with-mmace
```

This lists `fm` and the candidate orderings of the sites that carry a moment:

- **Antiferromagnetic** candidates (`afm-1`, `afm-2`, ...): up and down
  moments that a symmetry makes cancel.
- **Ferrimagnetic** candidates (`fim-1`, ...): up and down moments that no
  symmetry makes cancel, such as Fe up and Co down in FeCo.

Candidates come from spinforge (Nomoto, Shinohara, Watanabe and Arita, Phys.
Rev. X 16, 041052 (2026)), with its default search. They fit in at most twice
the primitive cell, and are numbered smallest cell first, then most
symmetric. The default search can miss an ordering in that range: bcc Fe's
2-atom N-point antiferromagnet, for example. `--rank-with-mmace`
ranks them by mMACE energy and marks the lowest; it is a guide, not a DFT
result.

Then generate inputs for the one you want:

```bash
goldilocks run my_structure.cif --set magnetic_ordering=afm-2 --out my-afm2
```

- `afm` means `afm-1`. That is a convention, not a prediction: for Fe2O3 it
  picks the Cr2O3-type order, not hematite's own (`afm-3`). List the
  candidates and choose.
- An ordering can need a larger cell than yours. NiO's 2-atom primitive cell
  becomes the 4-atom AFM-II cell, and the input is written for that cell.
- A slab, wire or molecule only gets orderings that keep its vacuum.
- At most 16 candidates of each kind are listed, smallest cells first, with a
  warning naming how many were left out. A label past them is refused.
- Some searches are too large to run: more than 8 moment-bearing sites in the
  primitive cell, more than 2000 ways to place the moments, or a search that
  runs past 30 s. Then only `fm` is listed, and `afm` keeps the ferromagnetic
  start, with a warning giving the reason.
- Each structure's candidates are kept after the first listing, so listing
  it again, or generating one of its orderings, does not search again.
- A compensated ordering on an insulator runs on fixed occupations with
  `tot_magnetization = 0`, except in the `band` task (see [Band
  structure](#band-structure)).
- Moments in your file (a magCIF's) are not read.

### Spin-orbit coupling

Set `spin_orbit_coupling=true` to turn it on. The run becomes noncollinear,
and Goldilocks picks the fully relativistic table for your functional. No
such table exists for lanthanides, actinides, or LDA, so there the run is
refused. A spin-polarized spin-orbit run also needs a moment direction: set
`moment_direction`, or the moments start along your cell's third lattice
vector.

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `magnetic.magnetism_unknown_defaulted_spin_polarized` | Neither the classifier nor the rule could decide, so the run is spin-polarized. | Set `spin_polarized` if you know better. |
| `magnetic.spin_polarized_for_hubbard_open_shell` | A Hubbard U acts on an odd d or f count, so the run is spin-polarized. | Nothing, unless you set `spin_polarized=false` on purpose. |
| `magnetic.afm_ordering_applied`, `magnetic.fim_ordering_applied` | An ordering was applied. The notice names it and the other candidates of the same size. | Compare with the other candidates. |
| `magnetic.afm_ordering_unavailable` | `afm` was asked for, but no ordering could be produced, or the search was too large; the start stays ferromagnetic. | Read the reason in the warning. For a too-large search, upload a smaller or more symmetric cell, or set `starting_magnetization` per site label yourself. |
| `magnetic.ordering_candidates_capped` | More candidates exist than the 16 listed for a kind; the warning says how many were left out. | Choose among the listed ones, or set `starting_magnetization` per site label for an ordering not listed. |
| `magnetic.afm_no_open_shell_sites` | No site carries a d or f moment, so there is nothing to order. | Upload a cell whose site labels separate the sublattices and set `starting_magnetization` per label. |
| `magnetic.ordering_ignored_spin_polarized_false`, `magnetic.magnetization_ignored_spin_polarized_false` | You set an ordering or a moment, and also `spin_polarized=false`. They are ignored. | Drop one of them. |
| `magnetic.soc_suggested` | Heavy elements are present; spin-orbit coupling may matter. | Decide for your property. The notice names the table Goldilocks would use. |
| `magnetic.soc_unavailable` | Heavy elements are present, but no registered table supports spin-orbit coupling for them. | Nothing to set. |
| `magnetic.soc_moment_direction_defaulted` | Moments start along `[0,0,1]` of your cell. | Set `moment_direction` if the direction matters. |
| `magnetic.moment_direction_ignored` | `moment_direction` only applies to a spin-polarized spin-orbit run. | Drop it. |
| `nbnd.moment_capped` | Too few bands to hold the starting moment; pw.x would cap it. | Raise `nbnd`, or leave it unset. |

## Hubbard +U

**Default.** +U is applied to a compound of a transition metal, lanthanide or
actinide with O or F (the Materials Project rule). Each element in the table gets its Dudarev U_eff (U − J, in eV)
on its d or f shell, with `ortho-atomic` projectors.

| Source | U_eff (eV) |
| --- | --- |
| Materials Project | V 3.25, Cr 3.7, Mn 3.9, Fe 5.3, Co 3.32, Ni 6.2, Mo 4.38, W 6.2 |
| Wang et al. 2006 / Jain et al. 2011 | Cu 4.0 |
| Loschen et al. 2007 | Ce 5.0 |
| Topsakal & Wentzcovitch 2014 | Pr 4.0, Nd 3.1, Pm 3.4, Sm 3.3, Eu 3.0, Gd 4.6, Tb 5.0, Dy 5.0, Ho 4.9, Er 4.2, Tm 4.8, Yb 3.0 |
| OQMD qmpy configuration (hubbards.yml) | Pa 4.0 |
| OQMD (Kirklin et al. 2015) | U 4.0, Np 4.0, Pu 4.0 |
| Suzuki et al. 2013 | Am 4.0, Cm 4.0 |
| Chen & Kaltsoyannis 2025 | Bk 3.54 |

The other d-block elements, La, Lu and Th get no U. Ac and Cf to Lr have no
published value and get plain DFT, with a warning.

These values come from different codes and fits. U depends on the oxidation
state, the environment and the projectors, so treat one value per element as
a starting point: test your property against U, or compute U for your system
(for example with `hp.x`, which Goldilocks does not set up).

**What you can change.**

| Setting | What it does |
| --- | --- |
| `u_by_element` | Your own U_eff per element, replacing the table, such as `--set 'u_by_element={"Ti": 4.0}'` |
| `hubbard_needs_correlation` | `false` runs without +U; `true` applies the table |
| `hubbard_projectors` | `ortho-atomic` (default) or `atomic`. The phonon tasks need `atomic` |
| `mixing_fixed_ns` | Hold the occupation matrix for the first N SCF steps (see [SCF convergence](#scf-convergence)) |

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `hubbard.projector_mismatch` | A table value was not derived with the projectors this input uses. | Treat the value as approximate, or set your own. |
| `hubbard.starting_ns_eigenvalue_missing` | +U can converge to a metastable occupation matrix, and no starting guess is given. | Check the occupations in the output; try other starting moments if in doubt. |
| `hubbard.u_value_missing` | An element has no published U, so it gets plain DFT. | Set `u_by_element` for it, if a value fits your system. |
| `hubbard.u_by_element_unused` | `u_by_element` names elements your structure does not contain. | Check the element symbols. |

## Dispersion

**Default.** Goldilocks adds the D3 dispersion correction with Becke-Johnson
damping (D3BJ) to molecules, wires (1D) and layers (2D), and not to 3D
crystals. It decides the dimensionality from the bonds between atoms. D3BJ
has parameters for PBE and PBEsol only.

The bond rule is a heuristic. A solid held together only by dispersion, such
as a noble-gas crystal, counts as 3D, so check the result for your
structure.

**What you can change.**

| Setting | What it does |
| --- | --- |
| `use_vdw` | Turn the correction on or off |
| `method` | The method; only `d3bj` is implemented |

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `vdw.d3bj_unavailable_for_functional` | The structure would get D3BJ, but the functional has no D3BJ parameters, so none was added. | Use PBE or PBEsol if you need the correction. |
| `vdw.double_counting_avoided` | The functional already includes dispersion, so no correction was added. | Nothing. |

## Slabs, wires and molecules

**Default.** Goldilocks looks for vacuum: an atom-free gap wider than 5 Å
along a lattice vector. A cell with vacuum along all three vectors (a
molecule or cluster in a box) gets the Martyna-Tuckerman correction
(`isolation='isolated'`). Every other cell, slabs and wires included, stays
periodic. A vacuum direction gets one k-point, and a cell with vacuum mixes
the density with `local-TF`.

A periodic slab with about 20 Å of vacuum is accurate for a neutral,
symmetric layer. A polar slab, such as Janus MoSSe, gets a notice suggesting
a dipole correction.

**What you can change.**

| Setting | What it does |
| --- | --- |
| `isolation` | `periodic`, `slab` (Quantum ESPRESSO's 2D Coulomb truncation) or `isolated` (Martyna-Tuckerman) |

Goldilocks never picks `slab` by itself; set it for a charged, doped or polar
slab. It needs:

- vacuum along c only, with a and b in the xy plane;
- a cell at least 11.11 Å (21 bohr) high;
- vacuum at least 10.58 Å (20 bohr) wider than the slab;
- for `vc-relax`, `cell_dofree` `2Dxy` (the default for such a slab) or
  `2Dshape`.

`isolated` is refused unless the cell has vacuum along all three vectors. It
computes no stress, so a `vc-relax` is refused: use `relax`. Its correction
is exact only when the electrons lie within half the cell along every axis,
so check the box size.

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `boundary.dipole_correction_suggested` | A polar slab in a periodic cell: its images add a spurious field across the vacuum. | Add Quantum ESPRESSO's dipole correction yourself (the notice gives `edir`, `emaxpos`, `eopreg`), or use `isolation='slab'` where the notice offers it. |

## SCF convergence

**Default.**

| Setting | Default |
| --- | --- |
| `conv_thr` | Number of atoms × 0.2e-9 Ry |
| `etot_conv_thr` (relaxations) | Number of atoms × 1e-5 Ry |
| `mixing_beta` | 0.4 |
| `mixing_mode` | `local-TF` for a cell with vacuum, otherwise `plain` |
| `electron_maxstep` | 80 |
| `mixing_fixed_ns` | Not set (Quantum ESPRESSO's 0) |

Reaching `conv_thr` does not mean the k-points or cutoffs are converged. If an
SCF does not converge, lower `mixing_beta` or raise `electron_maxstep`.

**What you can change.** Each setting in the table.

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `convergence.mixing_fixed_ns_freezes_hubbard_occupations` | A nonzero `mixing_fixed_ns` holds the +U occupations, and pw.x can report convergence before they are free. | Use it only for a preparatory run. |

## Relaxation

**Default.** The `relax` and `vc-relax` tasks, and the relaxation the phonon
tasks run first, use Quantum ESPRESSO's own defaults, `nstep` 50 included. The
force threshold `forc_conv_thr` is 1e-3 Ry/Bohr, or 1e-4 Ry/Bohr before
phonons.

For `vc-relax`, `cell_dofree` is `all` for a cell without vacuum, and `2Dxy`
for a slab with its vacuum along c. A wire, or a slab with its vacuum along a
or b, has no default: set `cell_dofree`, or reorient the cell.

The final SCF of a `vc-relax` counts against `nstep`. If the relaxation uses
every step, `submit.sh` stops with exit status 3 and asks for a larger
`nstep`.

**What you can change.** `forc_conv_thr`, `etot_conv_thr`, `nstep`,
`ion_dynamics`, `cell_dofree`, `cell_factor`, `press`, `press_conv_thr`,
`trust_radius_ini`, `trust_radius_max`, `trust_radius_min`,
`remove_rigid_rot`, and `fix_bottom_layers` (fix the bottom N layers of a
slab).

- `fix_bottom_layers` needs a slab with one vacuum gap and at least N layers.
- `cell_dofree='volume'` and the `ibrav` forms are refused: pw.x ignores or
  rejects them with `ibrav = 0`.

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `phonon.loose_force_threshold` | Before phonons, your `forc_conv_thr` is looser than 1e-4 Ry/Bohr. | Tighten it; leftover forces shift the phonons. |

## Band structure

**Default.** The `band` task runs three steps in one job: an SCF, a pw.x
`bands` run along a path of high-symmetry lines, and `bands.x`, which
collects the bands for plotting.

- **The path** comes from the symmetry of the written cell. A bulk crystal
  gets Setyawan and Curtarolo's path for its lattice (Comput. Mater. Sci. 49,
  299 (2010)). A slab gets the 2D path for its layer (table below), at zero
  along the vacuum. A wire gets one segment, Γ to Z. A molecule in a box has
  no band structure; the task is refused.
- **Points**: no two neighbouring points are more than `k_path_distance` =
  0.025 Å⁻¹ apart. That gives diamond Si 306 points.
- **Bands**: three times the occupied bands, so the empty bands show.
- **Occupations** come from the SCF step. A `tetrahedra_opt` SCF gets cold
  smearing at 0.01 Ry in the bands step, since pw.x refuses tetrahedra there.
- A collinear spin-polarized run gets one `bands.x` run per spin channel
  (`bands_x_up.in`, `bands_x_down.in`).
- A conventional cell or a supercell gives folded bands. Upload the primitive
  cell for unfolded ones.

| Layer's 2D lattice | Path |
| --- | --- |
| Hexagonal | Γ-M-K-Γ |
| Square | M-Γ-X-M |
| Rectangular | Γ-X-S-Y-Γ-S |
| Centred rectangular | Γ-X-A_1-Y-Γ |
| Oblique | Γ-Y-H-C-H_1-X-Γ |

`bands.x` stops on a fixed total moment, so a collinear `band` task refuses
`tot_magnetization`, and a compensated antiferromagnet runs on smearing.

**What you can change.**

| Setting | What it does |
| --- | --- |
| `k_path_distance` | The largest step along the path, in Å⁻¹ |
| `nbnd` | The number of bands. `steps.bands.nbnd` sets the bands step only |
| `extra_bands` | Add bands to the default count |

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `k_path.folded_bands` | The cell holds several primitive cells, so the bands are folded. | Upload the primitive cell for unfolded bands. |
| `k_path.non_special_vertices` | In R3 and R-3 with a rhombohedral angle below 90°, some vertices of the path are general points. | Nothing; the path is still valid. |
| `k_path.magnetic_noncollinear_symmetry` | With magnetic spin-orbit coupling, segments the path treats as equivalent may differ. | Check both directions if it matters. |

## Phonons

**Default.** Three tasks compute phonons with density-functional perturbation
theory (DFPT, Quantum ESPRESSO's `ph.x`). They differ in their first step:

| Task | First step | Geometry the phonons use |
| --- | --- | --- |
| `phonon` | SCF | Your structure as written |
| `relax-phonon` | `relax` | Relaxed atoms in your cell |
| `vc-relax-phonon` | `vc-relax` | Relaxed atoms and cell |

Each runs as one job: the first step; `d3hess.x` with DFT-D3; `ph.x` on a
q-point mesh; `q2r.x` for the force constants; and `matdyn.x` twice, for the
phonon density of states and for the dispersion along the band task's path.

| Setting | Default |
| --- | --- |
| `q_distance` | 0.3 Å⁻¹, turned into a mesh as for k-points |
| k-point mesh (first step, also used by ph.x) | From the `qrf-kpoints` model's lower interval end (denser than its median), then raised against the q-mesh: to a multiple of it with smearing, to at least it with fixed occupations |
| `forc_conv_thr` (relaxation) | 1e-4 Ry/Bohr |
| `tr2_ph`, `alpha_mix`, `nmix_ph` | 1e-18, 0.4, 8 |
| `asr` | `simple` |
| `dos_q_distance` | 0.10 Å⁻¹, every 1 cm⁻¹ |
| `k_path_distance` (dispersion) | 0.025 Å⁻¹ |

The defaults follow aiida-quantumespresso's balanced protocols (Huber et al.,
npj Comput. Mater. 7, 136 (2021)).

Things to know:

- **Relax first.** Leftover forces shift the phonons. Use `relax-phonon` or
  `vc-relax-phonon`, or relax with the same settings before `phonon`.
- **Confirm a metal.** ph.x treats a run on smearing as a metal. If the
  composition is not all metal, a phonon task on smearing is refused until you
  set `is_metal=metal`, or the run goes on fixed occupations (for an
  insulator, `is_metal=non_metal`). The refusal says which applies.
- **Polar insulators.** On fixed occupations, ph.x computes the dielectric
  constant and Born charges, and the dispersion splits the LO and TO modes at
  Γ. A slab gets the 2D form only with `isolation='slab'`.
- **+U** needs `hubbard_projectors=atomic`. +U with spin-orbit coupling is
  refused.
- **Not supported:** a molecule in a box, `fix_bottom_layers`, and a fixed
  total moment on smearing.
- **vc-relax-phonon** is refused on some cells, where the relaxed cell can
  give pw.x an FFT grid that ph.x rejects. Use `relax-phonon`, or `vc-relax`
  then `phonon`.
- **`asr=crystal`** leaves a small error at every q-point but Γ, which can
  turn a soft branch imaginary. Compare with `simple` before you trust an
  imaginary mode.
- **DFT-D3** runs with two-body terms only, because `d3hess.x` builds the
  Hessian that way. Quantum ESPRESSO 7.3's CMake build has no `d3hess.x`;
  check that yours does.
- **Memory**: ph.x's memory is not estimated, so a large cell can need more
  than the job asks for.
- **Running out of time**: the job stops pw.x or ph.x cleanly at 95% of the
  walltime, and can resume at the ph step (see [Submit and resume a phonon
  job](cli.md#submit-and-resume-a-phonon-job)).

**What you can change.**

| Setting | What it does |
| --- | --- |
| `q_grid` | An explicit Γ-centred q-mesh, such as `--set 'q_grid=[4,4,4]'`. It must keep the crystal's symmetry |
| `q_distance` | The q-point spacing, in Å⁻¹ |
| `tr2_ph`, `alpha_mix`, `nmix_ph` | ph.x's convergence threshold, mixing factor and mixed iterations |
| `asr` | Acoustic sum rule: `simple` or `crystal` |
| `dos_q_distance` | The mesh spacing for the phonon density of states |
| `k_path_distance` | The largest step along the dispersion path |
| `k_grid`, `k_distance`, `k_index` | Your own k-mesh, used as given |

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `phonon.relax_first` | `phonon` uses the geometry as written. | Relax first, or use `relax-phonon`. |
| `phonon.k_mesh_raised` | The k-mesh was raised against the q-mesh. | Nothing; set `k_grid` to choose your own. |
| `phonon.k_grid_coarser_than_q` | Your k-mesh is coarser than the q-mesh along some axis, which can give spurious acoustic modes near Γ. | Use a denser k-mesh. |
| `phonon.k_grid_not_commensurate` | With smearing, your k-mesh is not a multiple of the q-mesh, so a metal's phonons converge slowly. | Use a multiple of the q-mesh. |
| `phonon.lanthanide_actinide_k` | A lanthanide or actinide on smearing: if it is a metal, a denser mesh is advised. | Consider `k_distance` 0.10 Å⁻¹. |
| `phonon.loose_force_threshold` | `forc_conv_thr` is looser than 1e-4 Ry/Bohr. | Tighten it. |
| `phonon.vc_relax_input_cell` | The meshes and the path were built on the input cell, before relaxation. | For the relaxed cell's own path, run `vc-relax`, then `phonon`. |
| `phonon.slab_lo_to_needs_2d_truncation` | A periodic slab on fixed occupations gets the 3D long-range term, which depends on the vacuum. | Use `isolation='slab'`. |
| `phonon.hubbard_experimental`, `phonon.magnetic_noncollinear_experimental` | Quantum ESPRESSO calls these phonons experimental. | Check the results with care. |
| `phonon.d3_two_body` | DFT-D3 uses two-body terms only, in every step. | Relax with the phonon task, not with `relax`, so the geometry matches. |
| `q_sampling.grid_and_distance_conflict` | You gave `q_grid` and `q_distance`; `q_grid` wins. | Give one of them. |

## Cluster job

**Default.** Goldilocks knows one cluster, STFC's SCARF (the `scarf` HPC
profile). It sizes the job from pw.x's memory estimate: the partition, nodes
and MPI tasks, and the k-point pools (`npool`). The job asks for the longest
walltime the partition allows unless you set one. A multi-step task runs all
its steps in one job.

**What you can change.**

| Setting | What it does |
| --- | --- |
| `walltime_h` | Walltime in hours. Set it; the partition's maximum queues slowly |
| `account` | Your project code, if the cluster needs one |
| `partition`, `nodes`, `ntasks` | The allocation |
| `npool`, `ndiag` | pw.x's k-point pools and diagonalization grid |

On another SLURM cluster, edit the `#SBATCH` and `module load` lines of
`submit.sh` before you submit.

**Messages.**

| Code | Meaning | What to do |
| --- | --- | --- |
| `job.walltime_defaulted` | No walltime was given; the job asks for the partition's maximum. | Set `walltime_h`. |
| `job.walltime_exceeds_partition_ceiling`, `job.nodes_exceeds_partition_ceiling` | The request is above what the partition allows; the scheduler will likely refuse it. | Lower it. |
| `job.memory_exceeds_node` | The estimated memory per node is above what a node has. | Use more nodes, or fewer tasks per node. |
| `job.partition_upgraded_for_memory` | A larger-memory partition was chosen to fit the estimate. | Nothing. |
| `job.no_larger_partition_available` | The estimate does not fit any partition of the profile. | Reduce the calculation, or edit `submit.sh`. |
| `parallelisation.npool_does_not_divide_ntasks` | pw.x will refuse this layout. | Pick an `npool` that divides `ntasks`. |
| `parallelisation.npool_exceeds_kpoints` | More pools than k-points; some pools have nothing to do. | Lower `npool`. |
| `parallelisation.npool_load_imbalance` | The k-points do not split evenly across pools. | Nothing, or adjust `npool`. |
| `parallelisation.ndiag_not_a_square_integer` | pw.x uses the largest square grid that fits. | Nothing, or use a square number. |
| `overrides.applies_to_multiple_steps` | A setting given without `steps.<step>.` reached several steps of the task. | Use `steps.<step>.KEY` to set one step only. |
