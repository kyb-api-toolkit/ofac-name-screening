# OFAC name screening, offline, no dependencies

A single Python file that screens a name against the US Treasury's OFAC SDN list
and its alternate names. Standard library only, no API key, no vendor.

The list is public. What usually costs money is the matching layer around it.
This is a small, readable version of that layer, so you can see what it does and
decide for yourself whether it is enough for your case.

## Run it

```bash
python3 screen.py "BANCO NACIONAL DE CUBA"
```

First run downloads `sdn.csv` and `alt.csv` from treasury.gov and keeps them
next to the script. Refresh them whenever you need to:

```bash
python3 screen.py --refresh "some company name"
```

Output:

```
query: BANCO NACIONAL DE CUBA
list: 19567 SDN entries, 20216 alternate names

score 1.000  matched as primary: BANCO NACIONAL DE CUBA
  entry 306  BANCO NACIONAL DE CUBA  (entity)
  program: CUBA
  remarks: a.k.a. 'BNC'.

score 0.676  matched as primary: BANCO EXTERIOR DE CUBA
  entry 58490  BANCO EXTERIOR DE CUBA  (entity)
  program: CUBA-EO14404
  remarks: SWIFT/BIC BECUCUHH; Website bancoexteriorcuba.cu; ...
```

A full scan takes about 1.7 seconds on a laptop: 19,567 entries and 20,216
alternate names as of 7 December 2026.

## What the score means

The score is `0.6 * whole-string similarity + 0.4 * token overlap`, between 0
and 1, computed on names that are upper-cased, de-accented and stripped of
punctuation. It exists to sort candidates. It is not a probability and it is not
a decision.

It also has the failure mode every fuzzy matcher has: unrelated companies with a
shared word score high. `"Acme Trading LLC"` returns ACS TRADING LLC at 0.742,
AYDAH TRADING LLC at 0.673 and WIGAN TRADING LLC at 0.673. None of them is Acme.
Tune `--threshold` for your own data and read the remarks before you conclude
anything.

## The parts that matter more than the matching

- **Aliases.** Screening only the primary name misses most individuals. About
  half the records here have at least one alias, and the alt list has 20,216
  rows for 19,567 entries.
- **Identifiers.** A name is not an identity. The remarks column carries dates of
  birth, passport and registration numbers, addresses and SWIFT codes. Compare
  those before you call something a match, in either direction.
- **Transliteration.** Arabic, Cyrillic and Farsi names arrive in several
  spellings. Add the variants you know about, or you will miss records that are
  actually there.
- **False negatives are the expensive error.** A tool that returns "no match"
  without saying which list version it used, and without the identifiers it
  compared, gives you nothing you can show anyone later.
- **Freshness.** The SDN list changes most weeks. Record the download date with
  every result, or the answer means nothing three months later.
- **Other lists.** OFAC is one list. The EU consolidated list, the UN Security
  Council list and the UK sanctions list are separate downloads with their own
  formats. Screening one list is not screening.

## Files

- `screen.py` - the whole thing
- `sdn.csv`, `alt.csv` - downloaded on first run, not committed here

## Related

- Free browser lookup, no login: https://kyb-api-toolkit.github.io/
- Hosted screening API, if you would rather not run the list yourself:
  https://apify.com/kyb-api-toolkit/sanctions-list-screening

## License

MIT. The data belongs to the US Treasury, not to us.
