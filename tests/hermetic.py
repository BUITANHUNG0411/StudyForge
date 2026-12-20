"""Shared offline fixtures so tests never read the developer's OpenCode cache."""
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from backends import opencode

MODELS_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "opencode_models.json"


@contextmanager
def fixture_models_cache():
    with mock.patch.object(opencode, "_MODELS_CACHE", MODELS_FIXTURE), \
            mock.patch.object(opencode, "_MODELS_LIST_CACHE", {}):
        yield


def patch_fixture_models_cache(case):
    context = fixture_models_cache()
    context.__enter__()
    case.addCleanup(context.__exit__, None, None, None)
