## What this changes

<!-- One or two sentences. -->

## Type

- [ ] New language pack
- [ ] Correction to an existing pack
- [ ] Code or docs

## For language packs

- [ ] Folder is `decks/<gloss>-<target>/` and `id` matches
- [ ] Every source is listed in `pack.json` with its license
- [ ] All sources allow redistribution under the pack's license (no scraped commercial dictionaries)
- [ ] Translations were checked by someone who speaks both languages
- [ ] `python3 scripts/validate_packs.py` passes
- [ ] Version bumped (for changes to an existing pack)

## For code

- [ ] `python3 -m pytest -q` passes
- [ ] The hook still prints nothing and never raises
