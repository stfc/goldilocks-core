# k-points

DFT integrates over the Brillouin zone. k-points sample that integration. Too few k-points can make energies, forces, stresses, and electronic properties inaccurate. Too many k-points waste compute.

## Grids and Gamma conventions

Monkhorst-Pack-style grids are standard for periodic systems. They are usually expressed as explicit dimensions:

```text
(nk1, nk2, nk3)
```

Gamma-centered means the grid includes Γ, but the details are convention- and code-dependent.

For Quantum ESPRESSO `K_POINTS automatic`, the three trailing shift flags use this convention:

- `0 0 0` — unshifted grid; Gamma is included.
- `1 1 1` — half-grid shift in each direction.

Do not assume that “even grid = misses Gamma”. Gamma inclusion depends on both the grid and the shift convention. Odd grids are often convenient for symmetric unshifted meshes, but they are not a universal rule.

Goldilocks writes Gamma-centred meshes (shift `0 0 0`) unless the request sets `shift`.

## k-spacing and reciprocal lattice convention

K-point density can be represented as a reciprocal-space spacing in Å⁻¹. The package converts spacing to a mesh using reciprocal lattice vector lengths.

`kmesh.py` uses pymatgen's solid-state reciprocal lattice convention, which includes the `2π` factor, as aiida-quantumespresso's k-distance does:

```text
N_i = max(1, ceil(|b_i| / spacing))
```

where `|b_i|` is the reciprocal lattice vector length for direction `i`; the
ratio is rounded to 5 decimals first, and lattice vectors the point group
couples share the longest of their lengths, so the mesh keeps the symmetry. A
vacuum axis (an atom-free slab wider than 5 Å along that lattice vector,
`analysis.geometry.vacuum_axes`) gets `N_i = 1` instead, whatever the spacing.

When touching this code, be explicit about whether a spacing is crystallographic reciprocal length or solid-state reciprocal length including `2π`.

## Representations used in this package

Goldilocks uses three k-mesh representations:

- **k-distance / k-spacing** in Å⁻¹: the maximum reciprocal-space spacing.
- **mesh** `(nk1, nk2, nk3)`: the selected grid dimensions.
- **k-index**: a 1-based rung on the structure's ladder of distinct
  Gamma-centred meshes, from coarse to dense down to 0.03 Å⁻¹
  (`kmesh.MIN_K_DISTANCE`). A request can set it (`k_index`); no model
  predicts it.

Keep these representations separate. `kmesh.py` converts a spacing or a rung to
a mesh. User-facing output should report the selected mesh and its provenance.

## Related measure: k-line density

Some external k-mesh datasets use k-line density instead of reciprocal-space
spacing. Goldilocks does not expose k-line density in its current interface, but
an importer can need the conversion.

For one reciprocal axis, a grid size `n` admits this line-density interval:

```text
[(n - 0.5) / |b*|, (n + 0.5) / |b*|]
```

For a three-dimensional mesh, intersect the intervals for all three axes. If
the intervals do not overlap, one scalar k-line density cannot represent the
mesh.

## Trade-offs

- Metals usually need denser k-point meshes than insulators because the Fermi surface is sharp.
- Small primitive cells usually need denser meshes than large supercells.
- Slabs, wires and molecules in a box need one k-point along each non-periodic direction. `kmesh.py` reads those directions from the vacuum of the cell it is given, not from the dimensionality label, which calls bulk graphite `2d`.
- Symmetry can reduce the number of irreducible k-points and cost, but the full mesh still controls sampling density.

## How Goldilocks picks a mesh

The `k_sampling` advisor takes the first tier that gives a mesh:

1. The request's `k_grid` (kept as given), then `k_index`, then `k_distance`.
2. A task's own spacing for one step (the dos task's nscf step).
3. QRF95, the k-point model (asset `models/qrf-kpoints`), which predicts a
   `k_distance` and is skipped when not installed.
4. The heuristic: 0.15 Å⁻¹ for a metal or an unconfirmed metallicity, 0.30 Å⁻¹
   for a confirmed non-metal.

A phonon task then raises its first step's mesh against the q-mesh (notice
`phonon.k_mesh_raised`) unless the request set the mesh. Generation writes the
mesh and shift; it does not choose k-point density.

## Tests to protect

When changing k-point code, prefer tests that assert behaviours rather than implementation trivia:

- spacing-to-mesh conversion uses the documented reciprocal lattice convention
- anisotropic cells produce anisotropic meshes
- Gamma/shift handling matches the target code convention
- a `k_index` maps to its rung's mesh
- an explicit `k_grid`, `k_index` or `k_distance` bypasses the model
