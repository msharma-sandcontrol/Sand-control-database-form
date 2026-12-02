"""Version of exported record content, separate from package/API versions.

- Version 0 (the JSON integer 0) is the shape used for the first submissions.
  It is frozen in schemas/v0/ and never changes.
- Version "1.0.0" is the current, locked shape, frozen in
  schemas/v1.0.0/field_registry.json. A test fails if MASTER.xlsx produces a
  different registry, so any change to fields, options, limits, units, or
  rules needs a new version here and a new schemas/ folder. Tooltips are not
  part of the contract.

A record is always checked and read back with the rules of its own version.
Nothing is converted between versions: 1.0.0 asks for different measurements
in places (Core Derived P10 Rock UCS is not version 0's Core Derived Min Rock
UCS; Shmin gradient is not its Frac gradient).
"""
CURRENT_SCHEMA_VERSION = "1.0.0"

# Every version the API accepts, as it is written in a JSON file.
SUPPORTED_SCHEMA_VERSIONS = (0, CURRENT_SCHEMA_VERSION)


def is_supported_schema_version(value: object) -> bool:
    """Exact match including type: 0 is version 0, but "0" and False are not."""
    return any(type(value) is type(known) and value == known for known in SUPPORTED_SCHEMA_VERSIONS)


def parse_stored_schema_version(text: str) -> int | str:
    """The file form of a version stored as text in well.schema_version."""
    return 0 if text == "0" else text
