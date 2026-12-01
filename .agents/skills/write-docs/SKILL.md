---
name: write-docs
description: Write or update goldilocks-core documentation. Use when changing README, the user docs under docs/, docs/architecture.md, API examples, CLI docs, or package layout docs.
---

# Write Docs

Use this skill for project documentation changes.

## Goals

- Keep docs current with the branch.
- Prefer terse, direct wording.
- Document actual behavior only. Do not describe planned CLI or API as implemented.
- Keep one canonical API path. Do not add compatibility notes unless backward compatibility was explicitly requested.

## Files

The site is `docs/` built by MkDocs; `mkdocs.yml` holds the nav. Each fact
lives on one page, and other pages link to it:

- `README.md` — what Goldilocks is, install, a first input, the Workbench,
  where to go next. Shown on PyPI, so every link is an absolute URL
  (`https://stfc.github.io/goldilocks-core/...` or
  `https://github.com/stfc/goldilocks-core/...`).
- `docs/science.md` — how each setting is chosen, one topic per section.
- `docs/conventions.md` — defaults and override precedence.
- `docs/cli.md` — commands and flags.
- `docs/agents.md` — MCP and HTTP serving, host configs, the error envelope,
  ranking jobs, the published OpenAPI.
- `docs/pseudopotentials.md` — tables, installation, licences and citations.
- `docs/architecture.md` — module ownership, pipeline boundaries, data
  contracts, implementation details.
- `AGENTS.md` — durable project rules for future agents.

## Workflow

1. Check current code before writing.

   ```bash
   find src/goldilocks_core -maxdepth 2 -type f | sort
   uv run goldilocks --help
   uv run goldilocks capabilities --json
   rg "def |class " src/goldilocks_core
   ```

2. State what is implemented and what is not.

   - `goldilocks_core.service` is a package of plain functions. Each task has
     `advise`, `check`, `generate`, `render_submission` and `to_bundle_input`;
     `service.TASK_PHASES` holds them by task.
   - Quantum ESPRESSO is the only code; there are eight tasks.
   - The `goldilocks` CLI has `run`, `explain`, `inspect`, `settings`,
     `capabilities`, `models`, `assets`, `examples`, `serve` and
     `magnetic-orderings`.
   - The optional `[http]` and `[mcp]` extras serve the same operations
     through `server/_handlers.py`: HTTP routes and five MCP tools, over stdio
     or streamable HTTP.
   - `bundle.publish` writes a complete input directory or ZIP.
   - The Workbench is a stateless browser client of the HTTP API.
   - DFT execution, AiiDA, authentication, sessions, and saved workspaces are
     out of scope.

3. Keep pipeline language consistent.

   ```text
   normalize_structure -> advise -> check -> generate -> render_submission -> to_bundle_input -> publish
   ```

4. Keep package ownership consistent.

   ```text
   inputs/structure.py   -> structure loading and inspection
   inputs/hpc.py         -> HPC cluster profile schema and loader
   analysis/             -> structure facts
   advisors/             -> provenance-backed decisions, one record each
   kmesh.py              -> k-point mesh ladder and conversion
   service/              -> orchestration: advise()/check()/generate()
   checks.py             -> the gate that refuses incomplete requests
   generation/           -> Quantum ESPRESSO rendering
   submission/           -> SLURM script
   bundle.py             -> one directory/ZIP output layout
   capabilities.py       -> coherent catalog snapshot
   assets/, ml/          -> runtime assets and model predictions
   cli/                  -> the goldilocks command
   server/http.py        -> optional HTTP adapter
   server/mcp.py         -> optional MCP adapter (stdio or streamable HTTP)
   web/                  -> Workbench and generated HTTP types
   ```

5. Run checks before committing.

   ```bash
   uv run poe check
   uv run mkdocs build --strict
   ```

   `tests/unit/test_docs_examples.py` checks links, fenced blocks, and the
   inline code spans that name commands, routes and MCP tools.

## Page rules

- Every recommendation topic uses one template:
  1. **Default:** what Goldilocks does, in one paragraph.
  2. **What you can change:** a table of setting → effect.
  3. **Messages:** a table of warning code → meaning → what to do.
- At most one example per rule. Edge cases stay in the tests.
- Do not list record fields one by one; the JSON output describes them.
- Implementation details go to `docs/architecture.md`.
- Each fact lives on one page; other pages link to it.
- README links are absolute URLs, so they work on PyPI.

## Inline code the drift test reads

- A command is a span that starts with `goldilocks`, e.g.
  `goldilocks run STRUCTURE --task band`. Subcommands and flags must exist,
  and a flag goes after the command that takes it. Write placeholders as
  `<name>` or in capitals, and one flag spelling per span.
- An HTTP route is a span with its method, e.g. `POST /explain`. A bare path
  is not checked.
- An MCP tool is a span right before "tool" in a paragraph that mentions MCP
  ("the MCP `explain` tool"), a list after "MCP tools:", or the first column
  of a table headed "Tool".

## Style

- Start each document and section with the reader's task or question.
- Give the next action before caveats or implementation details.
- Context check every sentence and section. If a phrase refers to an earlier
  design, an unnamed asset, or a failure the reader has not met, introduce the
  subject first or remove the phrase.
- Example: write `Heavy p-, d- and f-block elements can need SOC`, not `This
  replaced the earlier row >= 5 rule`.
- Example: name each asset that the user must install. Do not write `the other
  two assets` unless the preceding text names them.
- Keep user guides about user tasks.
- Be terse. Use short sections.
- Use one-line shell commands. Do not use `\` line continuations.
- Avoid roadmap promises in user-facing docs.
- If something is future work, say `not implemented yet`.
- Do not use flowery language.
- `mkdocs.yml` enables no Mermaid; use a `text` block for a pipeline.

## Common mistakes

- Documenting planned CLI commands as current commands.
- Repo-relative links in README.md.
- Repeating a fact on a second page instead of linking to it.
- Mixing structure loading and structure analysis ownership.
- Adding compatibility aliases or migration paths without explicit request.
