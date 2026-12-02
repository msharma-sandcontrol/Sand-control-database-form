"""Version 0 is frozen, version 1.0.0 is locked, and neither is read as the other."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.app.schemas.ingest import RecordIngest
from db.base import Base
from db.mapping import REGISTRIES, build_record_out, flatten_bucket
from db.models import SandBody  # noqa: F401  (registers the tables)
from dictionary import CURRENT_SCHEMA_VERSION, V0_REPLACED

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = REPO_ROOT / "schemas"
RESERVOIR = ("Reservoir Characterization", "Reservoir Rock and Fluid Properties")

# Frozen files. Never update a hash here: a change to the questions needs a
# new version with its own folder under schemas/.
FROZEN = {
    "v0/MASTER.xlsx":
        "47146f6092f3262236f4ee9842889d93776d4b3fa3a6f825046c862cf7176097",
    "v0/field_registry.json":
        "1b40be69a3579f948e155087486c5527ad815a6626f70e31bc8770637a8ec46f",
    "v0/form_logic_tree.html":
        "47225e70bd71f841f2deb6b9ecd5975bcadeee4d68bcc24c5d967231b7b07692",
    "v0/sand_control_form.html":
        "39b1cfcbcaf7e8056c1cfbf0cae257487a1157f805fd95e6d6fcf9abf02d911a",
    "v1.0.0/field_registry.json":
        "17f36b0bdbb1e258c2b775bd745fce9bd1a527492b6961198b02af0cacf686c4",
}

# (question in version 0, question in version 1.0.0, v0 column, 1.0.0 column)
REPLACED = [
    ("Core Derived Min Rock UCS", "Core Derived P10 Rock UCS",
     "core_derived_min_rock_ucs", "core_derived_p10_rock_ucs"),
    ("Frac gradient", "Shmin gradient", "frac_gradient", "shmin_gradient"),
]


@pytest.mark.parametrize("name", sorted(FROZEN))
def test_frozen_files_never_change(name):
    assert hashlib.sha256((SCHEMAS / name).read_bytes()).hexdigest() == FROZEN[name]


def test_current_registry_matches_its_locked_version():
    locked = SCHEMAS / f"v{CURRENT_SCHEMA_VERSION}" / "field_registry.json"
    current = REPO_ROOT / "db" / "generated" / "field_registry.json"
    assert json.loads(current.read_text(encoding="utf-8")) == json.loads(locked.read_text(encoding="utf-8")), (
        f"MASTER.xlsx no longer matches locked schema version {CURRENT_SCHEMA_VERSION}; a change to the "
        "questions needs a new version (dictionary/schema_version.py and a new schemas/ folder)"
    )


def test_versions_differ_only_by_the_agreed_changes():
    old, new = ({entry["parameter"] for entry in REGISTRIES[v].values()} for v in (0, "1.0.0"))
    assert old - new == {"Core Derived Min Rock UCS", "Frac gradient"}
    assert new - old == {"Core Derived P10 Rock UCS", "Shmin gradient", "Sand body name", "Shunt Tubes Used"}


@pytest.mark.parametrize("version", list(REGISTRIES))
def test_every_version_has_its_columns(version):
    for entry in REGISTRIES[version].values():
        columns = Base.metadata.tables[entry["table"]].columns
        for name in entry["db_columns"]:
            assert type(columns[name].type).__name__ == entry["db_type"]
        if entry["unit_column"]:
            assert entry["unit_column"] in columns


def test_draft_upgrade_list_covers_every_removed_question():
    # The form moves exactly these answers when it opens a version 0 draft; any
    # other version 0 question must load unchanged.
    old, new = REGISTRIES[0], REGISTRIES["1.0.0"]
    assert {f"sand_body::{cat}::{sub}::{name}" for cat, sub, name, _ in V0_REPLACED} == set(old) - set(new)
    for cat, sub, old_name, new_name in V0_REPLACED:
        # Same unit choices, so a draft's unit selection carries over.
        assert (new[f"sand_body::{cat}::{sub}::{new_name}"]["unit_choices"]
                == old[f"sand_body::{cat}::{sub}::{old_name}"]["unit_choices"])
    for key in set(old) & set(new):
        ignored = {"row_number"}
        assert ({k: v for k, v in old[key].items() if k not in ignored}
                == {k: v for k, v in new[key].items() if k not in ignored})


def _with_sand_answer(payload: dict, parameter: str) -> dict:
    sand = payload["laterals"][0]["completion_intervals"][0]["sand_bodies"][0]
    sand.setdefault(RESERVOIR[0], {}).setdefault(RESERVOIR[1], {})[parameter] = "10"
    return payload


@pytest.mark.parametrize("version", list(REGISTRIES))
def test_complete_records_of_each_version_are_accepted(make_payload, version):
    assert RecordIngest.model_validate(make_payload(version=version)).schema_version == version


@pytest.mark.parametrize(("old", "new", "old_column", "new_column"), REPLACED)
def test_each_version_takes_only_its_own_question(make_payload, old, new, old_column, new_column):
    assert RecordIngest.model_validate(_with_sand_answer(make_payload(version=0), old))
    assert RecordIngest.model_validate(_with_sand_answer(make_payload(), new))
    with pytest.raises(ValidationError, match=f"{new}: not a recognized field"):
        RecordIngest.model_validate(_with_sand_answer(make_payload(version=0), new))
    with pytest.raises(ValidationError, match=f"{old}: not a recognized field"):
        RecordIngest.model_validate(_with_sand_answer(make_payload(), old))


@pytest.mark.parametrize(("old", "new", "old_column", "new_column"), REPLACED)
def test_version_0_answers_keep_their_column_and_name(old, new, old_column, new_column):
    flat = flatten_bucket({RESERVOIR[0]: {RESERVOIR[1]: {old: "10"}}}, "sand_body", version=0)
    assert old_column in flat and new_column not in flat
    rebuilt = build_record_out(flat, "sand_body", version=0)[RESERVOIR[0]][RESERVOIR[1]]
    assert old in rebuilt and new not in rebuilt
    # The same stored row never shows up under the 1.0.0 question.
    assert build_record_out(flat, "sand_body") == {}


def test_version_0_rejects_questions_added_later(make_payload):
    payload = make_payload(version=0)
    fields = payload["laterals"][0]["completion_intervals"][0]["fields"]
    fields.setdefault("Completion", {}).setdefault("Liners and Screens", {})["Shunt Tubes Used"] = "Yes"
    with pytest.raises(ValidationError, match="Lateral 1, Completion Interval 1: .*Shunt Tubes Used: not a recognized"):
        RecordIngest.model_validate(payload)


def test_lateral_errors_name_the_lateral(make_payload):
    payload = make_payload()
    payload["laterals"][0]["fields"]["Lateral"]["Lateral Details"]["TD, MD"] = {"value": "-5", "unit": "ft"}
    with pytest.raises(ValidationError, match="Lateral 1: .*TD, MD.*below the minimum"):
        RecordIngest.model_validate(payload)


def test_generated_form_carries_the_version():
    for name in ("form/sand_control_form.html", "form/sand_control_form_classic.html", "docs/index.html"):
        assert f'const SCHEMA_VERSION = "{CURRENT_SCHEMA_VERSION}";' in (REPO_ROOT / name).read_text(encoding="utf-8")
    assert "const SCHEMA_VERSION = 0;" in (SCHEMAS / "v0" / "sand_control_form.html").read_text(encoding="utf-8")


def test_version_0_record_round_trips_through_the_api(client, seeded_org, make_payload):
    _, token = seeded_org
    auth = {"Authorization": f"Bearer {token}"}
    payload = _with_sand_answer(make_payload(version=0), "Frac gradient")
    resp = client.post("/records", json=payload, headers=auth)
    assert resp.status_code == 201, resp.text
    body = client.get(f"/records/{resp.json()['id']}", headers=auth).json()
    assert body["schema_version"] == 0
    group = body["laterals"][0]["completion_intervals"][0]["sand_bodies"][0]["fields"][RESERVOIR[0]][RESERVOIR[1]]
    assert group["Frac gradient"] == {"value": "10", "unit": "ppg"}
    assert "Shmin gradient" not in group
