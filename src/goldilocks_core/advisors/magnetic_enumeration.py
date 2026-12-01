"""enumerate_orderings: the distinct collinear magnetic orderings of a
structure's magnetic sites, from spinforge's spin-symmetry-adapted (SSA)
structures (T. Nomoto, K. Shinohara, H. Watanabe and R. Arita, Phys. Rev. X
16, 041052 (2026); #308), bounded in size and time (#315).

**The cell.** Every step reads one cell: moyopy's primitive standardized
cell of the structure at ``symprec``, derived again from itself until its
space group and atom count stop changing (``_enumerated_cell``). moyopy
writes that cell idealized to the group it found, and the idealized cell of
a noisy structure can hold more symmetry, or a smaller primitive cell, at
the same tolerance; derived again, it is exactly symmetric, so spinforge,
which checks that the cell is primitive and that each operation permutes
its sites, accepts it (#315).

**The search.** spinforge enumerates, for each spin space group of the
crystal whose invariant translation lattice has index 1 or 2
(``_K_INDICES``, the primitive cell or twice it), the moments that group
allows, as a basis per group of symmetry-equivalent sites. Its 1.0
defaults are kept (Junwen, 2026-11-24), passed explicitly
(``_GENERATOR_DEFAULTS``, ``_SEARCH_DEFAULTS``): only subgroups that keep
the magnetic sites' multiplicity, one per class of conjugate subgroups,
searched to depth 1, which misses some orderings of up to twice the
primitive cell (bcc Fe's 2-atom N-point one). Each SSA structure becomes
collinear orderings like this:
- every site group carries one basis vector, along one spin axis, which
  fixes the relative signs inside the group;
- the relative sign between groups is free, so each sign combination is
  one ordering;
- a structure whose groups do not cover every magnetic site, or a
  combination that leaves one without a moment, is dropped.

**Patterns.** An ordering is held as a pattern (``_patterns``): the lattice
of translations that keep it, and the spin of each magnetic site of the
cell in each coset of that lattice. That lattice is the cell's lattice L,
or the sublattice of index 2 of the L-vectors t with phi . t even, for one
phi in {0, 1}^3 \\ {0}; phi 0 stands for L. A doubled-cell ordering that
every translation of L keeps is reduced to phi 0, the same pattern as in
the primitive cell. All-parallel patterns are ferromagnetic and dropped
(the caller lists its own ``fm``).

**Classes.** Two orderings are the same when an operation of the crystal's
space group, a translation of L or a global spin flip maps one onto the
other. An operation (W, w) moves phi to phi W^-1 and each magnetic site
onto a site of the same element, in a coset its lattice offset fixes. Each
pattern's key is the smallest integer encoding of its images
(``_class_keys``) among those with at least as many spin-up as spin-down
sites, so a class has one key: exact, without a tolerance, at a cost of a
few dozen images per pattern, and independent of the order and the
orientation spinforge yields orderings in, which follow the signs its
platform's LAPACK gives singular vectors.

**Written cell.** Each class is written as its key's pattern
(``_ordering``): the cell, or its doubled cell, Niggli-reduced, each
magnetic site a ``Species`` with spin +1 or -1 and every other site a
``Species`` without spin. An ordering is ``"afm"`` when an operation of the
crystal or a translation of L, combined with time reversal, maps it onto
itself: every moment onto the reversed moment of a site of the same
element, so the moments cancel by symmetry (``_kind``). Otherwise it is
``"fim"`` (ferrimagnetic): equal spin counts are not enough, and A up with
B down is ferrimagnetic when A and B are different elements.

**Bounds (#315).** A search this heuristic cannot finish quickly comes back
as ``NotEnumerated``, with a fixed reason, never as an error:
- more than ``_MAX_MAGNETIC_SITES`` magnetic sites in the cell, refused
  before the search;
- more than ``_MAX_SIGN_COMBINATIONS`` orderings from spinforge, refused
  before any is deduplicated;
- spinforge refusing the cell: not primitive, or an operation that does
  not permute its sites (``_SPINFORGE_REFUSALS``); any other
  ``ValueError`` propagates;
- no answer within ``_TIME_LIMIT_S`` (0.3.3's enumlib limit), after which
  the worker's child is killed and the next search starts a new one.

**Worker and cache.** The search runs on one long-lived worker process
(``worker_process.WorkerProcess``), one at a time, so spinforge and its
group-theory stack are imported there and not in the caller. The last
``_CACHED_RESULTS`` results are kept by cell, magnetic sites and
``symprec``, so a listing and the explain and run of one of its candidates
search once. A time-out is not kept: a less loaded host can finish.
"""

from __future__ import annotations

import itertools
import threading
from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, NamedTuple

import numpy as np

from goldilocks_core.worker_process import WorkerProcess, WorkerTimedOut

if TYPE_CHECKING:
    from pymatgen.core import Structure
    from spinforge.configuration import SpinSymmetryAdaptedStructure

OrderingKind = Literal["afm", "fim"]

_K_INDICES = (1, 2)
"""spinforge's ``k_index`` values searched: the invariant translation lattice
is the primitive lattice or a sublattice of index 2 (Junwen, 2026-11-24)."""

_GENERATOR_DEFAULTS = {"multiplicity_preserving": True, "atol": 1e-5}
_SEARCH_DEFAULTS = {"max_depth": 1, "up_to_parent_conjugacy": True}
"""spinforge 1.0's defaults for ``SSAGenerator`` and its ``enumerate``,
passed explicitly so that a later 1.x default cannot change the candidates,
their labels or the cost unnoticed (Junwen, 2026-11-24; #315)."""

_MAX_MAGNETIC_SITES = 8
"""The most magnetic sites in the enumerated cell a search is run for
(#171): the doubled cells searched hold twice as many (#308), and
spinforge's own search slows down with them."""

_MAX_SIGN_COMBINATIONS = 2000
"""The most orderings spinforge's SSA structures may give, before
deduplication, for a search to go on (#315): every class found is written
and kind-checked here and sorted by the caller, outside the time limit. A
P1 cell with four magnetic sites gives 960 (455 classes, about 1 s); a bcc
Fe5Ni3 supercell in Pmm2 gives 22,848. The bound is a deliberate,
conservative choice: it also refuses cells the exact key would sort in a
few seconds, such as a 2x1x1 LaMnO3 cell with 8 Mn (3712 orderings, 1695
classes, about 3 s)."""

_TIME_LIMIT_S = 30.0
"""Wall time one search may take on the worker, its child's start-up
included (#315), as 0.3.3's enumlib calls had: bcc Fe takes about 7 s,
almost all of it spinforge's own search."""

_CACHED_RESULTS = 32
"""How many searches' results are kept."""

_SIGN_TOLERANCE = 1e-6
"""Below this, a projected moment counts as zero."""

_SPINFORGE_REFUSALS = ("is not a primitive cell", "does not permute the sites")
"""Fragments of the ``ValueError`` messages spinforge 1.0 raises when it
refuses the input cell (``SSAGenerator``'s primitive-cell check and its
supercell's site matching); only these become ``NotEnumerated``."""

_REFUSED = "spinforge refused the symmetrized primitive cell"
_TOO_MANY = (
    f"spinforge's search gives more than {_MAX_SIGN_COMBINATIONS} orderings "
    "to sort into classes, over what this heuristic sorts through"
)


class EnumeratedOrdering(NamedTuple):
    """One distinct ordering: its primitive magnetic cell, Niggli-reduced,
    each magnetic site a ``Species`` with ``spin`` +1 or -1 and every other
    site a ``Species`` without spin, and whether its moments cancel by
    symmetry."""

    structure: Structure
    kind: OrderingKind


@dataclass(frozen=True, slots=True)
class NotEnumerated:
    """Why no search was run or finished (module docstring, bounds): a fixed
    clause, such as "the ordering search did not finish within 30 s"."""

    reason: str


class _Cell(NamedTuple):
    """The cell orderings are enumerated in (module docstring): lattice
    vectors as rows, fractional positions and atomic numbers, as tuples so
    that it keys the cache and pickles to the worker."""

    lattice: tuple[tuple[float, ...], ...]
    positions: tuple[tuple[float, ...], ...]
    numbers: tuple[int, ...]


class _Action(NamedTuple):
    """The crystal's space-group operations on the magnetic sites, one row
    per operation (W, w): W's integer inverse (phi becomes phi W^-1), the
    magnetic site each one is mapped onto, and the lattice vector that
    takes it there."""

    inverse_rotations: np.ndarray
    destinations: np.ndarray
    offsets: np.ndarray


class _Results:
    """The last ``size`` search results by key, safe to share between
    threads."""

    def __init__(self, size: int) -> None:
        self._size = size
        self._items: OrderedDict[object, object] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: object) -> object | None:
        with self._lock:
            if key not in self._items:
                return None
            self._items.move_to_end(key)
            return self._items[key]

    def put(self, key: object, value: object) -> None:
        with self._lock:
            self._items[key] = value
            self._items.move_to_end(key)
            while len(self._items) > self._size:
                self._items.popitem(last=False)


_ENUMERATION_WORKER = WorkerProcess()
_RESULTS = _Results(_CACHED_RESULTS)
_SEARCHING = threading.Lock()
"""Held while a search runs, so a request for the same search waits for
its result instead of running it again."""


def enumerate_orderings(
    structure: Structure, sublattice: tuple[str, ...], symprec: float
) -> tuple[EnumeratedOrdering, ...] | NotEnumerated:
    """The distinct antiferromagnetic and ferrimagnetic collinear orderings
    of the ``sublattice`` elements' sites in ``structure`` that spinforge's
    default search gives in cells of up to twice the primitive cell (module
    docstring), in no particular order and empty when there is none; or why
    there was no search, or it did not finish. ``symprec`` is the length
    tolerance, in Angstrom, for the crystal's symmetry and its primitive
    cell.

    Raises ``worker_process.WorkerDied`` if the worker process dies, and
    any other error of the search, re-raised from the worker."""
    from pymatgen.core import Element

    cell = _enumerated_cell(structure, symprec)
    magnetic = tuple(
        index
        for index, number in enumerate(cell.numbers)
        if Element.from_Z(number).symbol in sublattice
    )
    if len(magnetic) > _MAX_MAGNETIC_SITES:
        return NotEnumerated(
            f"the primitive cell has {len(magnetic)} magnetic sites "
            f"({', '.join(sublattice)}), over the {_MAX_MAGNETIC_SITES} this "
            "heuristic enumerates orderings for"
        )
    key = (cell, magnetic, symprec)
    found = _RESULTS.get(key)
    if found is None:
        with _SEARCHING:
            found = _RESULTS.get(key)
            if found is None:
                try:
                    found = _ENUMERATION_WORKER.run(
                        _enumerate, cell, magnetic, symprec, timeout_s=_TIME_LIMIT_S
                    )
                except WorkerTimedOut:
                    return NotEnumerated(
                        f"the ordering search did not finish within {_TIME_LIMIT_S:g} s"
                    )
                _RESULTS.put(key, found)
    if isinstance(found, NotEnumerated):
        return found
    return tuple(EnumeratedOrdering(o.structure.copy(), o.kind) for o in found)


def _enumerated_cell(structure: Structure, symprec: float) -> _Cell:
    """moyopy's primitive standardized cell of ``structure`` at ``symprec``,
    derived again from itself until its space group and atom count stop
    changing (module docstring), in ``structure``'s orientation. Each pass
    can only add operations or remove atoms, so it settles in a few."""
    from moyopy import MoyoDataset
    from moyopy.interface import MoyoAdapter

    cell = MoyoAdapter.from_structure(structure)
    found = None
    while True:
        dataset = MoyoDataset(cell, symprec=symprec, rotate_basis=False)
        cell = dataset.prim_std_cell
        if (dataset.number, cell.num_atoms) == found:
            break
        found = (dataset.number, cell.num_atoms)
    return _Cell(
        tuple(tuple(row) for row in cell.basis),
        tuple(tuple(position) for position in cell.positions),
        tuple(cell.numbers),
    )


def _enumerate(
    cell: _Cell, magnetic: tuple[int, ...], symprec: float
) -> tuple[EnumeratedOrdering, ...] | NotEnumerated:
    """Worker side of ``enumerate_orderings``: the search on ``cell``, whose
    ``magnetic`` sites carry the moments."""
    adapted = _adapted_structures(cell, magnetic, symprec)
    if isinstance(adapted, NotEnumerated):
        return adapted
    combinations = sum(
        2 ** (len(a.grouped_magnetic_moments_basis) - 1) for a in adapted
    )
    if combinations > _MAX_SIGN_COMBINATIONS:
        return NotEnumerated(_TOO_MANY)
    action = _action(cell, magnetic, symprec)
    patterns: dict[int, list[np.ndarray]] = {}
    for structure in adapted:
        for phi, spins in _patterns(structure, cell, magnetic):
            patterns.setdefault(phi, []).append(spins)
    keys = np.unique(
        np.concatenate(
            [
                _class_keys(phi, np.concatenate(found), action)
                for phi, found in patterns.items()
            ]
            or [np.zeros(0, dtype=np.int64)]
        )
    )
    return tuple(
        EnumeratedOrdering(_ordering(int(key), cell, magnetic), _kind(int(key), action))
        for key in keys
    )


def _adapted_structures(
    cell: _Cell, magnetic: tuple[int, ...], symprec: float
) -> list[SpinSymmetryAdaptedStructure] | NotEnumerated:
    """spinforge's collinear SSA structures of ``cell`` at ``_K_INDICES``
    whose site groups cover every magnetic site, or ``NotEnumerated`` when
    spinforge refuses the cell (``_SPINFORGE_REFUSALS``). Any other
    ``ValueError`` of spinforge propagates."""
    from loguru import logger
    from moyopy import Cell
    from spinforge.configuration import SSAGenerator
    from spinspg.spin import SpinOnlyGroupType

    logger.disable("spinforge")
    try:
        generator = SSAGenerator(
            prim_cell=Cell(cell.lattice, cell.positions, cell.numbers),
            magnetic_site_indices=list(magnetic),
            symprec=symprec,
            **_GENERATOR_DEFAULTS,
        )
        found = [
            adapted
            for k_index in _K_INDICES
            for _spin_only, _spin_space_group, adapted in generator.enumerate(
                spin_only_group_type=SpinOnlyGroupType.COLLINEAR,
                k_index=k_index,
                **_SEARCH_DEFAULTS,
            )
        ]
    except ValueError as error:
        if not any(refusal in str(error) for refusal in _SPINFORGE_REFUSALS):
            raise
        return NotEnumerated(_REFUSED)
    return [
        adapted
        for adapted in found
        if adapted.grouped_magnetic_moments_basis
        and set().union(*adapted.grouped_magnetic_moments_basis)
        == set(adapted.supercell.map_sites(magnetic))
    ]


def _action(cell: _Cell, magnetic: tuple[int, ...], symprec: float) -> _Action:
    """The space-group operations of the exactly symmetric ``cell`` on its
    ``magnetic`` sites."""
    from moyopy import Cell, MoyoDataset

    dataset = MoyoDataset(
        Cell(cell.lattice, cell.positions, cell.numbers),
        symprec=symprec,
        rotate_basis=False,
    )
    positions = np.asarray(cell.positions)[list(magnetic)]
    rotations = np.asarray(dataset.operations.rotations, dtype=int)
    images = (
        np.einsum("oij,sj->osi", rotations, positions)
        + np.asarray(dataset.operations.translations)[:, None, :]
    )
    differences = images[:, :, None, :] - positions[None, None, :, :]
    destinations = np.argmin(
        np.abs(differences - np.rint(differences)).max(axis=3), axis=2
    )
    offsets = np.rint(images - positions[destinations]).astype(int)
    inverses = np.rint(np.linalg.inv(rotations)).astype(int)
    return _Action(inverses, destinations, offsets)


def _patterns(
    adapted: SpinSymmetryAdaptedStructure, cell: _Cell, magnetic: tuple[int, ...]
) -> Iterator[tuple[int, np.ndarray]]:
    """The non-ferromagnetic patterns (module docstring) of one SSA
    structure's sign combinations, as ``(phi, spins)`` pairs: ``spins[n, i,
    p]`` is combination n's spin on magnetic site i in coset p, both cosets
    alike for phi 0."""
    supercell = adapted.supercell
    transformation = np.rint(
        np.asarray(supercell.basis) @ np.linalg.inv(np.asarray(cell.lattice))
    ).astype(int)
    phi = _sublattice_phi(transformation)
    sites = supercell.map_sites(magnetic)
    coordinates = np.asarray(supercell.positions)[sites] @ transformation
    positions = np.asarray(cell.positions)[list(magnetic)]
    differences = coordinates[:, None, :] - positions[None, :, :]
    slots = np.argmin(np.abs(differences - np.rint(differences)).max(axis=2), axis=1)
    cosets = np.rint(differences[np.arange(len(sites)), slots]) @ _phi_vector(phi) % 2

    groups = list(adapted.grouped_magnetic_moments_basis.values())
    vectors = [adapted.magnetic_moments_basis[indices[0]][sites] for indices in groups]
    axis = next(row for row in vectors[0] if np.linalg.norm(row) > _SIGN_TOLERANCE)
    projected = np.array([vector @ axis for vector in vectors]) / np.linalg.norm(axis)
    signs = np.array(
        [
            (1.0, *flips)
            for flips in itertools.product((1.0, -1.0), repeat=len(groups) - 1)
        ]
    )
    moments = signs @ projected
    moments = moments[(np.abs(moments) > _SIGN_TOLERANCE).all(axis=1)]
    spins = np.zeros((len(moments), len(magnetic), 2), dtype=np.int8)
    for column, (slot, coset) in enumerate(zip(slots, cosets.astype(int), strict=True)):
        spins[:, slot, coset] = np.sign(moments[:, column])
        if not phi:
            spins[:, slot, 1] = spins[:, slot, 0]
    spins = spins[~(spins == spins[:, :1, :1]).all(axis=(1, 2))]
    periodic = (spins[:, :, 0] == spins[:, :, 1]).all(axis=1)
    for pattern_phi, found in ((0, spins[periodic]), (phi, spins[~periodic])):
        if len(found):
            yield pattern_phi, found


def _sublattice_phi(transformation: np.ndarray) -> int:
    """The phi (module docstring) of the lattice whose basis is
    ``transformation``'s rows in the cell's basis: 0 for the cell's own
    lattice, otherwise the one phi every row is even against."""
    if round(abs(np.linalg.det(transformation))) == 1:
        return 0
    return next(
        phi for phi in range(1, 8) if not (transformation @ _phi_vector(phi) % 2).any()
    )


def _phi_vector(phi: int) -> np.ndarray:
    return np.array([(phi >> axis) & 1 for axis in range(3)])


def _phi_number(vector: np.ndarray) -> int:
    return int(sum(int(value) << axis for axis, value in enumerate(vector)))


def _images(phi: int, action: _Action) -> Iterator[tuple[int, np.ndarray]]:
    """Each image of a pattern with ``phi`` under the crystal's operations
    and, for a doubled cell, a translation of L to the other coset: the
    image's phi, and for each of its spin slots (site i, coset p at 2i + p)
    the slot of the pattern it takes its spin from."""
    count = action.destinations.shape[1]
    vector = _phi_vector(phi)
    sites = 2 * np.arange(count)
    for inverse, destinations, offsets in zip(*action, strict=True):
        image_phi = vector @ inverse % 2
        shifts = offsets @ image_phi % 2
        source = np.empty(2 * count, dtype=int)
        for coset in (0, 1):
            source[2 * destinations + (coset + shifts) % 2] = sites + coset
        yield _phi_number(image_phi), source
        if image_phi.any():
            yield _phi_number(image_phi), source.reshape(count, 2)[:, ::-1].reshape(-1)


def _class_keys(phi: int, spins: np.ndarray, action: _Action) -> np.ndarray:
    """Each pattern's class key (module docstring): the smallest ``phi <<
    2m | down`` over its images, ``down`` holding bit 2i + p for a spin-down
    site i in coset p, flipped when the pattern has more spin-down than
    spin-up sites and either way when it has as many."""
    count = spins.shape[1]
    down = (spins.reshape(len(spins), -1) < 0).astype(np.int64)
    weights = np.int64(1) << np.arange(2 * count, dtype=np.int64)
    every = (1 << (2 * count)) - 1
    balance = spins.reshape(len(spins), -1).sum(axis=1)
    keys = np.full(len(spins), np.iinfo(np.int64).max)
    for image_phi, source in _images(phi, action):
        codes = down[:, source] @ weights
        flipped = every ^ codes
        kept = np.where(
            balance > 0,
            codes,
            np.where(balance < 0, flipped, np.minimum(codes, flipped)),
        )
        keys = np.minimum(keys, (image_phi << (2 * count)) | kept)
    return keys


def _kind(key: int, action: _Action) -> OrderingKind:
    """``"afm"`` when an image of ``key``'s pattern is the pattern with
    every spin reversed, otherwise ``"fim"``."""
    count = action.destinations.shape[1]
    phi, code = key >> (2 * count), key & ((1 << (2 * count)) - 1)
    down = np.array([(code >> slot) & 1 for slot in range(2 * count)])
    reversed_code = ((1 << (2 * count)) - 1) ^ code
    weights = 1 << np.arange(2 * count)
    compensated = any(
        image_phi == phi and int(down[source] @ weights) == reversed_code
        for image_phi, source in _images(phi, action)
    )
    return "afm" if compensated else "fim"


def _ordering(key: int, cell: _Cell, magnetic: tuple[int, ...]) -> Structure:
    """``key``'s pattern as a spin-decorated structure: ``cell``, or its
    doubled cell holding the cell's vectors t with phi . t even, Niggli
    reduced."""
    from pymatgen.core import Element, Lattice, Species, Structure

    count = len(magnetic)
    phi, code = _phi_vector(key >> (2 * count)), key & ((1 << (2 * count)) - 1)
    basis = np.eye(3, dtype=int)
    images = [np.zeros(3)]
    if phi.any():
        axis = int(np.flatnonzero(phi)[0])
        basis[:, axis] += phi
        images.append(np.eye(3)[axis])
    slot_of = {site: slot for slot, site in enumerate(magnetic)}
    species, coordinates = [], []
    for site, (position, number) in enumerate(
        zip(cell.positions, cell.numbers, strict=True)
    ):
        symbol = Element.from_Z(number).symbol
        for coset, image in enumerate(images):
            if site in slot_of:
                down = (code >> (2 * slot_of[site] + coset)) & 1
                species.append(Species(symbol, spin=-1.0 if down else 1.0))
            else:
                species.append(Species(symbol))
            coordinates.append(np.asarray(position) + image)
    ordering = Structure(
        Lattice(basis @ np.asarray(cell.lattice)),
        species,
        np.asarray(coordinates) @ np.linalg.inv(basis),
        to_unit_cell=True,
    )
    return ordering.get_reduced_structure("niggli")
