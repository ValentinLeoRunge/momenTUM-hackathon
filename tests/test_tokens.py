import pytest
from backend.tokens import validate_text

def test_citations():
    validate_text("Place {n:homes_2025} on higher ground.", {"n": ["homes_2025"]})

@pytest.mark.parametrize("text,error", [("{f:unknown}", "Unknown token"), ("Build 3 homes", "require a source"), ("{n:bad key}", "Malformed")])
def test_bad_citations(text,error):
    with pytest.raises(ValueError, match=error):
        validate_text(text, {})
