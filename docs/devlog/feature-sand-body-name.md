# Devlog: `feature/sand-body-name`

Branch base: `067f76d` (contains everything on `main`). Period: 2026-11-03.
Author: Fehmi Ozbayrak, with AI coding agents.
Written for developers and coding agents working in this repo. It records
**what changed, why, and which alternatives were rejected** in the November
2026 SME round, so the design is not rediscovered or undone by accident.

| Area | Result |
|---|---|
| Form lock | The 2026-11-01 expiration had locked every copy of the form; expiration is now off by default |
| Date import | Non-`YYYY-MM-DD` dates are refused on import instead of silently blanked |
| Wording | Sand Control Failure, Well Specific Information, sand-body pressure and PI labels |
| Multilateral wells | A Lateral level between Well and Completion Interval |
| Counters | One counter + Apply per level is the only way to size it; the API enforces it |
| IDs | Masked Well and Field IDs replace Well name and Field name |
| Units and fields | bar replaces kPa; failure durations became dates; condensate gets Dew Point and CGR |

Where things live:

- Levels, counters, caps: `dictionary/structure.py`
- ID masks: `dictionary/masks.py` (the `mask` / `same_code_as` Data Validation modifiers)
- Form behavior: the `JS` block in `form/generate_form.py`
- API structure checks: `backend/app/schemas/ingest.py` (`_validate_counts`)
- Migrations: `c8d1e2f3a4b5` (wording, start-up date), `d9e0f1a2b3c4` (laterals and the rest),
  `e1f2a3b4c5d6` (first-indication date), `f2a3b4c5d6e7` (shunt tubes, sand body name),
  `a3b4c5d6e7f8` (schema 1.0.0)

---

## 1. Expiration lock and date import

**Symptom reported:** dates were lost after saving a draft and importing it.

**Findings.** On the branch the whole form was locked: the baked-in
`DEFAULT_EXPIRES_ON = "2026-11-01"` had passed, so every input was disabled.
A colleague's fix on another remote set the constant to `""` but also
hand-edited the generated HTML (leaving comment residue) and did not
regenerate `form/sand_control_form.html`, which would fail the CI drift check.
The fix here changes only the generator and regenerates.

With the form unlocked, JSON and CSV drafts round-trip dates correctly. The
real loss happens when a CSV is opened and re-saved in Excel: Excel rewrites
`2024-01-10` as `1/10/2024`, and a date input silently discards any value
that is not `YYYY-MM-DD`, so import reported success with the dates blank.

**Decision.** Import now refuses such a file and names the field. **Rejected:**
auto-converting `1/10/2024`. Excel writes month-first or day-first depending on
the user's locale, and a wrong guess would corrupt data silently. The API
already rejected non-ISO dates, so the form now matches it.

## 2. Multilateral wells: the Lateral level

`Is this a Multilateral Well?` (required Yes/No) follows Well type; Yes shows
the required `Number of laterals` (2-100, the main bore counts as Lateral 1).
Every well now has the hierarchy Well -> Lateral -> Completion Interval ->
Sand Body; a well that is not multilateral has exactly one lateral and the
form hides its banner and titles its details "Well Details" instead of
"Lateral Details" (display only; files and the API keep `Lateral Details`). TD (MD and TVD) and `Number of
Completion Intervals` moved from the well into each lateral's `Lateral
Details`, because each branch has its own TD.

**Rejected:** tagging each completion interval with a lateral number instead of
a real level. It would avoid a table but cannot hold per-lateral fields such as
TD, and the form would need a second grouping mechanism next to its repeaters.

**Table name.** The table is `well_lateral`, not `lateral`: `LATERAL` is a
reserved word in Postgres and SQLAlchemy does not quote it, so `CREATE TABLE
lateral` fails. The payload and registry key stays `lateral`.

**Migration.** `d9e0f1a2b3c4` moves existing data rather than dropping it:
each well gets Lateral 1 with its old TD and counter, and its intervals are
re-parented. The downgrade folds other laterals' intervals back into the well
after Lateral 1's. Both directions were exercised on real rows, and `alembic
check` reports no difference from the models.

## 3. Counters size their levels

Before: the counters were informational, the Apply button grew *and shrank*
silently (the old docs wrongly said it only grew), and separate add/remove
buttons also changed the blocks. Now each level is controlled from one place:

- The counter's Apply adds or removes blocks at the end. Removing blocks that
  hold data asks first (counters themselves do not count as data); Cancel
  restores the old count. There are no add/remove buttons.
- Interval and sand-body counters start at 1, matching the one block present.
- A typed but unapplied counter is a validity error, so a completed export
  stops on it ("Press Apply to match"). Drafts save it as typed.
- Turning the multilateral answer away from Yes removes Laterals 2+ (with the
  same confirmation); Cancel restores Yes.
- The API checks the same: counters equal block counts, one lateral unless
  multilateral, 1 to cap blocks per level, at least one sand body per interval.

Caps come from each counter's workbook `max` (100 / 10 / 10), read by both the
form and the API, so the old `--max-completion-intervals` / `--max-sand-bodies`
generator flags were removed. **Why 100 laterals:** fishbone wells can have
dozens of branches; the cap only guards against a typo creating hundreds of
blocks, now that the count builds them.

## 4. Visibility bug fixed: rules read their own block

Found while adding the third level. Each block re-evaluates its whole subtree
on change, but triggers were looked up from the listener's root, which finds
the *first* nested block's answer. Choosing Wet Gas in Sand Body 2 was undone
by its parent re-reading Sand Body 1's blank Fluid Type, so Bo stayed visible
and Bg hidden -- and the API (which evaluates each body correctly) would then
reject the record. `findParamField` now only returns a control from the
target's own block. A third level would have spread the same bug to
Completion Interval 2+.

## 5. Masked IDs

`{"Text": {"mask": "AAA-I-#####"}}` -- `A` capital letter, `#` digit, other
characters fixed. The form draws `[XOM]-I-[00001]`: letters capitalized as
typed, focus moves on when a box fills, Backspace in an empty box goes back,
and pasting a whole ID fills every box. The saved value is the joined string,
so a draft can keep a half-typed ID. The API uses the regex derived from the
same mask. `same_code_as` makes the optional Field ID (`AAA-F-###`) share the
Well ID's company code. Files are named after the complete Well ID.

**Detail.** Mask regexes escape only regex syntax characters: `re.escape`
turns `-` into `\-`, which browsers reject in an HTML `pattern` (compiled in
Unicode mode).

## 6. Other workbook edits

- Failure "Time to ..." durations (days) became `Date of first choke back`,
  `Date of well shut-in due to sand`, `Date of complete well failure`, and a
  fourth date, `Date of first indication of sand control failure`, now comes
  first: an SME asked to record when the failure was first noticed, separately
  from the first action taken. They
  stay optional: the old cells put `required` outside the type
  (`{"required": True, "Decimal": ...}`), which never parsed, so they were
  effectively optional already, and a failed well may never have been shut in.
- Fluid Type: Condensate shows Dew Point Pressure (Pd) and CGR and hides Bo,
  Bubble Point, and Rs; Wet Gas and Dry Gas hide the oil properties too.
- SI pressure is bar (PI per bar, Shmin gradient bar/m (then Frac gradient), compressibility
  10⁻⁶/bar). Units are stored as text beside values, so no schema change.
- Drill Bit Size has a fixed `in` unit; OHFP was added as an open-hole method
  but reveals no extra fields yet (open question for the SMEs).
- Rows are renumbered after every edit; see the current numbers in the form.

## 7. Verification

- pytest: 144 passed against a real Postgres (pgserver), including migration
  round trips and new tests in `tests/api/test_structure_and_ids.py`.
- `alembic check`: no difference between migrations and models.
- Browser (headless Chromium): 36 checks covering laterals, nested Apply,
  removal prompts, the multilateral toggle, per-block visibility, masks, and
  JSON/CSV round trips of a multilateral record.

## 8. Open questions

- Which fields should OHFP reveal?
- Should the failure dates be checked for order (first choke back <= shut-in
  <= complete failure)?
- ~~Schema version 0 is still mutable.~~ Closed by section 11.

## 9. 2026-11-04: tabbed layout made official, Apply removed

The advisor approved the tabbed layout, so it is now the official form
(`form/sand_control_form.html`, `docs/index.html`). The long-page layout is
still generated as `form/sand_control_form_classic.html` for reference. The
old `..._preview.html` and `docs/preview.html` files are gone.

- **Yellow counts.** Next to each red count (or green check): shown optional
  questions still blank. Rule-hidden questions, counters, unit choices, and
  comments do not count; a multi-number field is answered once any value is
  filled. Every count jumps to its next field, and "Next optional field"
  (Alt+O) joins "Next missing field" (Alt+N). Only 23 of 153 questions are
  required, so the yellow numbers are large by design.
- **Tab captions** name the owner: `Lateral 2 ›` over its intervals,
  `Lateral 2 › Completion Interval 1 ›` over its sand bodies; for a normal well
  `Well ›` and `Completion Interval 1 ›`.
- **Apply removed.** The three counters (lines 007, 059, 121) apply when you
  leave the box, press Enter, or click the arrows. *Rejected:* applying on every
  keystroke, which would build 1 block on the way to typing 12. *Found in
  testing:* blocking Enter's default leaves the browser thinking nothing changed,
  so stepping back to the entry value fired no change event; leaving the box now
  always applies, and Enter resets the box's committed value.
- The counter tooltips in `MASTER.xlsx` no longer say "Press Apply".

## 10. 2026-12-01: sand body names and shunt tubes

**Request.** Users want to name sand bodies so the same sand carries the same
name everywhere, and to record whether shunt tubes were used.

**Sand body name.** A workbook row, not a structural column: optional Text
`Sand body name` (row 123, its own `Sand Body Details` heading at the top of
each sand body), `{"Text": {"max_length": 60}}`. Being a dictionary row, it
gets a DB column (`sand_body.sand_body_name`), API validation, a tooltip, and
JSON/CSV round trips with no special code. `max_length` is a new Text
modifier; the form and API already enforced `max_length`, only the cell
parser lacked it. `Level.name` in `dictionary/structure.py` says which field
names a level, matched by exact Parameter name like the counters.

The form shows the name after the number on banners (`SAND BODY 2 — M4
Sand`), tabs, tree entries, and the missing-fields list (`Sand Body 2 · M4
Sand`), updating as the user types and after import. The box suggests names
already used in the record (a `<datalist>`) and trims stray spaces on leaving.

**Rejected:**
- Replacing the number with the name. The number is the block's position
  and what the counters, CSV `Sand Body` column, and API ordinals use; names
  are optional and need not be unique.
- Enforcing unique names within a completion interval. Nothing says two
  entries cannot share a name, and blocking an export on it would need the
  same rule in the API; left to the SMEs.
- Trimming in the API. The API stores text as sent for every field; the form
  trims the name itself.

**Shunt tubes.** Optional Boolean `Shunt Tubes Used` (row 091) right after
Screen Type under `Liners and Screens`, so it shows whenever that heading
does. Stored as a Postgres `BOOLEAN` like the other Yes/No answers. Rows
after each insertion were renumbered, including the references in
`docs/unit_conversion_review.md`.

**Migration.** `f2a3b4c5d6e7` adds the two nullable columns. It was written
by hand like `e1f2a3b4c5d6`, because no Postgres was available in the
session; run `alembic upgrade head` and `alembic check` against a real
database before merging.

**Verification.** pytest: 135 passed; the 20 database tests skipped (no
Postgres). ruff clean; the codegen drift check is stable. No browser was
available, so the form changes were checked by reading the generated
markup and script, not clicked through.

## 11. 2026-12-02: version 0 frozen, schema 1.0.0 locked

**Request.** A few submissions were made with version 0, so version 0 stays as
it was before section 10 (commit `829b7f2`). Section 10 plus two renames become
1.0.0: row 132 `Core Derived Min Rock UCS` -> `Core Derived P10 Rock UCS`, and
row 154 `Frac gradient` -> `Shmin gradient` (tooltips reworded to match).

**Frozen copies.** `schemas/v0/` holds the workbook, form, logic tree, and field
registry from `829b7f2`, byte for byte. `schemas/v1.0.0/field_registry.json` is
the locked 1.0.0 contract. `tests/db/test_schema_versions.py` pins their hashes
and fails if `MASTER.xlsx` no longer produces the locked registry.

**The API accepts both** and applies each record's own version throughout
(`db/mapping.py` takes a `version`). Lateral and interval fields are now validated
in `RecordIngest`, the only level that knows the version. `schema_version` is the
integer 0 or the string `"1.0.0"` in files, text in `well.schema_version`.

**Rejected:**
- Renaming the columns, or converting version 0 records to 1.0.0. A minimum is not
  a P10 and a frac gradient is not Shmin, so old answers would be relabelled as
  measurements nobody made. The old columns stay (`V0_ONLY_COLUMNS` in
  `db/models/sand_body.py`) beside the new ones.
- Importing completed version 0 files in the 1.0.0 form: a submission stays what it
  was. (Drafts were refused too at first; section 12 opens them.)

**Known gap.** Version 0 was mutable, so files labelled 0 from builds older than
`829b7f2`, or from the section 10 build (2026-12-01, still labelled 0), can
differ from the frozen shape; where they do, the API rejects them.

**Verification.** Tests without a database pass; the database tests were skipped
(no Postgres) and the migration was only rendered as SQL, not run. No browser was
available to click through the form.

## 12. 2026-12-02: version 0 drafts open in the 1.0.0 form

**Request.** People with unfinished version 0 drafts should be able to finish them in
the new form, with as much carried over as possible.

`upgradeV0Draft` turns the parsed JSON or CSV into a 1.0.0 record before the usual import
checks. All questions are identical in both versions except `V0_REPLACED`
(`dictionary/schema_version.py`, checked against the frozen registries by a test). Those
open blank; the old answer, unit, and comment become the new question's comment (`Version
0 Frac gradient: 15.25 ppg. Comment: ...`), so nothing is lost and nothing is relabelled.
The confirmation lists the moved answers; saving writes `"1.0.0"`; the old file is
untouched. Drafts from the section 10 build (labelled 0, with the two new fields) also
open with those answers.

**Rejected:** copying the old value into the new question (a minimum is not a P10), and
opening completed version 0 records (a submission would silently become another version).

**Verification.** Headless Chrome, both layouts: drafts made in the frozen version 0
form, opened from JSON and CSV (identical results), re-saved, and reopened; completed
files, an unknown version, a malformed layout, and an empty file refused with the form
untouched; a full draft exported as a completed record accepted by `RecordIngest` as
1.0.0. The same run showed section 10's names on banners, tabs, and tree.
