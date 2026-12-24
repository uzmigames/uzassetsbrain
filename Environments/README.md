# Environments

Your levels, maps and the props of each biome: `Environments/<Name>/`. Git keeps the text of this folder; models, textures and pictures stay on your disk, so keep a copy of them.

| In a place's folder | Holds |
|---|---|
| `Concept/`, `Concept/Props/` | the approved pictures; one per prop, `<Prop>.png` and `<Prop>-ID.png` |
| `Project/` | `props_tables.py` (size, substances of each prop), the plan and the scripts of the level |
| `Props/<Prop>/` | `Project/`, `Final/`, `preview.png` |
| `Docs/` | the plan with its state, at the end `<Name>-Learnings.md` |
| `catalog.json` | its groups and scenes in UzCatalog |

`biomes.json` groups creatures and places in the list of UzCatalog. Add yours: `{"name": "Marsh", "members": ["Creatures/*/Marsh *", "Environments/Marsh*"]}`; `"ground": "grass"` is optional.

How they are made: [Docs/Environment-Guide.md](../Docs/Environment-Guide.md), [Docs/Props-Guide.md](../Docs/Props-Guide.md).
