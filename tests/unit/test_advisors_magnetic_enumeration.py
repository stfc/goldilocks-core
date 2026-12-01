"""The collinear orderings spinforge's spin-symmetry-adapted structures give
(#308): one per class of symmetry-related patterns in its primitive magnetic
cell, ferromagnetic ones dropped, split by whether the moments cancel by
symmetry, and bounded in size and time (#315). Real enumerations, run
through the worker process, except where a stand-in worker says otherwise."""

from __future__ import annotations

import random

import numpy as np
import pytest
from pymatgen.core import Element, Lattice, Structure

from goldilocks_core.advisors import magnetic_enumeration
from goldilocks_core.advisors.magnetic_enumeration import (
    NotEnumerated,
    _action,
    _adapted_structures,
    _Cell,
    _class_keys,
    _enumerated_cell,
    _images,
    _patterns,
    _Results,
    enumerate_orderings,
)
from goldilocks_core.analysis.symmetry import SYMPREC
from goldilocks_core.worker_process import WorkerTimedOut


def _rock_salt_nio() -> Structure:
    return Structure.from_spacegroup(
        "Fm-3m", Lattice.cubic(4.17), ["Ni", "O"], [[0, 0, 0], [0.5, 0.5, 0.5]]
    ).get_primitive_structure()


def _corundum_cr2o3() -> Structure:
    return Structure.from_spacegroup(
        "R-3c",
        Lattice.hexagonal(4.96, 13.6),
        ["Cr", "O"],
        [[0, 0, 0.3475], [0.3056, 0, 0.25]],
    ).get_primitive_structure()


def _rutile_mnf2() -> Structure:
    return Structure.from_spacegroup(
        "P4_2/mnm",
        Lattice.tetragonal(4.87, 3.31),
        ["Mn", "F"],
        [[0, 0, 0], [0.305, 0.305, 0]],
    )


def _spinel_fe3o4() -> Structure:
    return Structure.from_spacegroup(
        "Fd-3m",
        Lattice.cubic(8.396),
        ["Fe", "Fe", "O"],
        [[0, 0, 0], [0.625, 0.625, 0.625], [0.380, 0.380, 0.380]],
    ).get_primitive_structure()


def _spins(structure: Structure, element: str) -> list[float]:
    return sorted(
        site.specie.spin for site in structure if site.specie.symbol == element
    )


def test_nio_lists_its_two_four_site_orderings_once_each() -> None:
    """A 2-site rock-salt cell orders only in a doubled cell. The doubled-cell
    structures repeat each pattern under several spin space groups and spin
    signs; reduced and deduplicated, two remain: AFM-II along [111] and the
    layered one along [001], both compensated."""
    orderings = enumerate_orderings(_rock_salt_nio(), ("Ni",), SYMPREC)

    assert [(len(o.structure), o.kind) for o in orderings] == [
        (4, "afm"),
        (4, "afm"),
    ]
    assert {o.structure.get_space_group_info()[0] for o in orderings} == {
        "R-3m",
        "P4/mmm",
    }
    for ordering in orderings:
        assert _spins(ordering.structure, "Ni") == [-1.0, 1.0]
        assert all(
            getattr(site.specie, "spin", None) is None
            for site in ordering.structure
            if site.specie.symbol == "O"
        )


def test_corundum_lists_the_three_compensated_patterns_of_its_cell() -> None:
    """The four Cr of corundum's primitive cell order three ways with two up
    and two down (Cr2O3's experimental +-+- among them); every listed
    ordering cancels by symmetry."""
    orderings = enumerate_orderings(_corundum_cr2o3(), ("Cr",), SYMPREC)

    in_cell = [o for o in orderings if len(o.structure) == 10]
    assert len(in_cell) == 3
    assert {o.kind for o in orderings} == {"afm"}
    assert all(len(o.structure) in (10, 20) for o in orderings)


def test_rutile_mnf2_lists_its_experimental_order_in_its_own_cell() -> None:
    """MnF2's corner and body-centre Mn antiparallel is the one ordering of
    its 6-site cell; the others need the doubled cell."""
    orderings = enumerate_orderings(_rutile_mnf2(), ("Mn",), SYMPREC)

    [own] = [o for o in orderings if len(o.structure) == 6]
    assert own.kind == "afm"
    assert _spins(own.structure, "Mn") == [-1.0, 1.0]


def test_spinel_orders_only_ferrimagnetically() -> None:
    """No operation maps a tetrahedral Fe of spinel onto an octahedral one,
    so no ordering of its six Fe cancels: all are ferrimagnetic, none is
    ferromagnetic."""
    orderings = enumerate_orderings(_spinel_fe3o4(), ("Fe",), SYMPREC)

    assert orderings
    assert {o.kind for o in orderings} == {"fim"}
    for ordering in orderings:
        assert set(_spins(ordering.structure, "Fe")) == {-1.0, 1.0}


@pytest.mark.parametrize(
    ("structure", "element"), [(_rutile_mnf2(), "Mn"), (_spinel_fe3o4(), "Fe")]
)
def test_a_class_key_does_not_depend_on_spinforge_s_order_or_signs(
    structure: Structure, element: str
) -> None:
    """spinforge's moment basis has the signs the platform's LAPACK gives its
    singular vectors, so the same orderings can arrive in another order and
    orientation on another platform. Every image of a pattern under the
    crystal's operations, reversed or not and in any order, has the
    pattern's key."""
    cell = _enumerated_cell(structure, SYMPREC)
    magnetic = tuple(
        index
        for index, number in enumerate(cell.numbers)
        if Element.from_Z(number).symbol == element
    )
    action = _action(cell, magnetic, SYMPREC)
    rng = random.Random(0)
    checked = 0
    for adapted in _adapted_structures(cell, magnetic, SYMPREC):
        for phi, spins in _patterns(adapted, cell, magnetic):
            keys = _class_keys(phi, spins, action)
            flat = spins.reshape(len(spins), -1)
            for image_phi, source in _images(phi, action):
                order = rng.sample(range(len(spins)), len(spins))
                image = (rng.choice((1, -1)) * flat[:, source]).reshape(spins.shape)
                assert (
                    _class_keys(image_phi, image[order], action) == keys[order]
                ).all()
                checked += 1
    assert checked


def test_two_magnetic_elements_antiparallel_are_ferrimagnetic() -> None:
    """Rock-salt-like FeCoO2 with Fe and Co each on one sublattice: Fe up and
    Co down has equal spin counts but nothing maps Fe onto Co, so it is
    listed as ferrimagnetic, not antiferromagnetic."""
    structure = Structure(
        Lattice.cubic(4.2),
        ["Fe", "Fe", "Co", "Co", "O", "O", "O", "O"],
        [
            [0, 0, 0],
            [0.5, 0.5, 0],
            [0.5, 0, 0.5],
            [0, 0.5, 0.5],
            [0.5, 0, 0],
            [0, 0.5, 0],
            [0, 0, 0.5],
            [0.5, 0.5, 0.5],
        ],
    )

    orderings = enumerate_orderings(structure, ("Co", "Fe"), SYMPREC)

    sublattice_antiparallel = [
        o
        for o in orderings
        if len(set(_spins(o.structure, "Fe"))) == 1
        and len(set(_spins(o.structure, "Co"))) == 1
    ]
    assert sublattice_antiparallel
    assert {o.kind for o in sublattice_antiparallel} == {"fim"}


@pytest.mark.parametrize("element", ["Ni", "O"])
def test_only_the_listed_elements_carry_moments(
    element: str,
) -> None:
    """Only the listed elements carry moments: ordering O instead of Ni gives
    O moments and no Ni ones."""
    orderings = enumerate_orderings(_rock_salt_nio(), (element,), SYMPREC)

    other = "O" if element == "Ni" else "Ni"
    assert orderings
    for ordering in orderings:
        assert _spins(ordering.structure, element) == [-1.0, 1.0]
        assert all(
            getattr(site.specie, "spin", None) is None
            for site in ordering.structure
            if site.specie.symbol == other
        )


def _orthorhombic_perovskite_lamno3() -> Structure:
    """Pnma LaMnO3 (four Mn), close to pseudo-cubic: tolerant matching
    merged inequivalent orderings of its doubled cells (#315)."""
    return Structure.from_spacegroup(
        "Pnma",
        Lattice.orthorhombic(5.742, 7.668, 5.532),
        ["La", "Mn", "O", "O"],
        [
            [0.0494, 0.25, 0.9934],
            [0, 0, 0.5],
            [0.4864, 0.25, 0.0733],
            [0.3065, 0.0384, 0.7257],
        ],
    )


def test_pseudo_cubic_lamno3_keeps_its_thirteen_classes() -> None:
    """#315: the orderings are told apart exactly, so the two pairs of
    doubled-cell orderings of different magnetic space groups that
    ``StructureMatcher``'s default tolerances merged stay apart: 3 in the
    20-atom cell and 10 in doubled cells, all compensated."""
    orderings = enumerate_orderings(_orthorhombic_perovskite_lamno3(), ("Mn",), SYMPREC)

    assert sorted(len(o.structure) for o in orderings) == [20] * 3 + [40] * 10
    assert {o.kind for o in orderings} == {"afm"}


def _noisy_rock_salt_nio() -> Structure:
    """A 4-atom NiO cell with displacements under 0.01 A (Cm at SYMPREC):
    moyopy's idealized primitive cell had an operation that does not permute
    its sites at spinforge's tolerance, so spinforge raised (#315)."""
    return Structure(
        Lattice(
            [
                [5.107186117950082, 0.0, 2.9486352800000004],
                [0.8511976863250138, 2.4075506245228677, 1.4743176400000002],
                [0.0, 0.0, 2.94863528],
            ]
        ),
        ["Ni", "Ni", "O", "O"],
        [
            [0.00046532, 0.99870754, 0.99944951],
            [0.50057005, 0.99855804, 0.0004014],
            [0.24787423, 0.50049902, 0.50152612],
            [0.7513885, 0.50086449, 0.49901659],
        ],
    )


def test_a_noisy_cell_spinforge_refused_is_enumerated_symmetrized() -> None:
    """#315: the cell handed to spinforge is derived again until it is
    exactly symmetric, so a nearly symmetric noisy cell is enumerated."""
    orderings = enumerate_orderings(_noisy_rock_salt_nio(), ("Ni",), SYMPREC)

    assert isinstance(orderings, tuple)
    assert any(o.kind == "afm" for o in orderings)


def test_a_cell_spinforge_refuses_is_not_enumerated() -> None:
    """#315: spinforge's own refusal of the cell, here one that is not
    primitive, comes back as a fixed reason, not an error."""
    doubled = Structure(Lattice.cubic(2.87), ["Fe", "Fe"], [[0, 0, 0], [0.5, 0, 0]])
    cell = _Cell(
        tuple(map(tuple, doubled.lattice.matrix)),
        tuple(map(tuple, doubled.frac_coords)),
        (26, 26),
    )

    assert _adapted_structures(cell, (0, 1), SYMPREC) == NotEnumerated(
        "spinforge refused the symmetrized primitive cell"
    )


def test_a_spinforge_value_error_other_than_a_refusal_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#315: only spinforge's refusal of the cell becomes a fixed reason; any
    other ``ValueError``, such as a bad search argument, is a fault."""
    import spinforge.configuration

    class _BadArguments:
        def __init__(self, **_kwargs: object) -> None:
            raise ValueError("k_index must be >= 1, got 0")

    monkeypatch.setattr(spinforge.configuration, "SSAGenerator", _BadArguments)
    cell = _Cell(((2.87, 0, 0), (0, 2.87, 0), (0, 0, 2.87)), ((0, 0, 0),), (26,))

    with pytest.raises(ValueError, match="k_index"):
        _adapted_structures(cell, (0,), SYMPREC)


class _StandInWorker:
    """Records each search it is sent and answers with ``answer``, or raises
    it."""

    def __init__(self, answer: object) -> None:
        self.calls: list[tuple[object, ...]] = []
        self._answer = answer

    def run(self, _fn, *args, timeout_s=None):
        self.calls.append((*args, timeout_s))
        if isinstance(self._answer, BaseException):
            raise self._answer
        return self._answer


@pytest.fixture
def stand_in(monkeypatch):
    """Installs a stand-in worker answering ``()`` and an empty cache."""

    def install(answer: object = ()) -> _StandInWorker:
        worker = _StandInWorker(answer)
        monkeypatch.setattr(magnetic_enumeration, "_ENUMERATION_WORKER", worker)
        monkeypatch.setattr(magnetic_enumeration, "_RESULTS", _Results(4))
        return worker

    return install


def _rock_salt_feo_supercell(
    scaling: tuple[int, int, int], *, noise: float = 0.0, displaced: bool = False
) -> Structure:
    """2-atom rock-salt FeO repeated by ``scaling``; ``displaced`` moves one O
    by 0.02 A, so the supercell is its own primitive cell, and ``noise``
    moves every site by up to that many Angstrom."""
    supercell = (
        Structure(Lattice.cubic(4.3), ["Fe", "O"], [[0, 0, 0], [0.5, 0.5, 0.5]])
        * scaling
    )
    if displaced:
        oxygen = next(
            i for i, site in enumerate(supercell) if site.specie.symbol == "O"
        )
        supercell.translate_sites([oxygen], [0.02, 0.0, 0.0], frac_coords=False)
    rng = np.random.default_rng(0)
    for index in range(len(supercell)):
        supercell.translate_sites(
            [index], rng.uniform(-noise, noise, 3), frac_coords=False
        )
    return supercell


@pytest.mark.parametrize(
    ("supercell", "searched"),
    [
        (_rock_salt_feo_supercell((3, 3, 3)), 1),
        (_rock_salt_feo_supercell((2, 2, 2), displaced=True), 8),
    ],
    ids=["27-Fe-supercell-of-a-1-Fe-cell", "8-Fe-primitive-cell"],
)
def test_the_magnetic_sites_of_the_enumerated_cell_are_searched(
    stand_in, supercell: Structure, searched: int
) -> None:
    """#171, #315: what is searched is the magnetic sites of moyopy's
    primitive cell at SYMPREC, not every atom of the uploaded one."""
    worker = stand_in()

    assert enumerate_orderings(supercell, ("Fe",), SYMPREC) == ()
    [(_cell, magnetic, _symprec, _timeout)] = worker.calls
    assert len(magnetic) == searched


@pytest.mark.parametrize(
    ("supercell", "sites"),
    [
        (_rock_salt_feo_supercell((3, 3, 1), displaced=True), 9),
        (_rock_salt_feo_supercell((2, 2, 4), noise=0.02), 16),
    ],
    ids=["9-Fe-primitive-cell", "noisy-16-Fe-supercell"],
)
def test_more_magnetic_sites_than_the_ceiling_are_not_searched(
    stand_in, supercell: Structure, sites: int
) -> None:
    """#171, #315: the ceiling counts the cell spinforge would enumerate. A
    noisy supercell is its own primitive cell there, however few sites
    pymatgen's looser primitive cell has, and is refused before the
    search."""
    worker = stand_in()

    assert enumerate_orderings(supercell, ("Fe",), SYMPREC) == NotEnumerated(
        f"the primitive cell has {sites} magnetic sites (Fe), over the 8 this "
        "heuristic enumerates orderings for"
    )
    assert worker.calls == []


def test_a_low_symmetry_cell_with_many_orderings_is_refused_quickly() -> None:
    """#315: a P1 cell with six Mn gives thousands of orderings, which 0.4.0's
    release candidate spent minutes deduplicating; the search refuses it
    before any is sorted."""
    rng = np.random.default_rng(7)
    p1 = Structure(
        Lattice.from_parameters(6.1, 6.7, 7.3, 81.0, 97.0, 104.0),
        ["Mn"] * 6 + ["O"] * 6,
        rng.random((12, 3)),
    )

    assert enumerate_orderings(p1, ("Mn",), SYMPREC) == NotEnumerated(
        "spinforge's search gives more than 2000 orderings to sort into "
        "classes, over what this heuristic sorts through"
    )


def test_a_second_search_of_the_same_structure_is_answered_from_the_cache(
    stand_in,
) -> None:
    """#315: a listing, and the explain and run of one of its candidates,
    search once."""
    worker = stand_in()

    for _ in range(3):
        enumerate_orderings(_rock_salt_nio(), ("Ni",), SYMPREC)
    enumerate_orderings(_rock_salt_nio(), ("Ni",), 2 * SYMPREC)

    assert [call[2] for call in worker.calls] == [SYMPREC, 2 * SYMPREC]


def test_a_search_past_its_time_limit_is_not_enumerated_nor_cached(stand_in) -> None:
    """#315: a search that runs past its time limit comes back as a fixed
    reason, and is tried again next time, on the new child the worker
    starts."""
    worker = stand_in(WorkerTimedOut("worker call ran past its 30 s limit"))

    for _ in range(2):
        assert enumerate_orderings(_rock_salt_nio(), ("Ni",), SYMPREC) == (
            NotEnumerated("the ordering search did not finish within 30 s")
        )
    assert [call[-1] for call in worker.calls] == [30.0, 30.0]
