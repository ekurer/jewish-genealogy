---
name: jewish-genealogy
description: >
  Use for Jewish family history research, mainly Ashkenazi families from Central and Eastern
  Europe and their later homes in England, Israel, the Americas and elsewhere. Covers Hebrew,
  Yiddish and civil names, Hebrew dates, community and synagogue records, Holocaust sources,
  migration, gravestones, archive letters, and storing each record as a cited exhibit for a
  family website. Use together with the genealogy-research skill, which holds the general method.
---

# Jewish genealogy

This skill adds Jewish sources, rules and a storage format to the general method in the
`genealogy-research` skill. Read that skill's `SKILL.md` first, then this file. Where the two
differ, this file wins.

From `genealogy-research`, use in particular:
- the five conclusion levels: Proven, Probable, Possible, Unresolved, Disproven
- source independence: an index, a transcription and a tree copied from one register are one source
- qualified negative results: write "not found" only when the right place, years, record type
  and spelling variants were covered
- searches in the record's language and script

Do not use its Obsidian vault layout, PDF report or GEDCOM tools unless the user asks for them.
The project layout below replaces them.

## Project layout

The family's data stays in a private project folder. Never put family data in this skill's
repository.

```
<project>/
├── collection.json        family lines, root people, sibling order (see format/)
├── people.json            one entry per person (see format/)
├── data/exhibits/<id>/    one folder per record: exhibit.json and its images
└── research/
    ├── findings-log.md    merged conclusions, each with its sources
    ├── search-log.md      one row per search
    ├── requests/          archive letters and replies
    └── notes/             one note file per research task
```

The JSON formats are in this skill's `format/` folder. The family website reads them, so keep
to the schemas. Check a project with `python3 <skill>/scripts/check_project.py <project>`, where
`<skill>` is this skill's folder.

## Rules

1. **Evidence.** Contemporary written records outrank later memory. Published, sourced
   genealogies outrank unsourced trees. Online trees (Geni, MyHeritage, Ancestry, FamilySearch
   Family Tree, WikiTree) are leads only. Never copy their content into notes or exhibits as
   fact. Find the record that the tree relies on. When sources disagree, choose, give the
   reason, and record the other version.
2. **Identity.** Do not attach a record to a person unless at least two independent details
   match, for example parents' names, birthplace, spouse or address. Write "Probable" or
   "Possible" when the match is not proven.
3. **Names that differ.** Two different names for one person are a question to research. Do
   not assume that they are forms of one name. Check [names and dates](references/names-and-dates.md)
   for known equivalents, and treat a dictionary equivalence as a lead only.
4. **Exhibits.** Every fact on the family site links to an exhibit: a stored record with its
   images, a verbatim transcription and a full citation. Store each record with
   `python3 <skill>/scripts/add_exhibit.py`. Exhibit IDs are `<year>-<person>-<record>`, lowercase, with
   hyphens. Check that the ID is not already in use. Set `status` to the conclusion level for
   the claim that the record is about the named person.
5. **Downloads.** Download one document at a time. Move only the file that you just downloaded,
   identified by its exact name. Before you store an image, check it with `hash_artifact.py` from
   the `genealogy-research` skill's `scripts/` folder. The check catches a login or error page
   saved as an image.
6. **Sites and accounts.** Use your own browser tab and do not close tabs that you did not open.
   Work slowly on commercial sites. Never solve a CAPTCHA, never type a password and never get
   around a paywall. Ask the user, and continue with other work while you wait.
7. **Money.** Do not pay for or order anything. List paid options (record, archive, price, what
   it can add) for the user to decide.
8. **Letters to archives and relatives.** Draft each letter in the recipient's language with an
   English or Hebrew translation for the user. Send only after the user approves the exact text.
   See [archive letters](references/archive-letters.md).
9. **Privacy.** For living people, record only names and relationships unless the user asks for
   more. Set `living` in `people.json` when you know it. The site shows only a name for anyone who
   may be living, and leaves out their records. Keep sensitive material (causes of death, family conflicts, health) out of notes and
   out of the site. Do not commit family data to a public repository.
10. **Notes.** Put a source link next to each claim. Log each search in `research/search-log.md`:
    date, site or archive, names and spellings, places and years covered, result (found, not
    found, not indexed, not online, blocked).

## Where to start

Work from the most recent generation back. For each person:

1. Family materials: documents, photos, letters, recordings, and interviews with older relatives.
2. The gravestone: the Hebrew name and the father's Hebrew name give the next generation.
3. Civil records of the last country of residence: births, marriages, deaths, censuses.
4. Naturalisation, aliens registration and passenger lists: they often give the town of origin.
5. The town of origin: community and civil registers, as of the event year.
6. Holocaust sources for relatives who stayed in Europe.
7. Newspapers, yizkor books, landsmanshaft records and community histories.

Regional sources are in [sources by region](references/sources-by-region.md).

## References

- [Sources by region](references/sources-by-region.md)
- [Names and dates](references/names-and-dates.md)
- [Archive letters](references/archive-letters.md)
- [Exhibits and the family site](references/exhibits.md)
