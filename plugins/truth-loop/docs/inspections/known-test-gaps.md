# Known test gaps (open, for the next spec or claims revision)

Each line names a planted fault that every locked test lets through, or a weak check, found during a build or
a retire. None fails open after one slip on today's code; each waits for the next revision of its claims.

| Found | Area | Gap | Suggested case |
|---|---|---|---|
| 2026-11-13, claims-check pins round 2 (mutant sweep, 32 faults) | `claims_check.py` malformed pins | M23: dropping the de-duplication of `malformed_pins` entries leaves every row green | a claims file with the same malformed pin line reached twice expects one entry |
| 2026-11-13, claims-check pins round 2 | `claims_check.py` malformed pins | M28: going on to parse a line after it was filed as malformed leaves every row green | a malformed candidate that also matches a looser pin shape expects no pin and one entry |
| 2026-11-13, gate-phase round 5 build (workflow lenses) | `pipeline.workflow.js` inspector prompt | dropping "a project name." from the inspector's blocking classes stays green: the round-4 regex `\bproject\b` also matches "(project-agnostic)" | match the whole class sentence, not the word |
| 2026-11-13, gate-phase round 5 build | `pipeline.workflow.js` formula probe | the mutant `f.process_exit === 2 && f.exit === 2` → `f.exit === f.process_exit` survives (near equivalent): no fixture answers the probe with exit 0 or 1 plus `no_formulas` | a probe answer with exit 1 and error `no_formulas` expects a stop, not `not_run` |
| 2026-11-13, gate-phase round 5 build | `pipeline.workflow.js` command lines | arguments enter the shell unquoted, as the spec's command text writes them; a path or model name with a blank splits, and the driver then refuses it (fails closed) | a spec revision decides quoting; a case with a blank in `repo` |
| 2026-11-13, gate-phase round 5 retire | gate tests | about 17 workflow mutants get caught only by the locked round-2 and round-4 lanes, not by round 5 | a later retire that drops whole round-4 functions keeps those scenarios |
