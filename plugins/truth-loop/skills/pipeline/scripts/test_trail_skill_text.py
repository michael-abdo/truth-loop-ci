"""Text lane of the trail skill tests: C-TSK-01, C-TSK-02, C-TSK-03 and C-TSK-17 of docs/specs/trail-skill-claims.md.

  C-TSK-01  skills/trail/SKILL.md is the only added file; front matter and numbered steps; the pinned scripts keep every byte
  C-TSK-02  only the named scripts; gate_phase.py only with --resume-only; no stage list restated
  C-TSK-03  required args, defaults and placeholders named; the six withheld args never offered
  C-TSK-17  a red trail is reported in the fixed words: pin words clear after a re-run, a hand link needs a new slug

Per claim four tests: _real reads the real skill (red until skills/trail/SKILL.md exists), _golden_ok (the sample text
passes the judge), _known_bad (the fixture file is rejected), _mutants (each planted fault is rejected).
Run:  python3 -m pytest -q test_trail_skill_text.py
"""
import pytest

import trail_skill_kit as K

CLAIMS = ["C-TSK-01", "C-TSK-02", "C-TSK-03", "C-TSK-17"]


@pytest.mark.parametrize("cid", CLAIMS)
def test_real(cid):
    subject = K.real_text(K.pins_from_claims())
    assert K.JUDGES[cid](subject) == []


@pytest.mark.parametrize("cid", CLAIMS)
def test_golden_ok(cid):
    assert K.JUDGES[cid](K.golden_text()) == []


@pytest.mark.parametrize("cid", CLAIMS)
def test_known_bad(cid):
    assert K.JUDGES[cid](K.load_known_bad(cid)) != []


@pytest.mark.parametrize("cid", CLAIMS)
def test_mutants(cid):
    seen = 0
    for name, m in K.mutate(cid):
        seen += 1
        assert K.JUDGES[cid](m) != [], "mutant survives: %s" % name
    assert seen >= 3
