"""Validate references in public-facing planner text before it can be accepted."""
import re

TOKEN = re.compile(r"\{([nlf]):([\w./:-]+)\}")

def validate_text(text, keys):
    def check(match):
        namespace, key = match.groups()
        if key not in keys.get(namespace, ()):
            raise ValueError(f"Unknown token {match.group()}")
        return ""
    plain = TOKEN.sub(check, text)
    if "{" in plain or "}" in plain:
        raise ValueError("Malformed token")
    if any(ch.isdigit() for ch in plain):
        raise ValueError("Numbers in planner text require a source token")
