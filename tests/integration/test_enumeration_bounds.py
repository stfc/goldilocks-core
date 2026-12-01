"""The magnetic-ordering search is bounded in time, never fails on a noisy
cell, and writes reduced cells (#315). Real enumerations, run through the
worker process; each takes seconds, so they live here and not in
tests/unit."""

from __future__ import annotations

import pytest
from pymatgen.core import Lattice, Structure

from goldilocks_core.advisors import magnetic_enumeration
from goldilocks_core.advisors.magnetic_enumeration import (
    NotEnumerated,
    _Results,
    enumerate_orderings,
)
from goldilocks_core.analysis.symmetry import SYMPREC


def _rock_salt_nio() -> Structure:
    return Structure.from_spacegroup(
        "Fm-3m", Lattice.cubic(4.17), ["Ni", "O"], [[0, 0, 0], [0.5, 0.5, 0.5]]
    ).get_primitive_structure()


def _noisy_b2_feco() -> Structure:
    """A B2 FeCo cell doubled along a, with displacements under 0.01 A (Pm at
    SYMPREC): moyopy's idealized primitive cell was not primitive at the
    same tolerance, so spinforge raised (#315)."""
    return Structure(
        Lattice(
            [
                [5.71556892460947, 0.0, -0.01226766348237532],
                [0.003097732491190068, 2.86023754435552, -0.00330388501502977],
                [0.0, 0.0, 2.86005312],
            ]
        ),
        ["Fe", "Fe", "Co", "Co"],
        [
            [0.0003625, 0.00172367, 0.00069322],
            [0.49863305, 0.00189935, 0.00093645],
            [0.24943676, 0.50121913, 0.50076484],
            [0.75030853, 0.50005963, 0.50114695],
        ],
    )


def test_a_noisy_cell_spinforge_refused_is_enumerated_symmetrized() -> None:
    """The second cell that made spinforge raise is enumerated on its
    symmetrized primitive cell: B2 FeCo's Fe-up, Co-down 2-atom cell among
    the orderings."""
    orderings = enumerate_orderings(_noisy_b2_feco(), ("Co", "Fe"), SYMPREC)

    assert isinstance(orderings, tuple)
    assert ("fim", 2) in {(o.kind, len(o.structure)) for o in orderings}


def test_bcc_iron_s_ordering_is_written_in_its_cubic_cell() -> None:
    """The written cell is reduced, so bcc Fe's corner-up, centre-down
    ordering is the 2-atom simple cubic cell, not a skewed basis of it."""
    iron = Structure(Lattice.cubic(2.87), ["Fe", "Fe"], [[0, 0, 0], [0.5, 0.5, 0.5]])

    [ordering] = enumerate_orderings(iron, ("Fe",), SYMPREC)

    assert ordering.kind == "afm"
    assert ordering.structure.lattice.abc == pytest.approx((2.87,) * 3)
    assert ordering.structure.lattice.angles == pytest.approx((90.0,) * 3)


def test_a_search_past_its_time_limit_is_dropped_and_the_next_one_runs(
    monkeypatch,
) -> None:
    """A search past its time limit ends the worker's child and comes back
    as a fixed reason; the next search starts a new child and finishes."""
    monkeypatch.setattr(magnetic_enumeration, "_RESULTS", _Results(4))
    monkeypatch.setattr(magnetic_enumeration, "_TIME_LIMIT_S", 0.001)

    timed_out = enumerate_orderings(_rock_salt_nio(), ("Ni",), SYMPREC)
    monkeypatch.setattr(magnetic_enumeration, "_TIME_LIMIT_S", 30.0)
    finished = enumerate_orderings(_rock_salt_nio(), ("Ni",), SYMPREC)

    assert timed_out == NotEnumerated(
        "the ordering search did not finish within 0.001 s"
    )
    assert [(len(o.structure), o.kind) for o in finished] == [(4, "afm")] * 2
