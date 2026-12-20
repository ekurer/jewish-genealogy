# Data format

The research skill writes these files and the family site reads them. Change a schema only
together with both sides.

| File in the family project | Schema |
|---|---|
| `collection.json` | [collection.schema.json](collection.schema.json) |
| `people.json` | [person.schema.json](person.schema.json) |
| `data/exhibits/<id>/exhibit.json` | [exhibit.schema.json](exhibit.schema.json) |

Conclusion levels are the same everywhere: `proven`, `probable`, `possible`, `unresolved`,
`disproven`. The site does not show `unresolved` and `disproven` links.

The family site also uses curation files: `records.json` (which exhibits appear, with display
edits), `supplement.json` (items that are not archive records, such as portraits) and files for
profiles, residences, remembrance and translations. Their schemas come with the site engine.

Validate a project:

```
python3 ../scripts/check_project.py <project>
```
