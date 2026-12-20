# Exhibits and the family site

An exhibit is one stored record: its images, a verbatim transcription and a full citation. The
family site shows people only through exhibits, so every fact on the site has a document behind
it.

## Store a record

1. Write the metadata to a temporary JSON file. Required keys: `title`, `record_date`,
   `people`, `citation`, `transcription`. Recommended: `source_urls`, `status`.
2. Check each image with `python3 <genealogy-research>/scripts/hash_artifact.py <image>`.
3. Store it with
   `python3 <skill>/scripts/add_exhibit.py --project <project> <id> <metadata.json> <image ...>`.

Here `<skill>` is this skill's folder and `<genealogy-research>` is that skill's folder.

The script copies the images into `data/exhibits/<id>/`, records their SHA-256 hashes and writes
`exhibit.json`. With `--move` it also deletes the downloaded files.

## Field rules

- `title`: one sentence that says what the record shows, for example "The 1921 census lists the
  family in Leeds".
- `record_date`: the date of the record. Prefer `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. For an
  uncertain date, write plain text such as `1921 Q2`, `1890–1895` or `Undated`.
- `people`: the names as the record gives them.
- `citation`: archive, series, volume, entry, page and image number. Name the platform where you
  saw it. If two platforms show one original, say so.
- `transcription`: an object. Each key names a part of the record (for example "groom", "bride",
  "event" or "Column 4"). Each value is the verbatim text, or a close English reading marked as a
  reading.
- `status`: the conclusion level for the claim that the record is about the named person:
  `proven`, `probable`, `possible`, `unresolved` or `disproven`.

The full schema is in this skill's `format/exhibit.schema.json`.

## Link exhibits to people

Add the exhibit ID to the person's `documents` list in `people.json`. If the link is weaker than
the exhibit's own status, set it in `documentLevels`. The site hides links at `unresolved` and
`disproven`.
