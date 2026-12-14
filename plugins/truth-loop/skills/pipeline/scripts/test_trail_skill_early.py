"""Step 0 lane of the trail skill tests: C-TSK-04 to C-TSK-09 of docs/specs/trail-skill-claims.md.

  C-TSK-04  a missing required arg stops at call, naming the arg, before any script, row or file
  C-TSK-05  derive runs first with the caller's paths; exit 2 stops at call with the refusal's error line
  C-TSK-06  UPSTREAM_NOT_GREEN stops at upstream with each stage and reason printed, no workflow, agent or row
  C-TSK-07  an unreadable answer or a word outside the nine stops at unknown; any other word goes to the probe
  C-TSK-08  the probe has the exact form; a miss, a nonzero exit or an odd answer stops at inspection
  C-TSK-09  a hit goes straight to one workflow call; only the three named scripts run

Recordings: fixtures/trail-skill-recordings/<scenario>.json (red until the built skill is run to make them).
Run:  python3 -m pytest -q test_trail_skill_early.py
"""
import pytest

import trail_skill_kit as K

CLAIMS = ["C-TSK-04", "C-TSK-05", "C-TSK-06", "C-TSK-07", "C-TSK-08", "C-TSK-09"]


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
