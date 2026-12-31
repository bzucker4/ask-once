import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "skills/ask-once/scripts/followups.py"
sys.path.insert(0, str(SCRIPT.parent))
import followups as ao  # noqa: E402


def c(who, body, at, assoc="NONE"):
    return {"author": {"login": who}, "body": body, "createdAt": f"2026-0{at}", "authorAssociation": assoc}


def issue(n, who, comments=(), title="It breaks"):
    return {"number": n, "title": title, "body": "it breaks", "author": {"login": who}, "createdAt": "2026-01-01T00:00:00Z",
            "state": "OPEN", "labels": [], "comments": list(comments), "url": f"https://github.com/a/b/issues/{n}"}


ISSUES = [
    issue(1, "ann", [c("mia", "Thanks! Which version are you on?", "1-01T10:00:00Z", "MEMBER"),
                     c("ann", "v2.1", "1-01T14:00:00Z")]),
    issue(2, "bob", [c("mia", "Which version are you on? Also your OS.", "1-02T00:00:00Z", "OWNER")]),
    issue(3, "cy", [c("zed", "same here", "1-01T05:00:00Z"),
                    c("lee", "> which version\nCan you share a minimal repro?", "1-03T00:00:00Z", "COLLABORATOR"),
                    c("cy", "here", "1-06T00:00:00Z")]),
    issue(4, "dee", [c("mia", "Fixed in main, thanks.", "1-02T00:00:00Z", "MEMBER")]),
    issue(5, "ev", [c("ev", "Which version are you on?", "1-02T00:00:00Z", "OWNER")]),  # asker, even if owner
    issue(6, "renovate[bot]", [c("mia", "which version?", "1-02T00:00:00Z", "MEMBER")]),
]


def data():
    return {"repo": "a/b", "fetched": "2026-12-31", "months": 12, "hit_limit": False, "issues": ISSUES,
            "by_number": {i["number"]: i for i in ISSUES}}


def group(*pairs, **kw):
    return {"ask": "Which version?", "field_type": "input", "field_label": "Version", "in_form": "missing",
            "issues": [{"number": n, "quote": q} for n, q in pairs], **kw}


def test_first_ask_only_counts_a_maintainer_asking():
    got = {i["number"]: bool(ao.first_ask(i)) for i in ISSUES}
    assert got == {1: True, 2: True, 3: True, 4: False, 5: False, 6: True}


def test_quoted_text_does_not_count_as_asking():
    i = issue(9, "x", [c("m", "> what version?\nFixed now.", "1-01T00:00:00Z", "MEMBER")])
    assert ao.first_ask(i) is None


def test_report_counts_and_measures_delay():
    rows, errors = ao.check(data(), [group((1, "Which version are you on?"), (2, "Which version are you on?"))])
    assert not errors
    r = rows[0]
    assert r["count"] == 2 and r["answered"] == 1 and r["median_hours"] == 4
    text = ao.report_md(data(), rows)
    assert "asked for more on 3 of 5 issues" in text and "| 2 | Which version? | 4 hours | 1 | missing |" in text
    assert "never answered" in text


def test_only_the_first_reply_counts_so_the_headline_adds_up():
    late = [issue(n, "x", [c("m", "Thanks for the report.", "1-02T00:00:00Z", "MEMBER"),
                           c("m", "Which version?", "1-03T00:00:00Z", "MEMBER")]) for n in (1, 2)]
    d = {**data(), "issues": late, "by_number": {i["number"]: i for i in late}}
    assert any("first reply" in e for e in ao.check(d, [group((1, "Which version?"), (2, "Which version?"))])[1])
    # an issue opened by a bot is not in the headline either
    assert any("#6" in e for e in ao.check(data(), [group((1, "Which version"), (6, "which version"))])[1])


@pytest.mark.parametrize("groups, message", [
    ([group((1, "Which version"), (99, "x"))], "#99 is not in"),
    ([group((1, "Which version"), (2, "made up"))], "not a maintainer's exact words"),
    ([group((1, "Which version"), (5, "Which version are you on?"))], "not a maintainer's exact words"),
    ([group((1, "Which version"), (3, "which version"))], "not a maintainer's exact words"),
    ([group((1, "Which version"))], "at least two issues, found 1"),
    ([group((1, "Which"), (2, "Which")), group((2, "Also your OS"), (3, "minimal repro"), ask="OS")], "already counted"),
    ([group((1, "Which"), (2, "Which"), field_type="slider")], "field_type must be"),
    ([group((1, "Which"), (2, "Which"), in_form="maybe")], "in_form must be"),
    ([group((1, "Which"), (2, "Which"), field_label="")], "`field_label` is missing"),
    ([], "must hold a list"),
])
def test_bad_groupings_are_rejected(groups, message):
    assert any(message in e for e in ao.check(data(), groups)[1]), ao.check(data(), groups)[1]


GOOD_FORM = """name: Bug report
description: Something is broken
body:
  - type: markdown
    attributes:
      value: Thanks for reporting.
  - type: input
    id: version
    attributes:
      label: Version
      description: Run `tool --version`
    validations:
      required: true
  - type: dropdown
    id: os
    attributes:
      label: Operating system
      options: [macOS, Linux, Windows]
  - type: textarea
    id: logs
    attributes:
      label: Logs
      render: shell
"""


@pytest.mark.parametrize("change, message", [
    (lambda s: s.replace("name: Bug report\n", ""), "`name` is required"),
    (lambda s: s.replace("id: os", "id: version"), "used twice"),
    (lambda s: s.replace("id: logs", "id: my logs"), "letters, numbers"),
    (lambda s: s.replace("[macOS, Linux, Windows]", "[]"), "non-empty options"),
    (lambda s: s.replace("[macOS, Linux, Windows]", "[macOS, macOS]"), "unique"),
    (lambda s: s.replace("[macOS, Linux, Windows]", "[None, Linux]\n      default: 3"), "cannot be options"),
    (lambda s: s.replace("[macOS, Linux, Windows]", "[None, Linux]"), "reserved"),
    (lambda s: s.replace("[macOS, Linux, Windows]", "[yes, no]"), "in quotes"),
    (lambda s: s.replace("    id: logs\n", "").replace("label: Logs", "label: Version?"), "used twice"),
    (lambda s: s.replace("label: Logs", "label: 1.3"), "label must be text"),
    (lambda s: s.replace("type: dropdown", "type: checkboxes").replace("[macOS, Linux, Windows]", "[{label: A}, {label: A}]"),
     "checkbox labels must be unique"),
    (lambda s: s.replace("required: true", "required: yes please"), "true or false"),
    (lambda s: s.replace("type: textarea", "type: slider"), "type must be one of"),
    (lambda s: s.replace("      label: Logs\n", ""), "label is required"),
])
def test_form_check_catches_mistakes(change, message):
    import yaml
    assert ao.check_form("f", yaml.safe_load(GOOD_FORM)) == []
    assert any(message in p for p in ao.check_form("f", yaml.safe_load(change(GOOD_FORM))))


def test_a_label_can_repeat_when_both_fields_have_an_id():
    import yaml
    assert ao.check_form("f", yaml.safe_load(GOOD_FORM.replace("label: Logs", "label: Version"))) == []


def run(*args, path=os.environ["PATH"]):
    env = {**os.environ, "PATH": path}
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], env=env, capture_output=True, text=True)


def test_form_command(tmp_path):
    folder = tmp_path / ".github/ISSUE_TEMPLATE"
    folder.mkdir(parents=True)
    (folder / "bug.yml").write_text(GOOD_FORM)
    (folder / "config.yml").write_text("blank_issues_enabled: false\n")
    assert run("form", tmp_path).returncode == 0
    (folder / "bug2.yml").write_text(GOOD_FORM)
    r = run("form", tmp_path)
    assert r.returncode == 1 and "also used by bug.yml" in r.stdout
    (folder / "bug2.yml").write_text("name: [unclosed\n")
    assert "not valid YAML" in run("form", tmp_path).stdout


def test_whole_flow_with_a_stand_in_for_gh(tmp_path):
    (tmp_path / "out.json").write_text(json.dumps(ISSUES))
    gh = tmp_path / "gh"
    gh.write_text(f"#!/bin/sh\ncat {tmp_path}/out.json\n")
    gh.chmod(0o755)
    env_tmp = tmp_path / "t"
    env_tmp.mkdir()
    path = f"{tmp_path}{os.pathsep}{os.environ['PATH']}"
    env = {**os.environ, "PATH": path, "TMPDIR": str(env_tmp)}
    r = subprocess.run([sys.executable, str(SCRIPT), "fetch", "a/b"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "asked the reporter for something on 3" in r.stdout and "#6" not in r.stdout and "#4" not in r.stdout
    file = next(env_tmp.glob("ask-once-*.json"))
    (tmp_path / "g.json").write_text(json.dumps([group((1, "Which version"), (2, "Which version"))]))
    r = subprocess.run([sys.executable, str(SCRIPT), "report", file, tmp_path / "g.json"], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "| 2 | Which version?" in r.stdout, r.stderr
    assert "not installed" in run("fetch", "a/b", path=str(tmp_path / "t")).stderr
