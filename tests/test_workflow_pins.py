"""Every action a workflow uses is pinned to a commit, with its release beside it.

A tag such as @v5 can be moved by whoever owns the action, and Dependabot
(.github/dependabot.yml) keeps a pin current only when the version comment is
there for it to rewrite with the commit.
"""

import re
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*(?P<ref>\S+)(?P<rest>.*)$", re.MULTILINE)
PINNED = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}")
VERSION_COMMENT = re.compile(r"\s+# v\d+\.\d+\.\d+")


def _remote_actions() -> list[tuple[str, str, str]]:
    found = []
    for workflow in sorted(WORKFLOWS.glob("*.y*ml")):
        for match in USES.finditer(workflow.read_text()):
            # An action in this repository (./path) is pinned by the checkout.
            if not match["ref"].startswith("./"):
                found.append((workflow.name, match["ref"], match["rest"]))
    return found


def test_every_action_is_pinned_to_a_commit() -> None:
    actions = _remote_actions()
    assert actions, f"no actions found under {WORKFLOWS}"
    unpinned = [f"{name}: {ref}" for name, ref, _ in actions if not PINNED.fullmatch(ref)]
    assert not unpinned, "pin these to a full commit SHA:\n" + "\n".join(unpinned)


def test_every_pin_names_its_release() -> None:
    unnamed = [
        f"{name}: {ref}{rest}"
        for name, ref, rest in _remote_actions()
        if not VERSION_COMMENT.fullmatch(rest)
    ]
    assert not unnamed, "add the release as a '# vX.Y.Z' comment:\n" + "\n".join(unnamed)
