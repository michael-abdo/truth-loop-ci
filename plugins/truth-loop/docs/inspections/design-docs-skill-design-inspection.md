verdict: pass (revision 2, commit bdc157e)

# Design-docs skill design: inspection

Independent read-only inspection under the I2 severity rule (block only on a contradiction, a
fail-open, an untestable line, a missing id or Pass/fail line, or a project name).

## Round 1 (revision 1, commit 233b2e1): fail, 4 blockers
1. E-DDS-16 linked `--to decision:<D-ID>`; `ledger.py` has no `decision` kind, so the call exits 2.
2. Fail-open: graders, the conflict reader and the case writer could see private sources or the
   people register on a model not on `private_models`.
3. E-DDS-04's subprocess allow-list left out `dashboard.py`, which E-DDS-15 and E-DDS-19 run.
4. E-DDS-20 said "ids and hashes only" yet carried free-text reasons.

## Round 2 (revision 2, commit bdc157e): pass
All four closed: a self-link `element:<ID> --to element:<ID>` (real call exits 0); an input class on
every model call, private calls only on `private_models`, `owner-graded` fallback; `dashboard.py`
on the allow-list; reasons carried as hash plus file location.

## Non-blocking (defaults, left for the owner's sign-off)
- `design_check` checks the recorded model and class, not the wire. Default: record input ids and
  hashes per call so `design_check` derives the class itself.
- `waived: <reason>` is still free text. Default: hash plus location, like other reasons.
- E-DDS-20's "manifest hash is an input of the Spec phase's gate row": label it informational.
- `design_check --signoff` may write `reopened` rows. Default: keep it; say so in E-DDS-18's Pass/fail.
- The self-link hides the "no requirement" orphan finding until Spec links onward. Accepted, disclosed.
- The plugin's own design docs still need shapes for the dashboard lint; open question 12 covers
  only E-DDS. Tracked with build-dashboard open question 4.
