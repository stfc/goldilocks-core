# Workbench

The Workbench is Goldilocks in your browser. Load a structure, check and
change the recommended settings, and download the input files. It gives the
same results as the `goldilocks` command.

## Start it

With Docker:

```bash
docker run --rm --publish 127.0.0.1:8000:8000 ghcr.io/stfc/goldilocks-core
```

Or with pip (see [Install](install.md)):

```bash
pip install "goldilocks-core[http]"
goldilocks assets install all
goldilocks serve http
```

Then open **http://127.0.0.1:8000**.

## Set up a calculation

The page is a row of cards, worked from left to right. In a narrow window,
scroll the row sideways.

1. **Structure Setup.** Drop a CIF or POSCAR on the card, or click **Browse
   files**.
2. **Analysis.** What Goldilocks found: whether the structure is a metal,
   whether it is magnetic, and whether it is a bulk crystal, a slab or a
   molecule. Each value says where it came from, such as a model or a rule.
3. **Advisors.** Choose the task (SCF, relaxation, DOS, band structure or
   phonons), then check each recommended setting. Change any of them; your
   value replaces the recommendation, and the settings that depend on it
   update.
4. **Magnetic Orderings.** Appears when the run is spin-polarized. See
   [Magnetism](#magnetism).
5. **Bundle.** The input files and any warnings. Read the warnings, then click
   **Download (.zip)**.

The zip holds the same files as `goldilocks run --out`. To run them, see
[Run Quantum ESPRESSO](quickstart.md#4-run-quantum-espresso).

If Goldilocks cannot write an input, for example because two settings
contradict each other, the Bundle card says why and suggests a change.

[How settings are chosen](science.md) explains each recommendation.

## Magnetism

- **Is it magnetic?** The Analysis card's "is magnetic" field reads
  **Goldilocks-ML prediction** when the [mMACE](mmace-setup.md) classifier
  decided.
- **Rank orderings.** The Magnetic Orderings card lists the antiferromagnetic
  and ferrimagnetic candidates. Click **Run mMACE** to rank them by energy.
  It takes seconds to minutes; you can keep editing meanwhile. On a shared
  server, rankings wait their turn, and the card shows how many are ahead.
  Loading another structure cancels the ranking.
- **Choose orderings.** Tick the ones you want. The Bundle card's **Magnetic
  ordering** menu lists the ticked ones, and Bundle shows the inputs of the
  one chosen there.
- **Download them.** With several ticked, Bundle's button reads **Download N
  orderings**: one zip with a folder per ordering.

Structures with more than 200 atoms skip mMACE (see [Structure size
limit](mmace-setup.md#structure-size-limit)).

## Share it with others

The Workbench listens only on your own machine (127.0.0.1). Read
[Security](agents.md#security) before you make it reachable from other
machines.

## Problems

- **The page does not load, or shows "Cannot reach Core":** the server has
  stopped. Check its terminal and start it again.
- **"Runtime assets unavailable":** the models or tables are not installed.
  Run `goldilocks assets install all` and restart the server.
- **Port 8000 is already in use:** use another port, such as
  `goldilocks serve http --port 8001`, or `--publish 127.0.0.1:8001:8000`
  with Docker.
