"""Version of exported record content, separate from package/API versions.

- Version 0 (the JSON integer 0) is the shape used for the first submissions.
  It is frozen in schemas/v0/ and never changes.
- Version "1.0.0" is the current, locked shape, frozen in
  schemas/v1.0.0/field_registry.json. A test fails if MASTER.xlsx produces a
  different registry, so any change to fields, options, limits, units, or
  rules needs a new version here and a new schemas/ folder. Tooltips are not
  part of the contract.

A submitted record is always checked and read back with the rules of its own
version, and an answer is never relabelled: 1.0.0 asks for different
measurements in places (see V0_REPLACED). The form opens an unfinished version
0 draft as a 1.0.0 draft, leaving the replaced questions blank and keeping
their old answers as comments.
"""
CURRENT_SCHEMA_VERSION = "1.0.0"

# Every version the API accepts, as it is written in a JSON file.
SUPPORTED_SCHEMA_VERSIONS = (0, CURRENT_SCHEMA_VERSION)

# Sand Body questions of version 0 that 1.0.0 replaced with a different
# measurement: (category, subcategory, version 0 question, 1.0.0 question).
V0_REPLACED = (
    ("Reservoir Characterization", "Reservoir Rock and Fluid Properties",
     "Core Derived Min Rock UCS", "Core Derived P10 Rock UCS"),
    ("Reservoir Characterization", "Reservoir Rock and Fluid Properties",
     "Frac gradient", "Shmin gradient"),
)


def is_supported_schema_version(value: object) -> bool:
    """Exact match including type: 0 is version 0, but "0" and False are not."""
    return any(type(value) is type(known) and value == known for known in SUPPORTED_SCHEMA_VERSIONS)


def parse_stored_schema_version(text: str) -> int | str:
    """The file form of a version stored as text in well.schema_version."""
    return 0 if text == "0" else text
