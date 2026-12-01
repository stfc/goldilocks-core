---
name: dft-basics
description: Domain triage and reference for DFT input recommendation in goldilocks-core. Load when touching k-points, pseudopotentials, smearing, convergence, spin-orbit coupling, structure-analysis flags, or scientific default/provenance decisions.
---

# DFT Basics

Goldilocks recommends DFT calculation inputs. This skill keeps the physics decisions separate from code-formatting mechanics.

Use it when you need to decide *why* a parameter should be advised, selected, warned about, or left to the user. Do not use it as a substitute for target-code documentation; always verify syntax and edge cases against the implemented code path.

## Progressive disclosure

Start here, then load the reference file that matches the physics question.

- `references/k-points.md` — Brillouin-zone sampling, Gamma conventions, k-spacing, the k-mesh ladder, and how Goldilocks picks a mesh.
- `references/pseudopotentials.md` — NC/ultrasoft/PAW, functional matching, relativistic treatment, the registered tables, cutoffs, and SOC pseudopotential requirements.
- `references/smearing-soc-convergence.md` — smearing, spin polarization, SOC relevance, convergence thresholds, and mixing.

If a change touches more than one domain, read each matching reference.

## Working pattern

1. **Classify the question** — k-points, pseudopotentials, smearing, SOC, convergence, or cross-cutting advice/provenance.
2. **Read the matching reference** before changing physics-bearing code or docs.
3. **Separate stages**:
   - Analysis (`analysis/`) reports facts about the structure: `is_metal`, `is_magnetic`, `needs_soc`, `needs_correlation`, symmetry, geometry.
   - Advisors (`advisors/`) decide each setting as a tri-state record (`Resolved`, `Unavailable`, `Blocked`). Pseudopotential-table selection, cutoffs and the k-mesh are advisors too.
   - Checks (`checks.py`) refuse a request whose decisions are incomplete or inconsistent, with remedies where one exists.
   - Generation (`generation/quantum_espresso/`) writes decided values in Quantum ESPRESSO syntax and decides nothing.
4. **Record provenance** for scientific choices: each record names its source (`human` for an override, `ml`, `llm` or `heuristic`) and what it was derived from.
5. **Verify Quantum ESPRESSO semantics** before encoding assumptions, in particular k-point shifts, Gamma inclusion, relativistic flags, and SOC settings.

## Quick principles

- Do not silently enable expensive physics. For example, heavy elements should usually trigger SOC consideration, not automatic SOC.
- Do not let generators invent scientific defaults. Put those choices in advisor records.
- Do not assume PAW means fully relativistic or all-electron. PAW is usually still frozen-core, and relativistic treatment is a separate dataset property.
- Do not assume even k-point grids miss Gamma. Gamma inclusion depends on the grid convention and shift.
- Prefer conservative warnings when the code cannot know the science question.

## Target code

Quantum ESPRESSO is the only target code (`capabilities` lists `codes`:
`quantum_espresso`). Goldilocks writes inputs for `pw.x`, `dos.x`, `bands.x`,
`d3hess.x`, `ph.x`, `q2r.x` and `matdyn.x`: Fortran namelists plus cards. Do
not describe another code as supported.
