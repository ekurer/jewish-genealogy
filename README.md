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
| [site/](site/) | Build an offline family tree, profile pages and a searchable document viewer in English and Hebrew. |
| [examples/fictional-family/](examples/fictional-family/) | An invented family with two branches, four records, a map and sample Hebrew translations. |

## Try the website

Use Python 3.10 or later. Run these commands in the repository.

```sh
python3 skills/jewish-genealogy/scripts/check_project.py examples/fictional-family
python3 site/build.py examples/fictional-family
```

Open `examples/fictional-family/build/family-site/index.html` in a browser. Find Noa Brook,
open the 1948 letter and select Hebrew. You can use the site without a server or an account.

## Install the skills

Clone the repository:

```
git clone https://github.com/ekurer/jewish-family-archive.git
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

## Build a private site

Use only a project you trust. Review the names, notes and scans before you share the result.
The builder does not identify living people, remove personal details or restrict access.
Anyone with the files can read the data in them.

With `our-family` next to this repository, run these commands from the repository.

```sh
python3 skills/jewish-genealogy/scripts/check_project.py ../our-family
python3 site/build.py ../our-family
```

Open `../our-family/build/family-site/index.html`. To share a reading copy, copy the entire
`family-site` folder. It includes the selected media. Rebuilding replaces this folder, so
keep your edits in the project files. Use `--output PATH` to choose another output folder.

To share the editable project, add `--project-media` to the build command. This links to
scans in the project. Keep the generated pages and the data together. Check all project
files before sharing, including records that the site leaves out.

- Choose one or two starting people in `collection.json`. Link each person to records in
  `people.json`. The builder normally uses these links to select exhibits. It skips
  unresolved and disproven links and records.
- The example shows how to add journeys in `places.json`, names in `he/names.txt` and
  record translations in `he/*.json`. Add place names in `he/places.txt` in the same
  format as the names. The site keeps the source text when a translation is missing.
- Optional `website.json` settings include `searchNames` for extra search terms and
  `highlights` for lists of featured record IDs. Both use person IDs as keys.
- The builder accepts JPEG, PNG, WebP and PDF files. It uses ImageMagick 7 (`magick`)
  for smaller image previews when available. Otherwise it shows the original images.
- Existing curated projects can keep their catalogues in `data/site/`. If you use
  `records.json`, it lists the records to include. Image excerpts require ImageMagick
  and a build without `--project-media`. Omitting selected PDF pages requires macOS
  with PDFKit and `osascript`. The project still contains the original PDF.

## Rules the agent follows

- Every conclusion has a level: proven, probable, possible, unresolved or disproven.
- Online trees are leads only. Facts come from records.
- A record is attached to a person only when two independent details match.
- The agent does not pay, solve CAPTCHAs, type passwords or send letters without approval.
- Details of living people stay to a minimum.

The full rules are in [skills/jewish-genealogy/SKILL.md](skills/jewish-genealogy/SKILL.md).

## License

MIT. The vendored `genealogy-research` skill keeps its own MIT license.
The fonts include their SIL Open Font Licenses in `site/fonts/` and `site/hebrew-fonts/`.
The map uses public domain country outlines from [Natural Earth](https://www.naturalearthdata.com/).
