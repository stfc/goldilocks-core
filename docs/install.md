# Install

Three ways to run Goldilocks. All give the same recommendations and write the
same input files.

| Way | You need | You get |
| --- | --- | --- |
| [Docker](#docker) | Docker | The Workbench in your browser |
| [pip](#pip) | Python 3.12 or newer, on Linux (x86-64) or macOS 14+ with Apple silicon | The `goldilocks` command and the Python library |
| [pip with the Workbench](#pip-with-the-workbench) | The same | The command, the library and the Workbench |

On Windows, use Docker, or pip inside WSL. Intel Macs and macOS 13 or older
have no PyTorch build that Goldilocks can use: use Docker there. On ARM Linux,
one dependency (dscribe) compiles from source, so a C++ compiler is needed.

## Docker

```bash
docker run --rm --publish 127.0.0.1:8000:8000 ghcr.io/stfc/goldilocks-core
```

Open **http://127.0.0.1:8000** and follow the [Workbench guide](workbench.md).
Stop it with Ctrl+C.

The image already holds the models and every pseudopotential table. It is
built for x86-64; on Apple silicon, Docker runs it more slowly, under
emulation. To keep a fixed version, add it as the tag, such as
`ghcr.io/stfc/goldilocks-core:<version>`, with a version from the
[releases page](https://github.com/stfc/goldilocks-core/releases).

## pip

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install goldilocks-core
goldilocks assets install default
```

The first two lines make a virtual environment, which recent Linux and
Homebrew Pythons require; activate it again in each new terminal. The last
command downloads the models and the default pseudopotential table, once. Check that it works on the bundled silicon:

```bash
goldilocks run "$(goldilocks examples path)/Si.cif" --out si-run
```

Then continue with [First calculation](quickstart.md).

**Smaller install without a GPU.** On Linux, pip installs the CUDA build of
PyTorch, which is several GB. You need a GPU only to run mMACE on one (see
[mMACE](mmace-setup.md#run-it-on-a-gpu)). Otherwise, install the smaller CPU
build:

```bash
pip install goldilocks-core --extra-index-url https://download.pytorch.org/whl/cpu
```

## pip with the Workbench

```bash
pip install "goldilocks-core[http]"
goldilocks assets install all
goldilocks serve http
```

Open **http://127.0.0.1:8000**. `all` installs every pseudopotential table, so
you can switch functional in the browser.

## Models and pseudopotential tables

Goldilocks downloads its models and tables separately from the package, and
checks each file's SHA-256.

| Profile | Contents |
| --- | --- |
| `default` | The k-point model, the metal/insulator classifiers, the magnetic classifier with mMACE (about 80 MB), and the PseudoDojo PBEsol efficiency table |
| `all` | Every model and every table: PseudoDojo (PBE, PBEsol, LDA; lanthanides; fully relativistic) and SSSP (PBE, PBEsol) |

```bash
goldilocks assets install default    # or: all, or one table id
goldilocks assets status default     # what is installed
goldilocks assets verify default     # check every file again
```

Installing again downloads only what is missing. If a run needs a table that
is not installed, `goldilocks run` stops and names it; add `--fetch-missing`
to install it instead.

The files are stored in `~/.local/share/goldilocks/assets`, or
`$XDG_DATA_HOME/goldilocks/assets`. Set `GOLDILOCKS_ASSET_ROOT` to keep them
elsewhere, such as a shared directory on a cluster.

## Use it from an AI assistant

```bash
pip install "goldilocks-core[mcp]"
goldilocks serve mcp
```

[Use from an agent](agents.md) shows how to connect an MCP host, and covers
the HTTP API.

## Update

```bash
pip install --upgrade goldilocks-core
goldilocks assets install default
```

A new version can need new models or tables; the second command fetches only
those. For Docker, run `docker pull ghcr.io/stfc/goldilocks-core`.

## From a source checkout

To work on Goldilocks itself, see [Contributing](architecture.md) and the
[Workbench development guide](https://github.com/stfc/goldilocks-core/blob/main/web/README.md).
In a checkout, put `uv run` in front of each `goldilocks` command.
