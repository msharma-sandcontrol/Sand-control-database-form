# Sand Control Failure Database

A shared database for collecting sand-control-failure records from multiple
operators/service companies, built around a single Excel data dictionary
(`MASTER.xlsx`) that drives everything downstream: a standalone HTML intake
form, the PostgreSQL schema, and the FastAPI backend's validation rules.

```
web form  -->  FastAPI backend  -->  PostgreSQL
```

A record is nested: a well has one or more laterals (just its main bore
unless "Is this a Multilateral Well?" is Yes), each lateral has one or more
completion intervals, and each interval has one or more sand bodies. Each
level is sized by its own count field, which takes effect when you leave the
box; removing blocks that hold data asks first.

The standalone form can save incomplete drafts as JSON or CSV and import
either format later. Both files preserve entered values, comments, and the
Lateral / Completion Interval / Sand Body layout. Files are named after the
well's anonymized ID (e.g. `XOM-I-00001_draft.json`); draft filenames end in
_draft and validated exports end in _complete. The same status is recorded inside each file, and the
API rejects files explicitly marked as drafts. Both file formats carry
`schema_version`, currently `"1.0.0"`, which is locked: any change to the
questions needs a new version. Version 0, used for the first submissions, is
frozen in `schemas/v0/` with its own form. The API accepts both, checks each
record with its own version's rules, and stores the version with it.

The 1.0.0 form opens version 0 **drafts** (JSON or CSV) and saves them as 1.0.0.
Two questions now ask for a different measurement (Core Derived P10 Rock UCS,
Shmin gradient); they open blank, with the old answer in the comment box. A
completed version 0 record stays version 0: open it in
`schemas/v0/sand_control_form.html`.

This repository is the durable source of truth for the whole system --
schema, migrations, backend, form, tests, and configuration. It does **not**
contain the production database itself, any real well data, or any real
credentials. See "What never belongs in this repo" below.

## Repo layout

```
MASTER.xlsx            the data dictionary -- shared input to both form/ and db/
dictionary/             shared parser for MASTER.xlsx (used by form/ and db/)
form/                   generates the standalone HTML intake form
docs/                   generated, interactive form logic explorer
schemas/                frozen schema versions (v0, v1.0.0) -- never edited
db/                     SQLAlchemy schema, dictionary-driven codegen, Alembic migrations
backend/                FastAPI app (org-token auth, submit/fetch records)
tests/                  pytest suite (dictionary, db, migrations, api)
docker-compose.yml      local Postgres + backend, from zero on any machine
.github/workflows/      CI: codegen drift check, lint, migrations, tests
```

See [CLAUDE.md](CLAUDE.md) for the full data model and architecture.

The form (`form/sand_control_form.html`, hosted as `docs/index.html`) is one
page with nested tabs for Laterals, Completion Intervals, and Sand Bodies. Counts
on headings, tabs, and the "Form sections" tree show required fields still
missing (red) and optional fields still blank (yellow); clicking a count, or
"Next missing field" (Alt+N) / "Next optional field" (Alt+O), jumps to the next
one. The previous long-page layout is still generated as
`form/sand_control_form_classic.html` for reference; both layouts share the same
questions, rules, and files.

## Units and formation volume factors

The form starts in Field units. Each convertible measurement has its own unit
selector, and the top Field/SI selector converts values across the form.
Sand rates and PI are liquid- or gas-based: Well type decides this for the
well-level fields, and each Sand Body's Fluid Type decides it for that body's
PI (Well type applies while Fluid Type is blank). Their selectors offer only
Field or SI within that basis. Changing the deciding answer clears numbers
entered in the other basis, because they cannot be converted, and a popup
says how many were cleared. The API applies the same rule, including the
Well type fallback for Sand Bodies, and rejects a contradicting unit. Numeric
controls show two decimal places when unfocused, while saved
JSON/CSV retain the full entered value. Repeated unit switches derive from
the last value the user entered, so switching back restores its original digits;
editing the converted number starts a new conversion chain. The API also returns
database decimals as strings so readback does not lose digits through a JSON
floating-point number. Sand-body Fluid Type selects Oil Bo or Gas Bg (for
Condensate, Wet Gas, and Dry Gas) at row 148, with explicit ratio units.
Condensate, Wet Gas, and Dry Gas also hide the oil-only Bubble Point and Rs;
Condensate shows Dew Point Pressure and CGR instead. The SI pressure unit is
bar. See
[the conversion table](docs/unit_conversion_review.md) for factors and reference
conditions.

## Explore the form logic

Open [the interactive logic tree](docs/form_logic_tree.html) in a browser to
inspect the current workbook hierarchy and conditional visibility. Choose
Well type, Sand Control Failure, Sand rate quantification, and other controlling
answers to see which rows appear. Hidden rows stay listed, and the tree
shows which required fields are exempt while hidden. The API uses the same
visibility rules and rejects answers to hidden questions.
This is a read-only explanation tool; it does not enter or submit well data.

Regenerate it after changing the workbook:

```
python docs/generate_form_logic_tree.py
```

## Quickstart (Docker)

Requires Docker Desktop (or an equivalent Docker Engine + Compose).

```
cp .env.example .env
docker compose up --build
```

This starts Postgres (not exposed to the host -- reachable only from the
`backend` container) and the API (exposed at `http://localhost:8000`). The
backend container runs `alembic upgrade head` on startup, then seeds two
dev-only organizations with known API tokens (printed to the backend
container's logs) since `SEED_DEV_DATA=true` by default in `.env.example`.

```
curl http://localhost:8000/health
curl http://localhost:8000/docs          # interactive OpenAPI docs
```

Submit a completed file exported by the form (replace `<token>` and the file
path). The payload must include `schema_version` and all fields required by
the selected answers; an incomplete draft cannot be submitted:

```
curl -X POST http://localhost:8000/records \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  --data-binary @/path/to/record_complete.json
```

## Local development without Docker

Requires Python 3.12+ and a Postgres instance you control.

```
pip install -e ".[dev]"
cp .env.example .env      # then point DATABASE_URL at your own Postgres
cd db && alembic upgrade head && cd ..
uvicorn backend.app.main:app --reload
```

## Regenerating the form / schema after editing MASTER.xlsx

`MASTER.xlsx` is the single source of truth. After changing it:

```
python -m db.codegen              # regenerates db/generated/*.py + field_registry.json
python form/generate_form.py      # regenerates form/sand_control_form.html
python docs/generate_form_logic_tree.py  # regenerates docs/form_logic_tree.html
cd db && alembic revision --autogenerate -m "describe the change"
# review the generated migration by hand, then:
alembic upgrade head
```

Commit the `MASTER.xlsx` diff, the regenerated `db/generated/*` files, the
regenerated `form/sand_control_form.html`, `docs/form_logic_tree.html`, and
the new migration file together. CI reruns the regeneration commands and
fails if the committed output differs (the "codegen drift check") -- so a
dictionary edit that wasn't followed by regenerating fails in CI even if
it's forgotten locally.

The generated form has no expiration date by default (`DEFAULT_EXPIRES_ON =
""` in `form/generate_form.py`). To issue a copy that locks itself after a
cutoff, regenerate with `--expires-on YYYY-MM-DD`; the browser checks that
date on every load, since the static form has no backend to ask.

Note: Alembic's `--autogenerate` cannot detect a column *rename* -- it will
show it as a drop + an add. If a dictionary edit is truly a rename, hand-edit
the generated migration to use `op.alter_column(...)` instead, or it will
silently drop data in any environment that already has rows.

## Tests

```
pip install -e ".[dev]"
export TEST_DATABASE_URL=postgresql+psycopg://sand_control:sand_control@localhost:5432/sand_control_test
pytest
```

Tests that don't need a database (dictionary parsing, codegen, schema
construction) run with no setup. Tests that do (migrations, the API) skip
cleanly if `TEST_DATABASE_URL` (or `DATABASE_URL`) isn't set. Point it at:

- a Postgres started via `docker compose up db` (add a temporary `ports:
  ["5432:5432"]` mapping to the `db` service locally to reach it from the
  host -- never do this in a shared environment), or
- any Postgres you control locally.

CI runs the full suite (including migrations and API tests) against a real
Postgres service container automatically -- see `.github/workflows/ci.yml`.

## What never belongs in this repo

- Real well/company data. `MASTER.xlsx` defines the *schema* only (Category /
  Subcategory / Parameter / validation rules) -- it has never contained an
  actual submitted record, and it should stay that way.
- `.env` (already gitignored) or any real database credentials, connection
  strings, or API tokens. `.env.example` documents variable names with
  local-only placeholder values.
- A dump of the production database, or the database itself. The database is
  private by design (see docker-compose.yml -- Postgres has no host port
  mapping); only the API is meant to be reachable from outside.

## Access model

Each participating company (organization) has one shared API token,
attributed to every record it submits (`organizations.api_token_hash` --
only a SHA-256 hash is stored, never the plaintext). There's no individual
per-user login yet; that can be added later as a `users` table without
changing how existing records are owned. See [CLAUDE.md](CLAUDE.md) for more
on the current scope and what's intentionally deferred.
