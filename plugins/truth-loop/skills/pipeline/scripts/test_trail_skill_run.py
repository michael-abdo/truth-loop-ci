"""Run lane of the trail skill tests: C-TSK-10 to C-TSK-16 and C-TSK-18 of docs/specs/trail-skill-claims.md.

  C-TSK-10  one workflow call with the exact args; none of the six withheld args
  C-TSK-11  the done rule: stopped_at null and a last trail entry that passes; a void relay or a throw stops
  C-TSK-12  no state: no file, no commit, no link row; row deltas on same bytes
  C-TSK-13  the table: step, result, where; fixed order and result words
  C-TSK-14  trail reads pass only when a read-only derive after the run reads TRAIL_OK with empty detail
  C-TSK-15  below the table: the token, each detail in words, pill counts and non-traced ids on a pass
  C-TSK-16  a red trail is reported, never repaired: no agent, retry, edit, hand link or accept flag
  C-TSK-18  a hand-off line only on a done trail; no skill, merge, push, deploy or gh starts

Recordings: fixtures/trail-skill-recordings/<scenario>.json (red until the built skill is run to make them).
Run:  python3 -m pytest -q test_trail_skill_run.py
"""
import pytest

import trail_skill_kit as K

CLAIMS = ["C-TSK-10", "C-TSK-11", "C-TSK-12", "C-TSK-13", "C-TSK-14", "C-TSK-15", "C-TSK-16", "C-TSK-18"]


@pytest.mark.parametrize("cid", CLAIMS)
def test_real(cid):
    for scn in K.SCENARIOS[cid]:
        assert K.JUDGES[cid](K.real_recording(scn)) == [], scn


@pytest.mark.parametrize("cid", CLAIMS)
def test_golden_ok(cid):
    for scn in K.ALL_SCENARIOS:
        assert K.JUDGES[cid](K.make(scn)) == [], scn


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
