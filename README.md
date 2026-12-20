# Jewish family archive

Tools for researching a Jewish family history with an AI agent, and for building a family
website in which every fact links to a stored document. The skills work with Claude Code and
with Codex. This repository holds no family data. Each family keeps its own data in a private
folder.

## What is here

| Folder | Contents |
|---|---|
| `skills/genealogy-research/` | General genealogy method: evidence levels, identity, negative results, scans, archive requests. Vendored from [sliday/genealogy-research](https://github.com/sliday/genealogy-research) (MIT). |
| `skills/jewish-genealogy/` | Jewish sources by region, Hebrew names and dates, archive letters, the exhibit format and its scripts. |
| `skills/jewish-genealogy/format/` | JSON schemas for the family data. The research writes these files and the site reads them. |

The family site engine will follow in `site/`.

## Install the skills

Clone the repository:

```
git clone https://github.com/<owner>/jewish-family-archive.git
```

**Inside the repository:** Claude Code reads `.claude/skills/` and Codex reads `.agents/skills/`.
Both hold links to the skill folders, so no setup is needed when you start the agent in the
repository folder.

**In any folder:** link the skills into your user skill folder.

```
cd jewish-family-archive
# Claude Code
mkdir -p ~/.claude/skills
ln -s "$PWD/skills/genealogy-research" "$PWD/skills/jewish-genealogy" ~/.claude/skills/
# Codex
mkdir -p ~/.agents/skills
ln -s "$PWD/skills/genealogy-research" "$PWD/skills/jewish-genealogy" ~/.agents/skills/
```

**Claude.ai:** zip each skill folder and upload it in the Claude.ai skill settings.

## Start a family project

Make a private folder outside this repository:

```
our-family/
├── collection.json
├── people.json
├── data/exhibits/
└── research/
```

Start the agent in that folder and ask it to research a person. Keep the folder private, for
example in a private Git repository or a cloud drive.

Check the project at any time:

```
python3 <path-to>/skills/jewish-genealogy/scripts/check_project.py our-family
```

## Rules the agent follows

- Every conclusion has a level: proven, probable, possible, unresolved or disproven.
- Online trees are leads only. Facts come from records.
- A record is attached to a person only when two independent details match.
- The agent does not pay, solve CAPTCHAs, type passwords or send letters without approval.
- Details of living people stay to a minimum.

The full rules are in [skills/jewish-genealogy/SKILL.md](skills/jewish-genealogy/SKILL.md).

## License

MIT. The vendored `genealogy-research` skill keeps its own MIT license.
