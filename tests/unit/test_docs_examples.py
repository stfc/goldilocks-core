"""Check documentation links, Python imports, the CLI commands, HTTP routes
and MCP tools that README.md, docs/ and the skills name, and the
pseudopotential table spin-orbit coupling selects.

The drift check reads three kinds of inline code span, outside fenced blocks
(#301, #314); ``inline_code_problems`` is the entry point:

- a command: ``goldilocks`` and its arguments, optionally after
  environment assignments, ``uv run``, ``uvx`` with its options, or a host
  CLI's ``... --``. Every subcommand must exist, every flag must belong to
  the command it follows (argparse's scoping), and a span that gives flags
  must name a whole command, not a command group;
- an HTTP route: ``METHOD /path``, e.g. ``POST /explain``; a path parameter
  matches any name (``{id}`` for ``{job_id}``). A bare path is not checked;
- an MCP tool: a name, or a list of names, right after "MCP tool" or "MCP
  tools" ("MCP tools: `explain` and `run`"); right before "tool" or "tools"
  in a paragraph, or under a heading, that mentions MCP ("the MCP `explain`
  tool"); or the first cell of each row of a table whose first header cell
  is "Tool" or "MCP tool". "HTTP/MCP `overrides`" names no tool.

Fenced ``bash`` blocks get the same command check.
"""

from __future__ import annotations

import argparse
import ast
import re
import shlex
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from goldilocks_core.advisors.pseudo_selection import (
    pseudo_requirements,
    select_pseudopotential_table,
)
from goldilocks_core.assets.pseudopotentials.registry import PseudoTable, load_tables
from goldilocks_core.cli.core import build_parser
from goldilocks_core.resolution import FieldState, Unavailable

ROOT = Path(__file__).resolve().parents[2]
DOC_FILES = sorted(
    [
        ROOT / "README.md",
        *(ROOT / "docs").glob("*.md"),
        ROOT / "web" / "README.md",
        ROOT / "src" / "goldilocks_core" / "examples" / "structures" / "README.md",
    ]
)
SKILL_FILES = sorted((ROOT / ".agents").rglob("*.md"))
_FENCE = re.compile(r"^```(\w+)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_DOC_LINK = re.compile(r"\]\((?!https?://)([^)#]+(?:\.md)?)(?:#[^)]*)?\)")

_FENCE_OPEN = re.compile(r"\s*(`{3,}|~{3,})")
_HEADING = re.compile(r"#{1,6}\s")
_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_GOLDILOCKS_WORD = re.compile(r"(?<![\w./-])goldilocks(?=\s|$)")
_SUBSTITUTION = re.compile(r"\$\(([^()]*)\)")
_PLACEHOLDER = re.compile(r"<[^<>\s][^<>]*>")
_CAPITALS = re.compile(r"[A-Z][A-Z0-9_]*")
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=.*")
_OPERATOR = re.compile(r"[();<>|&]+")
_UV_VALUE_OPTIONS = frozenset(
    {"--from", "--with", "--extra", "--group", "--python", "-p", "--directory"}
)
_ROUTE = re.compile(r"(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) (/[^\s?]*)(?:\?\S*)?")
_PATH_PARAMETER = re.compile(r"\{[^}]*\}")
_NAME = re.compile(r"[A-Za-z_][\w-]*")
_NAME_SEPARATOR = re.compile(r"\s*,\s*(?:(?:and|or)\s+)?|\s+(?:and|or)\s+|\s*/\s*")
_AFTER_MCP_TOOLS = re.compile(r"\bMCP\s+tools?:?\s+$")
_BEFORE_TOOL = re.compile(r"\s+(?:MCP\s+)?tools?\b")
_MENTIONS_MCP = re.compile(r"\bMCP\b")
_TOOL_HEADERS = frozenset({"tool", "mcp tool"})


def _blocks(text: str) -> list[tuple[str, str]]:
    return [(language, body) for language, body in _FENCE.findall(text)]


def _relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


@dataclass(frozen=True, slots=True)
class Vocabulary:
    """What documentation may name: the CLI's parser, the HTTP routes as
    ``(method, path)`` with each path parameter written ``{}``, and the MCP
    tool names."""

    parser: argparse.ArgumentParser
    routes: frozenset[tuple[str, str]]
    tools: frozenset[str]


def live_vocabulary() -> Vocabulary:
    """The vocabulary of this checkout: ``build_parser()``, the routes of
    ``create_app()`` and the tools of ``create_server()``. Needs the http and
    mcp extras."""
    import anyio

    from goldilocks_core.server.http import create_app
    from goldilocks_core.server.mcp import create_server

    routes = frozenset(
        (method, _PATH_PARAMETER.sub("{}", route.path))
        for route in create_app().routes
        for method in getattr(route, "methods", None) or ()
    )
    tools = frozenset(tool.name for tool in anyio.run(create_server().list_tools))
    return Vocabulary(parser=build_parser(), routes=routes, tools=tools)


def _subcommands(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def cli_problems(arguments: list[str], parser: argparse.ArgumentParser) -> list[str]:
    """What is wrong with ``goldilocks <arguments>``: an unknown subcommand,
    a flag the command it follows does not take, or flags given to a command
    group without its subcommand. Positional values are not checked, and a
    capitalized placeholder (``COMMAND``) where a subcommand belongs ends the
    check. Returns at most one problem."""
    command = "goldilocks"
    flagged = False
    words = iter(arguments)
    for word in words:
        if word.startswith("-") and word != "-":
            flag, assigned, _ = word.partition("=")
            action = parser._option_string_actions.get(flag)
            if action is None:
                return [f"'{command}' has no {flag} flag"]
            flagged = flagged or not isinstance(action, argparse._HelpAction)
            if action.nargs != 0 and not assigned:
                next(words, None)
            continue
        subcommands = _subcommands(parser)
        if not subcommands:
            continue
        if _CAPITALS.fullmatch(word):
            return []
        if word not in subcommands:
            return [f"'{command}' has no subcommand {word!r}"]
        parser = subcommands[word]
        command = f"{command} {word}"
    if flagged and (subcommands := _subcommands(parser)):
        return [f"'{command}' takes flags after one of {', '.join(subcommands)}"]
    return []


def _goldilocks_arguments(words: list[str]) -> list[str] | None:
    """The arguments one shell command passes to ``goldilocks``, or ``None``
    when it does not run it. Environment assignments, ``uv run`` and ``uvx``
    with their options, and a host CLI's ``... --`` may come first."""
    if "--" in words:
        words = words[words.index("--") + 1 :]
    position = 0
    while position < len(words) and _ASSIGNMENT.fullmatch(words[position]):
        position += 1
    if words[position : position + 2] == ["uv", "run"] or (
        words[position : position + 1] == ["uvx"]
    ):
        position += 2 if words[position] == "uv" else 1
        while position < len(words) and words[position].startswith("-"):
            position += 2 if words[position] in _UV_VALUE_OPTIONS else 1
    if words[position : position + 1] == ["goldilocks"]:
        return words[position + 1 :]
    return None


def goldilocks_commands(shell: str) -> list[list[str]]:
    """The arguments of every ``goldilocks`` command in one line of shell,
    including those inside ``$(...)``. A ``<placeholder>`` reads as one
    capitalized word. Raises ``ValueError`` on unbalanced quotes."""
    inner = [
        command
        for substitution in _SUBSTITUTION.findall(shell)
        for command in goldilocks_commands(substitution)
    ]
    outer = _PLACEHOLDER.sub("PLACEHOLDER", _SUBSTITUTION.sub("SUBSTITUTION", shell))
    lexer = shlex.shlex(outer, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    commands: list[list[str]] = [[]]
    for word in lexer:
        if _OPERATOR.fullmatch(word):
            commands.append([])
        else:
            commands[-1].append(word)
    found = [_goldilocks_arguments(words) for words in commands]
    return inner + [arguments for arguments in found if arguments is not None]


def command_problems(shell: str, parser: argparse.ArgumentParser) -> list[str]:
    """``cli_problems`` for every ``goldilocks`` command in ``shell``."""
    if not _GOLDILOCKS_WORD.search(shell):
        return []
    try:
        commands = goldilocks_commands(shell)
    except ValueError as error:
        return [f"does not parse as shell: {error}"]
    return [
        problem for arguments in commands for problem in cli_problems(arguments, parser)
    ]


def route_problems(span: str, routes: frozenset[tuple[str, str]]) -> list[str]:
    """A ``METHOD /path`` span that names no route in ``routes``."""
    match = _ROUTE.fullmatch(span)
    if match is None:
        return []
    method, path = match.groups()
    if (method, _PATH_PARAMETER.sub("{}", path)) in routes:
        return []
    return [f"no HTTP route {method} {path}"]


def _prose(text: str) -> list[str]:
    """``text``'s lines with every fenced block's lines emptied."""
    lines = text.split("\n")
    fence = None
    for index, line in enumerate(lines):
        if fence is None and (opening := _FENCE_OPEN.match(line)):
            fence = opening.group(1)
        elif fence is None:
            continue
        elif re.fullmatch(rf"\s*{fence[0]}{{{len(fence)},}}\s*", line):
            fence = None
        lines[index] = ""
    return lines


def _paragraphs(text: str) -> Iterator[tuple[int, str, str]]:
    """Each paragraph outside fenced blocks: its first line number, the
    heading above it, and its text."""
    heading, first, block = "", 0, []
    for number, line in enumerate([*_prose(text), ""], start=1):
        if line.strip() and not _HEADING.match(line):
            first = first if block else number
            block.append(line)
            continue
        if block:
            yield first, heading, "\n".join(block)
            block = []
        heading = line if _HEADING.match(line) else heading


def _span_text(match: re.Match[str]) -> str:
    return " ".join(match.group(2).split())


def _tool_spans(
    paragraph: str, heading: str, spans: list[re.Match[str]]
) -> list[re.Match[str]]:
    """The spans of ``paragraph`` written as MCP tool names (module
    docstring)."""
    groups: list[list[re.Match[str]]] = []
    for span in spans:
        between = paragraph[groups[-1][-1].end() : span.start()] if groups else ""
        if groups and _NAME_SEPARATOR.fullmatch(between):
            groups[-1].append(span)
        else:
            groups.append([span])
    about_mcp = bool(_MENTIONS_MCP.search(f"{heading}\n{paragraph}"))
    tools = []
    for group in groups:
        after_mcp = _AFTER_MCP_TOOLS.search(paragraph[: group[0].start()])
        before_tool = _BEFORE_TOOL.match(paragraph[group[-1].end() :])
        if after_mcp or (about_mcp and before_tool):
            tools += [span for span in group if _NAME.fullmatch(_span_text(span))]
    rows = paragraph.split("\n")
    header = rows[0].strip().strip("|").split("|")[0]
    if rows[0].lstrip().startswith("|") and header.strip(" *`").lower() in (
        _TOOL_HEADERS
    ):
        offset = len("\n".join(rows[:2])) + 1
        for row in rows[2:]:
            first_cell = row.strip().strip("|").split("|")[0]
            start = offset + row.index(first_cell)
            tools += [
                span
                for span in spans
                if start <= span.start() < start + len(first_cell)
            ]
            offset += len(row) + 1
    return tools


def inline_code_problems(text: str, vocabulary: Vocabulary) -> list[str]:
    """Every inline code span of the Markdown ``text`` that names a command,
    flag, HTTP route or MCP tool ``vocabulary`` lacks, as
    ``"<line>: `<span>`: <problem>"``."""
    problems = []
    for first, heading, paragraph in _paragraphs(text):
        spans = list(_SPAN.finditer(paragraph))
        tools = {span.start() for span in _tool_spans(paragraph, heading, spans)}
        for span in spans:
            content = _span_text(span)
            found = command_problems(content, vocabulary.parser)
            found += route_problems(content, vocabulary.routes)
            if span.start() in tools and content not in vocabulary.tools:
                found.append(f"no MCP tool {content}")
            line = first + paragraph.count("\n", 0, span.start())
            problems += [f"{line}: `{content}`: {problem}" for problem in found]
    return problems


@pytest.fixture(scope="module")
def vocabulary() -> Vocabulary:
    pytest.importorskip("fastapi")
    pytest.importorskip("mcp")
    return live_vocabulary()


@pytest.mark.parametrize("path", [*DOC_FILES, *SKILL_FILES], ids=_relative)
def test_inline_code_names_real_commands_routes_and_tools(
    path: Path, vocabulary: Vocabulary
) -> None:
    problems = inline_code_problems(path.read_text(), vocabulary)

    assert not problems, f"{_relative(path)}:\n" + "\n".join(problems)


def test_drift_check_accepts_the_written_conventions(vocabulary: Vocabulary) -> None:
    text = """\
Run `goldilocks explain STRUCTURE --task band --json`, `goldilocks --help`,
`goldilocks models --json list`, `goldilocks assets install <id>` and
`claude mcp add goldilocks -- uvx --from "goldilocks-core[mcp]" goldilocks
serve mcp --publish-root /abs/dir`. Poll `GET /magnetic-orderings/rank/{id}`
and cancel with `DELETE /magnetic-orderings/rank/{job_id}`.

The MCP `explain` and `run` tools read HTTP/MCP `structure_content` and
need the `[mcp]` extra. MCP tools: `magnetic_orderings`.

The `agent` tool belongs to a different host.

```bash
goldilocks compute structure.cif
```

| Tool | Writes |
| --- | --- |
| `inspect_structure` | nothing |
"""
    assert inline_code_problems(text, vocabulary) == []


def test_drift_check_names_each_unknown_command_flag_route_and_tool(
    vocabulary: Vocabulary,
) -> None:
    text = """\
Run `goldilocks compute x.cif`, `goldilocks --version`,
`goldilocks explain x.cif --out run-dir`, `goldilocks models --json` and
`goldilocks models list --json`.

Call `POST /compute` or the MCP `compute` tool. MCP tools: `explain` and
`recommend`.

| MCP tool | Does |
| --- | --- |
| `advise` | nothing |
"""
    assert inline_code_problems(text, vocabulary) == [
        "1: `goldilocks compute x.cif`: 'goldilocks' has no subcommand 'compute'",
        "1: `goldilocks --version`: 'goldilocks' has no --version flag",
        "2: `goldilocks explain x.cif --out run-dir`: "
        "'goldilocks explain' has no --out flag",
        "2: `goldilocks models --json`: "
        "'goldilocks models' takes flags after one of list, show",
        "3: `goldilocks models list --json`: "
        "'goldilocks models list' has no --json flag",
        "5: `POST /compute`: no HTTP route POST /compute",
        "5: `compute`: no MCP tool compute",
        "6: `recommend`: no MCP tool recommend",
        "10: `advise`: no MCP tool advise",
    ]


@pytest.mark.parametrize("path", [*DOC_FILES, *SKILL_FILES], ids=_relative)
def test_doc_links_resolve(path: Path) -> None:
    for match in _DOC_LINK.finditer(path.read_text()):
        target = match.group(1)
        resolved = (path.parent / target).resolve()
        assert resolved.is_file(), f"{_relative(path)} links to missing {target}"


@pytest.mark.parametrize(
    ("path", "index", "language", "body"),
    [
        pytest.param(path, index, language, body, id=f"{_relative(path)}#{index}")
        for path in [*DOC_FILES, *SKILL_FILES]
        for index, (language, body) in enumerate(_blocks(path.read_text()))
    ],
)
def test_fenced_blocks(path: Path, index: int, language: str, body: str) -> None:
    label = f"{_relative(path)}:{index}"
    if language == "python":
        _check_python(body, label)
    elif language == "bash":
        _check_bash(body, label)


def _check_python(body: str, label: str) -> None:
    tree = ast.parse(body, filename=label)
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or not node.module:
            continue
        if node.module == "goldilocks_core" or node.module.startswith(
            "goldilocks_core."
        ):
            module = __import__(node.module, fromlist=["__package__"])
            for alias in node.names:
                assert hasattr(module, alias.name), (
                    f"{label} imports {alias.name!r}, which "
                    f"{node.module} does not export"
                )


def _check_bash(body: str, label: str) -> None:
    parser = build_parser()
    problems = [
        problem
        for line in body.replace("\\\n", " ").splitlines()
        for problem in command_problems(line, parser)
    ]
    assert not problems, f"{label}: " + "; ".join(problems)


def test_cli_reference_spells_out_the_task_choices() -> None:
    """docs/cli.md lists ``--task``'s choices: the ones ``run`` accepts, in
    its order."""
    run = _subcommands(build_parser())["run"]
    (task,) = [action for action in run._actions if "--task" in action.option_strings]
    documented = re.search(
        r"`--task \{([\w,-]+)\}`", (ROOT / "docs" / "cli.md").read_text()
    )

    assert documented is not None, "docs/cli.md does not list --task's choices"
    assert documented.group(1).split(",") == list(task.choices)


def _section(path: Path, heading: str) -> str:
    """The whitespace-normalized text of the `## heading` section of `path`."""
    text = path.read_text()
    start = text.index(f"\n## {heading}\n")
    end = text.find("\n## ", start + 1)
    return " ".join(text[start : end if end != -1 else len(text)].split())


def _pb_table(
    table_id: str | None, *, spin_orbit_enabled: bool
) -> FieldState[PseudoTable]:
    return select_pseudopotential_table(
        load_tables(),
        table_id=table_id,
        elements={"Pb"},
        requirements=pseudo_requirements(
            "PBEsol", spin_orbit_enabled=spin_orbit_enabled
        ),
    )


def test_pseudopotentials_page_names_the_table_spin_orbit_coupling_selects() -> None:
    """Unpinned, SOC makes selection take the fully relativistic table of the
    same provider, functional and accuracy, and a pinned scalar table is
    refused, not changed. The page states both outcomes as the code produces
    them, and its install example relies on selection instead of a pin (#179)."""
    scalar = _pb_table(None, spin_orbit_enabled=False).value
    full = _pb_table(None, spin_orbit_enabled=True).value
    assert (scalar.relativistic, full.relativistic) == ("scalar", "full")
    assert (full.provider, full.functional, full.accuracy) == (
        scalar.provider,
        scalar.functional,
        scalar.accuracy,
    )

    page = ROOT / "docs" / "pseudopotentials.md"
    choose = _section(page, "Choose a table")
    documented = re.search(
        r"fcc Pb under PBEsol goes from `([\w-]+)` to `([\w-]+)`", choose
    )
    assert documented is not None, (
        "docs/pseudopotentials.md does not name the table SOC selects for fcc Pb"
    )
    assert documented.groups() == (scalar.id, full.id)
    assert "does not change the table selection" not in choose
    pinned = _pb_table(scalar.id, spin_orbit_enabled=True)
    assert isinstance(pinned, Unavailable)
    assert pinned.reason.split("does not satisfy the request: ")[1] in choose

    (install,) = [
        body
        for language, body in _blocks(page.read_text())
        if language == "bash" and "goldilocks explain" in body
    ]
    assert f"goldilocks assets install {full.id}\n" in install
    assert "--set spin_orbit_coupling=true" in install
    assert "pseudo_table_id" not in install
