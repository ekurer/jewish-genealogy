# Agent instructions

This repository is public. It holds research skills and tools for Jewish family history. It
holds no family data.

## Skills

- `skills/genealogy-research/` is the general method, vendored unchanged from
  [sliday/genealogy-research](https://github.com/sliday/genealogy-research) (MIT). Do not edit it
  here. Update it from upstream and record the commit in `skills/UPSTREAM.md`.
- `skills/jewish-genealogy/` adds Jewish sources, rules and the data format. Read
  `skills/genealogy-research/SKILL.md`, then `skills/jewish-genealogy/SKILL.md`, before any
  research task.
- `.claude/skills/` and `.agents/skills/` hold links to these folders, so Claude Code and Codex
  find the skills when they run in this repository.

## Rules for changes

- Never add family data: records, images, recordings, research notes, people files, names of
  private people or details of living people. Examples use invented or public data only.
- A change to a schema in `skills/jewish-genealogy/format/` needs a matching change in the
  scripts and in every reader of the format.
- Before you add a source to `references/sources-by-region.md`, open its page and confirm what
  the row says. Do not invent series numbers, years or coverage.
- Write in plain, short English sentences. Do not use em dashes.
- Run `python3 -m py_compile skills/jewish-genealogy/scripts/*.py` after a script change.
