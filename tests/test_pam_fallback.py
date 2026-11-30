from pathlib import Path

import pytest

PAM_DIR = Path(__file__).resolve().parent.parent / "etc" / "pam.d"


def auth_rules(name):
    """Return the auth lines of etc/pam.d/<name>, each split on whitespace."""
    rules = []
    for line in (PAM_DIR / name).read_text().splitlines():
        fields = line.split()
        if fields and fields[0] == "auth":
            rules.append(fields)
    return rules


@pytest.mark.parametrize("name", ["sudo", "polkit-1"])
def test_finger_rule_falls_back_to_password(name):
    rules = auth_rules(name)
    modules = [rule[2] for rule in rules]
    finger = modules.index("pam_fprintd.so")
    password = rules.index(["auth", "include", "system-auth"])

    assert rules[finger][1] == "sufficient"
    assert "timeout=10" in rules[finger][3:]
    assert finger < password
