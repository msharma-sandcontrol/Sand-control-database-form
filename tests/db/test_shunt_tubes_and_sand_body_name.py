"""Shunt Tubes Used (Completion Interval) and the optional Sand body name."""
from __future__ import annotations

from pathlib import Path

import pytest

from db.mapping import MappingError, build_record_out, flatten_bucket
from dictionary import load_dictionary
from dictionary.structure import LEVELS, level_name_fields

REPO_ROOT = Path(__file__).resolve().parents[2]


def _sand_body(make_payload):
    return make_payload()["laterals"][0]["completion_intervals"][0]["sand_bodies"][0]


def _completion(make_payload):
    return make_payload()["laterals"][0]["completion_intervals"][0]["fields"]


def test_sand_body_name_is_the_named_level():
    rows = load_dictionary(REPO_ROOT / "MASTER.xlsx")
    assert level_name_fields(rows) == {"Sand body name": "sand_body"}
    assert [level.key for level in LEVELS if level.name] == ["sand_body"]


def test_shunt_tubes_follow_screen_type():
    rows = load_dictionary(REPO_ROOT / "MASTER.xlsx")
    order = [r.parameter for r in rows]
    i = order.index("Screen Type")
    assert order[i + 1] == "Shunt Tubes Used"
    assert order[i + 2] == "ICD / AICD"


def test_sand_body_name_round_trips(make_payload):
    sand = _sand_body(make_payload)
    sand["Sand Body"] = {"Sand Body Details": {"Sand body name": "M4 Sand"}}
    flat = flatten_bucket(sand, "sand_body")
    assert flat["sand_body_name"] == "M4 Sand"
    rebuilt = build_record_out(flat, "sand_body")
    assert rebuilt["Sand Body"]["Sand Body Details"]["Sand body name"] == "M4 Sand"


def test_sand_body_name_is_optional(make_payload):
    sand = _sand_body(make_payload)
    sand.pop("Sand Body", None)
    assert flatten_bucket(sand, "sand_body").get("sand_body_name") is None


def test_sand_body_name_longer_than_60_characters_is_rejected(make_payload):
    sand = _sand_body(make_payload)
    sand["Sand Body"] = {"Sand Body Details": {"Sand body name": "x" * 61}}
    with pytest.raises(MappingError, match="maximum length 60"):
        flatten_bucket(sand, "sand_body")


@pytest.mark.parametrize("answer, stored", [("Yes", True), ("No", False)])
def test_shunt_tubes_used_is_stored_as_boolean(make_payload, answer, stored):
    fields = _completion(make_payload)
    fields.setdefault("Completion", {}).setdefault("Liners and Screens", {})["Shunt Tubes Used"] = answer
    flat = flatten_bucket(fields, "completion_interval")
    assert flat["shunt_tubes_used"] is stored
    rebuilt = build_record_out(flat, "completion_interval")
    assert rebuilt["Completion"]["Liners and Screens"]["Shunt Tubes Used"] == answer


def test_shunt_tubes_used_rejects_other_answers(make_payload):
    fields = _completion(make_payload)
    fields.setdefault("Completion", {}).setdefault("Liners and Screens", {})["Shunt Tubes Used"] = "Maybe"
    with pytest.raises(MappingError):
        flatten_bucket(fields, "completion_interval")
