# mMACE

mMACE is a machine-learning model of magnetic materials. Goldilocks uses it
for two things:

| Feature | What mMACE does |
| --- | --- |
| Is it magnetic? (`is_magnetic`) | A classifier reads mMACE's description of the structure and decides magnetic or non-magnetic |
| Rank magnetic orderings (`--rank-with-mmace`, or **Run mMACE** in the Workbench) | Relaxes each candidate's moments on mMACE's energy surface and ranks them by energy per atom |

Both come with the default assets; there is nothing else to set up:

```bash
goldilocks assets install default
```

This downloads the classifier and the mMACE checkpoint (about 80 MB) from
PSDI record [`sgk1t-48m42`](https://data-collections.psdi.ac.uk/records/sgk1t-48m42)
and checks each file. Without them, `is_magnetic` falls back to a rule, and a
ranking comes back unranked with a warning.

A ranking is a guide for choosing which orderings to run in DFT, not a DFT
result.

## Check that it is used

Run `explain` on the bundled bcc iron and look at the source of
`is_magnetic`:

```bash
STRUCTURE="$(goldilocks examples path)/Fe_bcc.cif"
goldilocks explain "$STRUCTURE" --json | python3 -c \
  "import json,sys; print(json.load(sys.stdin)['records']['is_magnetic']['source'])"
```

It prints `ml` when the classifier decided. In the Workbench, the "is
magnetic" field of the Analysis card reads **Goldilocks-ML prediction**.

If it prints `heuristic`, check the install with
`goldilocks assets status models/is-magnetic-classifier`, and check that
`GOLDILOCKS_MACE_BACKBONE` is not set to a wrong file.

## Structure size limit

mMACE's memory grows with the number of atoms: about 6 GB at 200 atoms on
Linux. So neither feature runs on a structure with more than 200 atoms:

- `is_magnetic` uses its next source, and the record says why.
- A ranking whose largest candidate has more than 200 atoms is not started;
  the candidates come back unranked, with the warning
  `magnetic.ordering_ranking_unavailable`.

Change the limit if your machine has the memory:

```bash
export GOLDILOCKS_MMACE_MAX_ATOMS=400
```

## Run it on a GPU

mMACE runs on the CPU unless you choose the GPU:

```bash
export GOLDILOCKS_MMACE_DEVICE=cuda
```

- A pip install from PyPI on Linux already has the CUDA build of PyTorch,
  unless you installed from the CPU index.
- In a source checkout, swap uv's `cpu` group for `cu130` (Linux, NVIDIA
  driver for CUDA 13.0):

  ```bash
  uv sync --no-group cpu --group cu130 --extra http
  ```

- If PyTorch sees no GPU, mMACE runs on the CPU, and the server logs a warning
  at startup.
- On the GPU, Triton writes `~/.triton` on first use, so the server's `HOME`
  must be writable.

GPU memory grows by about 41 MB per atom, so about 8 GB at the 200-atom limit.
The HTTP server keeps one ranking worker warm on the GPU, so a ranking does
not wait for CUDA to start; while a ranking runs there are two such
processes. The GPU's advantage depends on the cell size, so measure both
devices on your structures before you choose.

## Use another copy of the checkpoint

`GOLDILOCKS_MACE_BACKBONE` points both features at another copy of the
checkpoint:

```bash
export GOLDILOCKS_MACE_BACKBONE=/path/to/mmace-matpes-pbe-pretrained.model
```

The classifier checks the file's SHA-256, so it accepts only the checkpoint
from record `sgk1t-48m42`. Leave the variable unset to use the installed one.
