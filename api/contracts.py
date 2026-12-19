"""Validation helpers for the versioned API contracts in contracts/api.v1.schema.json."""
from pipeline import contracts

API_SCHEMA = "api.v1.schema.json"


def errors(value, definition):
    return contracts.errors(value, API_SCHEMA, definition)


def validate(value, definition):
    found = errors(value, definition)
    if found:
        raise ValueError(f"api contract {definition} failed: {found[0]}")
    return value
