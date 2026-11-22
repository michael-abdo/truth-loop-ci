# Design-docs skill — design elements (the front of the Design Docs phase)

Signed off by the owner 2026-11-21 on revision 3, all open-question defaults as written. Nothing here builds yet.

Design doc for a new skill, `skills/design-docs/`, that
runs the front of the Design Docs box: pull the sources that exist, help the owner revise design docs
and pictures until he understands the design, take the design to stakeholders, record their yes or no,
and hand the signed result to the build dashboard. The back of the box (signed pictures become tagged
visuals colored by the ledger) is already designed and signed in `build-dashboard-design.md`
(revision 8); this skill produces exactly the page and the ledger rows that design reads, and
redesigns none of it.

Decisions cited: D-DDS-01 = the owner's intent for this skill: the steps form an iterative loop between
stakeholders, existing systems, the owner and an agent skill; the owner first builds his own
understanding and design docs from the data and systems that exist (read-only MCPs) and from
conversation transcripts; the skill pulls those in and helps him iterate until he holds a conceptual
understanding; stakeholders then sign off; the signed visuals become the dashboard that tracks status.
D-DDS-03 = the owner's addition: the skill walks the owner and each stakeholder through the front
layers of the COS Concern-to-Intent method (L1 value, L2 concern with its source named, L2.5
dimensions, L3 intent) to uncover their values and concerns; concerns roll up into intents, and the
intents are the design elements. D-DDS-04 = the owner's correction: the skill stands on its own, usable
without the rest of the pipeline, and stops at L3; everything after L3 is what the pipeline already does.
D-DDS-02 = the owner's privacy rule: sources may hold private data, and the skill never sends them (or
anything derived from them) to a model the project has not cleared for private data. D-PIPE-STAGES = PIPELINE.md stage table (rows "Stakeholders · MCPs (Read)" and "Design
Docs"). D-PIPE-INVARIANTS = V5 (every element names its human-verifiable pass/fail; stakeholders sign
the Design Docs), I2 (a different model inspects), M1 (a trail, never a hand-set status).
D-PIPE-RINGS = `docs/symmetry/rings.md` (a red at ring 3 returns to Design Docs). D-PIPE-LEDGER =
the ledger section. D-PIPE-AGNOSTIC = CLAUDE.md §1.

## Revision 3

Six small fixes the owner approved on 2026-11-21, then signed:
1. E-DDS-04: for each model call the round file records the input ids and their hashes; `design_check`
   works out the input class itself from them (private when any id is a private source or the register)
   and no longer trusts a recorded class. E-DDS-12 and the Pass/fail follow.
2. `waived: <reason>` (E-DDS-07, the handoff in E-DDS-20, open question 15) becomes a reason hash plus a
   file location, like every other reason.
3. E-DDS-20: the sentence "the manifest hash is an input of the Spec phase's gate row" now carries the
   label informational.
4. E-DDS-18: the Pass/fail says that `design_check --signoff` may write `reopened` rows.
5. E-DDS-16: the self-link and its hidden "no requirement yet" finding stay; the owner accepted this.
6. Open question 12 widens: the dashboard lint covers every element in the project's own
   `docs/design/*.md`, so the plugin's own design docs need shapes too; tracked with the build
   dashboard design's open question 4.

## Revision 2

Closes four inspection blockers and applies four defaults. Fixes:
1. E-DDS-16: the ledger accepts link kinds `element, requirement, claim, test, commit` only, so a link to
   `decision:<D-ID>` exits 2. Release now writes a self-link `element:<ID>` to `element:<ID>` pinned to the
   block hash; the decision id stays in the review log and round file; a Pass/fail line runs the real
   `ledger.py link` and expects exit 0.
2. Fail-open on private data (E-DDS-04, -05, -07, -10, -13, open question 5): every model call, whatever
   its role, uses a model on `private_models` whenever its input derives from a private source or the
   register; the round file records model and input class and `design_check` fails a mismatch; predict
   questions use public sources or invented fixtures; with no second cleared model the owner does the
   job and the round file says `owner-graded`.
3. E-DDS-04: the subprocess allow-list now names `dashboard.py`.
4. E-DDS-20: the manifest carries a reason hash and a file location for each parked concern and conflict,
   never the text.

Defaults applied: reopen scans for changed block hashes at `design_check --signoff` and at every
`design_review` call (E-DDS-18); `--signoff` cross-checks the review log's ledger row ids against the
ledger when one exists (E-DDS-19); each stakeholder's packet shows only that person's concerns plus the
conflicts naming them (E-DDS-16); E-DDS-20's account of what the Spec phase does is informational, the
Spec phase's own design decides.

## COS layers and who does each one

| COS layer | What it is | Done by |
|---|---|---|
| L1 Value | what a person ultimately protects | this skill (E-DDS-05) |
| L2 Concern | a felt threat, "What if X?", source named | this skill (E-DDS-06) |
| L2.5 Dimensions | the object's properties, tested for escapes | this skill, when the register is large (E-DDS-07) |
| L3 Intent | a universal positive claim; one per design element | this skill (E-DDS-08, E-DDS-09); signed by stakeholders |
| (inspection, I2) | a different model checks the design for contradictions | the pipeline's spec inspection |
| human-verifiable Pass/fail | the check a person runs in ten seconds | Spec phase; this skill may draft the who-confirms line only |
| L4 Failure = NOT(intent) | the intent negated | Claim phase (claims) |
| L5 QA test | binary test that proves the intent | Test phase (locked tests with known-bad fixtures) |
| L6 Update set | the code that satisfies the intent | Build phase |
| L6.5 Validation | independent check against the original | review lenses and the fixer |

This skill writes no L4 failure, no L5 test, no Pass/fail that binds and no code.

## What the skill touches, and what it never touches

| Touches | Never touches |
|---|---|
| `docs/design/*.md` element headings it drafts, the page `docs/design/build-dashboard.html` outside its data block, `docs/design/sources/`, `docs/design/rounds/`, `docs/design/review/`, `docs/decisions/` (decision records, the conflict list, the committed register index), `.truth/sources/`, `.truth/design-cos/`, `.truth/design-rounds/`, ledger rows through `ledger.py` and `gate_phase.py` | `ledger.py`, `gate_phase.py`, `dashboard.py` and `pipeline_config.py` (their bytes); the page's data block between its marker comments; `ledger.db`; any decision id starting `DEMO-`; any write-capable tool of any source system |

Design doc headings of the form `#### <ID> · <title>` are design elements for the build dashboard's lint
(E-DASH-06): every one needs a shape on the page. So this skill writes that heading form for design
elements only; sources, questions, decisions, rounds and packets use other forms and other folders.

#### E-DDS-01 · One interactive skill, seven steps, one folder, standalone
Cites D-DDS-01, D-DDS-04, D-PIPE-STAGES. Decision: `skills/design-docs/` holds `SKILL.md` and `scripts/`
(standard library only, run with `-I`). The skill is interactive, not a workflow script, because its
middle needs the owner's answers. It stands on its own: no sibling import, usable in a repo with none of
the rest of the pipeline. It calls `ledger.py`, `gate_phase.py` and `dashboard.py` only when the repo
holds them (config `ledger = true`); without them the review log (E-DDS-17) and the committed files are
the record, and the same rows can be written later from the log. Seven steps, each ending in one check
whose exit code decides: (1) intake, (2) people: values, concerns, intents, conflicts (L1 to L3),
(3) revision rounds, (4) ready, (5) stakeholder review, (6) sign-off, (7) handoff to the next phase
(E-DDS-19, E-DDS-20). Intake reopens whenever a later step needs a source. A step opens only when the one
before it closed green; a red or a stakeholder "no" sends work back to step 3, or to step 2 when the no
states a concern the register lacks, never sideways (D-PIPE-RINGS). Five scripts, each added through the
claims, tests, review, handoff loop and never by hand (PIPELINE.md build rule): `source_pin.py` (E-DDS-02,
E-DDS-03), `design_cos.py` (E-DDS-05 to E-DDS-10), `design_check.py` (E-DDS-11, E-DDS-15, E-DDS-19,
E-DDS-20), `design_round.py` (E-DDS-12 to E-DDS-14) and `design_review.py` (E-DDS-16 to E-DDS-18). The
skill's mutable state lives in committed files plus ledger rows; the one conversation holds nothing a
fresh clone needs. Why this one: one place the owner starts from, a script per step so no step rests on
an agent's word, and a repo can adopt it before it adopts the rest. What the other costs: a workflow
with no human step (the owner cannot iterate in it); loose prose steps (nothing stops a skipped step); a
skill that needs the whole pipeline first (nobody can start). What this one costs: five scripts to
build and a skill the owner must drive. Pass/fail: `SKILL.md` names the seven steps in order; each
script refuses (exit 2, writes nothing) when its step's predecessor has not closed; none of the five
scripts imports a network module or a sibling pipeline script, or touches a file named in the "never
touches" column (a test greps the imports and runs each script against a repo whose protected files are
read-only); the full flow to sign-off runs in a repo holding none of `ledger.py`, `gate_phase.py` and
`dashboard.py`.

#### E-DDS-02 · Intake reads four kinds of source, read-only, through a declared list
Cites D-DDS-01, D-PIPE-STAGES (row "Stakeholders · MCPs (Read)": read-only pulls, hash-pinned,
sources named). Decision: four source kinds (the fourth, `session`, is in E-DDS-05). `mcp`: a read-only call to a connected data tool.
`system`: a read of an existing system (a file, a dashboard export, a repo, a command's read-only
output). `transcript`: a conversation record (a chat export, a meeting transcript, a call's text, a
stakeholder's written reply). `session`: the owner's own words typed in the skill's session, saved verbatim (E-DDS-05). The project lists in `.truth/design-docs.toml` (a file of its own;
`pipeline_config.py` is not touched) the read tools it allows, by name. The agent calls a listed tool,
saves the answer's bytes to `.truth/sources/<id>.<ext>` and runs `source_pin.py add`; the script
refuses, writing nothing, when the named tool is not on the list. A write-capable tool is never listed.
Why this one: the owner builds his understanding from what exists, and a named list shows what the
skill may touch. What the other costs: letting the agent call any tool (a read that turns into a
write unseen); a fixed list in the plugin (names one project's tools, breaks agnosticism). What this
one costs: the script cannot stop a call the agent makes outside the skill, so the list guards the
pin, not the wire; the project adds a tool-permission hook for the wire (open question 1). Pass/fail:
`source_pin.py add` with a tool absent from the list exits 1 and leaves the index byte for byte as it
was; a listed tool writes one index line and one captured file; a source the agent never saved to
`.truth/sources/` cannot be cited (E-DDS-03).

#### E-DDS-03 · Every source is pinned by hash; every claim cites a pinned source
Cites D-PIPE-STAGES, D-PIPE-INVARIANTS (M1). Decision: `docs/design/sources/index.jsonl`, append-only,
one line per pull: id `S-NN`; kind; locator (a tool name plus its arguments as JSON, or a path
relative to a root alias the config names; never an absolute or machine path); read time with its
offset; sha256 and byte count of the captured bytes; class `public` or `private` (E-DDS-04); the model
that read it; `supersedes` (an earlier id of the same locator, or none). The script computes the hash
from the file; no flag carries one (the `pin_pull.py` rule). A re-pull of the same locator writes a
new id and leaves the old line; a claim keeps citing the id it was written from, and `design_check`
lists every claim whose cited source has a newer pull as "may be stale" (a note, never a block).
A design element's text cites a source as `S-07#L12-18` (the captured file's line range; a transcript
uses its line or turn numbers). `design_check` re-hashes every captured file present, confirms each
cited id and range exists, and refuses a cited id that no index line holds. Captured bytes stay
gitignored, so on a fresh clone the index says what was read and `design_check` reports each file
"not here, cannot re-hash" (amber for that row, never a pass). A gate row, stage `design-sources`, is
written through `gate_phase.py` with the docs, the index and the captured files as inputs, so `resume`
skips it only on the same bytes. Why this one: a claim traces to bytes, and a source that moved shows
up as a new pull. What the other costs: citing a URL or tool name only (the source can change
underneath); committing captured bytes (leaks private data). What this one costs: the owner re-pulls
to refresh, and a clone cannot re-verify. Pass/fail: editing a captured file by one byte makes
`design_check` exit 1 naming the id; a cite of `S-99` with no index line exits 1; a cite range past the
file's last line exits 1; a second line with an existing id is refused; a re-pull of a locator leaves
the old line and notes the old cite "may be stale"; with the captured file deleted the row reads
"not here", never "ok".

#### E-DDS-04 · Private by default; the skill never sends a source to an outside model
Cites D-DDS-02, D-PIPE-AGNOSTIC. Decision: every source is `private` unless its locator matches a
`public_locators` entry in the project config; the agent cannot mark one public. The config also holds
`private_models`, the models the project allows to read private sources; an empty or absent list means
no private source may be read at all, and `source_pin.py add` refuses it. The pin records the reading
model, and `design_check` fails when a private source's reader is not on the list. Five more rules:
(a) scripts hold no network call and print counts, ids and hashes only, never source text; (b) every model
call the skill makes (reader, grader, conflict reader, case writer, any other) records, in the round
file (E-DDS-12), its model and every input id with that input's hash (source ids, the register, owner
answer ids, element, question and draft ids with their block hashes). `design_check` works out the
input class itself from those ids and never trusts a recorded class: the call is `private` when any id
is a private source in the index, the people register, an owner answer or session text, or an element,
question or draft that cites a private source id; `public` otherwise. A `private` call uses a model on
`private_models`, and `design_check` exits 1 on a derived-`private` call whose model is off the list, on
a call with no input ids and hashes, and on an input hash that matches no file on disk. Where no second
cleared model exists beside the drafter, the owner does that call's job himself and the round file says
`owner-graded`; nothing private goes to an uncleared model to fill the gap; (c) committed files hold no run of 8 or more consecutive words (case
folded) copied from a private source or from the people register's text (E-DDS-05): `design_check` scans the docs, the page, the index and the round
files against every private captured file present, and exits 1 naming file and id; (d) the review
packet (E-DDS-16) carries ids for a private source and never its text; (e) the scripts' only subprocess
targets are `ledger.py`, `gate_phase.py` and `dashboard.py`. The plugin holds no source,
locator or model name; its fixtures use invented ones. Why this one: the safe default costs one config
line, and a leak check turns a promise into an exit code. What the other costs: public by default (one
forgotten mark leaks); trusting the agent to paraphrase (no check). What this one costs: a project
with no `private_models` list cannot use private sources until it writes one, and the 8-word scan
catches copied runs, not a paraphrase that still reveals a fact. Pass/fail: a locator with no
`public_locators` match pins as private; a private pin with an empty `private_models` list exits 1,
nothing written; a design doc holding 8 words of a private file exits 1 naming the file and id, and 7
words pass; a private pin whose reader model sits off the list fails `design_check`; a round file with a
call that lists a private source id on a model off the list fails `design_check` even when the entry
writes the class `public`, a call entry with no input ids and hashes fails, and the same call with no
cleared second model passes only as `owner-graded`; no script of the skill imports `socket`, `http`, `urllib` or `ssl`,
and none runs a subprocess against anything but `ledger.py`, `gate_phase.py` and `dashboard.py`; a script's JSON output holds no run of 8 words from any captured file.

#### E-DDS-05 · A people register: values first, for the owner and for every stakeholder
Cites D-DDS-03, D-PIPE-INVARIANTS (V5). Decision: the skill follows the COS Concern-to-Intent method
by name, as far as L3: L1 value, L2 concern, L2.5 dimensions, L3 intent (the table above). Right after intake it
opens a register of people: the owner first, then every stakeholder named in `.truth/design-docs.toml`
(opaque handles). For each person it proposes L1 values (what he or she ultimately protects, `VAL-<handle>-NN`)
from sources already pinned, then asks for the person's own words to confirm or correct them. The owner
answers in the session; the skill saves that exchange verbatim to a captured file and pins it as a
source of kind `session` (a fourth kind beside E-DDS-02's three; private, E-DDS-04). Every model call that
proposes values, concerns or intents reads that text or the register, so it runs on a `private_models`
model (E-DDS-04 rule b). A stakeholder is never interviewed by
the skill: it reads transcripts and read-only records first, and when they say too little it writes a
short question set as a draft the owner may send; the written answer comes back as a pinned
`transcript` source. A value is `confirmed` only when a pinned source holds that person's own words;
otherwise it stays `proposed`, and anything built on it is marked so in every packet. Silence confirms
nothing. The register's text lives in `.truth/design-cos/<slug>-people.md` (gitignored: a person's
values and fears are personal data); the committed index `docs/decisions/<slug>-cos-index.jsonl` holds
per entry the id, handle, layer, source cite and the text's hash, never the text. Why this one: the
design starts from what each person protects, and a design that skips a stakeholder's values meets
that stakeholder first at sign-off. What the other costs: starting from requirements (the values
behind them stay hidden, and conflicts surface late); an agent that fills values from guesses (the
owner and stakeholders sign for words they never said). What this one costs: a register to keep, and
a stakeholder with no pinned words stays `proposed`. Pass/fail: an entry with no source cite exits 1; a
stakeholder value marked `confirmed` whose cite is an owner `session` exits 1; a handle absent from the
config is refused; the committed index holds no run of 8 words from the register text; the owner's
entries are written before any stakeholder's; a proposing call fed session text or register
text on a model off `private_models` is refused.

#### E-DDS-06 · Concerns: "What if X?", each with a person, a value and a source named
Cites D-DDS-03. Decision: for each value the skill proposes L2 concerns, each a felt threat worded
"What if X happens?" and stored as `CON-<handle>-NN` with: the person, the value it threatens (a `VAL`
id) and the source cite naming where the person said or showed it (a transcript line, a record, or
the person's own words pinned as in E-DDS-05). A concern with no person, no value or no cite is
refused. The skill asks "what could go wrong?" only to fill a gap and never offers its own concern as the
person's. Concerns stay per person and are never merged across people, so who feared what survives
into the packet. A concern the agent finds without a person's words is allowed only as an
adversarial concern (E-DDS-07), owned by no one. Why this one: a concern with a name and a source can be
answered, and a stakeholder can later check their own was heard. What the other costs: one pooled list
of risks (nobody's, so nobody confirms it); concerns without a source (the agent's fears pass as the
people's). What this one costs: more entries than a pooled list. Pass/fail: a concern citing an
unregistered value or a missing source exits 1, nothing written; two people's near-identical concerns
stay two ids; every concern's text starts "What if".

#### E-DDS-07 · Dimensions when coverage must be exhaustive, tested by an outside reader
Cites D-DDS-03, D-PIPE-INVARIANTS (I2). Decision: the COS L2.5 gate runs when the register holds more than 3
independent concerns, or the owner asks for exhaustive coverage. The skill names the objects the design
handles, lists each object's properties (the properties are the dimensions, `DIM-NN`), then a
different-model agent writes 20 adversarial failure cases meant to escape the dimensions; its input is
`private` whenever the register or a private source feeds it, so that model is on `private_models` too
(E-DDS-04 rule b), or the owner writes the cases and the round file says `owner-graded`. A case that
escapes becomes a new dimension or an adversarial concern `CON-ADV-NN` (owned by no person, needing
the owner's confirmation). It repeats until no case escapes or 3 rounds pass; leftovers become open
questions with defaults. The count of cases and escapes goes in the round file. The later COS layers
(failure, test, formal predicates, independent code validation) belong to the Claim, Test and Build phases, not here. A project
under the threshold records `waived: <reason hash> <file location>` instead (the reason's text sits in the file, never here). Why this one: the gaps no person named are
the costly ones, and properties of the object count what brainstorming misses. What the other costs: no
dimension pass (unknown unknowns reach the build); an exhaustive claim with no test. What this one
costs: one agent call per round and a second model. Pass/fail: 4 concerns with neither a dimension
record nor a `waived` line fail `design_check`; a `waived` line holding free text instead of a hash and a file location exits 1; a record claiming zero escapes with fewer than 20 cases
exits 1; the case writer on the drafter's model is refused; a case writer off `private_models` given register
text is refused; an escaping case left unrecorded exits 1.

#### E-DDS-08 · Concerns roll up to intents; the owner confirms each as a decision
Cites D-DDS-03, D-DDS-04, D-PIPE-STAGES (the decision record, human-confirmed), D-PIPE-INVARIANTS (M1).
Decision: the agent proposes, per cluster of concerns, an L3 intent: one universal positive claim with
a quantifier (every, all, always, never, no), testable in principle, never a compound sentence. The
skill writes no L4 failure line: negating the intent is the Claim phase's job. The owner confirms or
rewrites. A confirmed intent is a decision record in `docs/decisions/<slug>-decisions.md`,
`### D-<AREA>-NN · <title>` (three hashes, never four), holding the intent, the `CON` and `VAL` ids it rolls up,
and `Confirmed by owner: <date>` or `Open`. Every concern of every person ends in one of two states:
rolled into at least one decision, or `parked` with the owner's written reason; none is dropped
silently. `design_check` refuses a decision with no concern id, a concern in neither state, and a
decision still `Open` when an element cites it. Why this one: each element reaches people's concerns
through an intent the owner closed, so the trail runs from a person's worry to the element and on to the
pipeline. What the other costs: elements drawn straight from requirements (no worry behind them);
agent-confirmed decisions (a self-signed trail); writing the failure and the test here (a second copy of
what the Claim and Test phases already own). What this one costs: the owner confirms each intent and
writes a reason for each parked concern. Pass/fail: a decision rolling up no concern exits 1; a concern
neither rolled nor parked exits 1 and blocks `ready`; a parked concern with no reason exits 1; an intent
with no quantifier word is listed as advice; no file the skill writes holds an L4 failure, an L5 test or
a binding Pass/fail line (a test greps the output files); a `### D-` heading never matches the element
heading rule.

#### E-DDS-09 · Each element is an intent; it may carry a draft "who confirms" line
Cites D-DDS-03, D-DDS-04, D-PIPE-INVARIANTS (V5). Decision: an element is one confirmed intent plus how
the design meets it, plus an optional `Confirms (draft):` line naming the handles of the people whose
concerns it answers (the people likely to run the check later). The line is a draft for V5; the binding
Pass/fail is written downstream at Spec, from this line. The `Confirms` set is checked against the
chain element, decision, concern, person: every person the chain reaches must appear, so a stakeholder's
concern never reaches the Spec unseen, unless the owner records `not asked: <reason>`. Those handles
are the element's required stakeholders at review (E-DDS-16); the config adds only role-wide signers.
At review each confirming person gets one validation question: "if this held, would your concern be
answered?"; an answer of "not answered" is a `no`. Why this one: the signer set comes from the concerns,
not from a list that drifts, and the Spec phase gets the names it needs. What the other costs: a
hand-listed signer set; the skill writing the binding pass/fail (a second author for what Spec owns).
What this one costs: an element with many concerned people needs many yes. Pass/fail: a `Confirms` handle
absent from the config exits 1; an element whose chain reaches person X and whose `Confirms (draft)`
omits X, with no `not asked` line, exits 1; an element with no `Confirms (draft)` line is a finding
unless the owner records `none: <reason>`; the skill writes no line labelled `Pass/fail` into an element.

#### E-DDS-10 · Conflicting values surface as a conflict list and never resolve silently
Cites D-DDS-03, D-PIPE-RINGS. Decision: a conflict is two entries (values, concerns or intents) from
different people, the owner included, that cannot both hold, or an intent that meets one person's
concern at the cost of another's. The agent proposes conflicts while the register grows; before
`ready`, a different-model reader takes the register and decisions, labelled by handle, and lists the
pairs it judges in conflict. The register makes that input `private`, so the reader is on `private_models`
(E-DDS-04 rule b); with no second cleared model the owner reads it and the round file says `owner-graded`; each one missing from the list is a finding. Two sources that disagree
join the same list (kind `source`). The list is `docs/decisions/<slug>-conflicts.md`, entries
`### CFL-NN · <title>`, each naming both ids and people, what each protects and a status:
`open`, `owner-decided`, `for-review` or `stakeholders-agreed`. Only the owner moves a status, by one
of four acts, each written with its reason: one value wins; a new intent meets both; send both people the
conflict in their packets; park it. The skill never picks. When the owner decides against a person's
concern, that person's packet carries the conflict as its own item, so they can say no (a pinned `no`
reopens it). Why this one: conflicts between people stay visible and owned, and the stakeholder who
lost gets to object. What the other costs: the agent smoothing conflicts into one blended intent
(the loser never sees the trade); settling them in the owner's head (no record). What this one costs: an
open conflict blocks `ready`, and the owner makes the call. Pass/fail: a pair the reader flags and the list
lacks exits 1 in `ready`; an `open` entry blocks `ready`; a `for-review` entry appears in both people's
packets; `release` refuses an `owner-decided` entry against a stakeholder with no packet item; a status
change with no owner act (a pinned `session` cite) is refused; a conflict reader off `private_models`
given the register is refused.

#### E-DDS-11 · Elements satisfy decisions, in the repo's own shape less the binding Pass/fail
Cites D-PIPE-INVARIANTS (M1: an element cites a decision), D-DDS-04, E-DASH-06. Decision: the agent
drafts, the owner confirms. An element in `docs/design/<slug>-design.md` takes the repo's existing shape:
`#### E-<AREA>-NN · <title>` then `Cites` (decision ids from E-DDS-08), `Intent` (the L3 sentence),
`Decision`, `Why this one`, `What the other costs`, `What this one costs`, `Confirms (draft)`
(E-DDS-09). No `Pass/fail` label: the Spec phase writes that. `design_check` refuses an element that
cites no decision id, a decision id no record holds, a decision still `Open`, an element missing one of
the seven labels, and an element whose cited decisions reach no concern. Source cites (E-DDS-03) may
appear anywhere in an element's text; the trail from element to person is element, decision, concern,
source. Why this one: the shape is the one every signed design here already uses, and the build
dashboard's lint reads its heading. What the other costs: a new shape (a second format to read and
lint). What this one costs: the author writes seven labelled paragraphs per element. Pass/fail: an
element citing `D-X-09` with no record exits 1 naming both; an `Open` decision cited by an element exits
1; an element with a missing label exits 1 naming the label; a heading in the decision, conflict or
register files never matches the element heading rule.

#### E-DDS-12 · A revision round: what the skill produces each time
Cites D-DDS-01, D-PIPE-RINGS. Decision: each round numbered N writes `docs/design/rounds/<slug>-rNN.json`
and shows the owner one page of five parts. (1) Change table: every changed element, picture and decision
since the last round, each row citing the source id or owner answer that caused it; a change with no
cause is flagged. (2) Doc diff: the design docs against the previous round's hashes, by element block.
(3) Picture diff: shape tags added, removed or moved, and the page's picture list. (4) Open items:
an `open` conflict (E-DDS-10, both cites shown by id), a concern neither rolled nor parked, an element with no source, a source no element
uses, a decision still open. (5) The check questions of E-DDS-13. The owner answers, redirects ("this
element is wrong, because..."), or adds a source; the skill folds each into the next round. Each
owner answer lands in `.truth/design-rounds/rNN-answers.md` (gitignored); the committed round file holds
question ids, element ids, grades, the answers' hashes, each model call's model and its input ids with hashes
(E-DDS-04 rule b) and the change table's cites, never an answer's text. The skill drafts and redraws; it never decides a contradiction between sources, the owner does.
Why this one: a round the owner can read in one sitting, with every change tied to its cause. What the
other costs: a rewritten doc handed over whole (the owner cannot see what moved); no recorded cause (a
change nobody can trace). What this one costs: a round file and a change table to keep honest. Pass/fail:
a round with a changed element and no cause cite exits 1 in `design_check`; an `open` conflict between two sources or two people appears in part (4) until the owner decides it; the committed round file holds no
run of 8 words from any answer file.

#### E-DDS-13 · "Understands" means: restates, predicts and breaks it, and the owner says so
Cites D-DDS-01, D-PIPE-INVARIANTS (I2). Decision: the skill never judges that the owner understands by
asking "do you understand?". Each round it writes check questions from the current text, three kinds:
restate ("in your words, what changes for whom?"), predict ("given this input, what does the page show?", the input taken only from a `public` source or an
invented fixture the skill writes, never from a private source) and break ("name a case where this element gives the wrong result"). Coverage
rule: one question for every element with no `match` at its current block hash, one reading question per
picture ("which shape shows X, and what turns it red?"), and one per open conflict. A grader on a
different model from the drafter (refused otherwise) marks each answer `match`, `partial` or `miss`
against the element's own text, and must point at the lines that support a `match`. The owner's answers
are private, so the grader is on `private_models` (E-DDS-04 rule b); with no second cleared model the
owner grades himself and the round file says `owner-graded`. An answer sharing a
run of 12 or more words with its element's text counts as copied, grades nothing and the question
returns reworded. A `match` binds to the element's block hash: an edit after the match reopens that
element. The owner has the last word on his own understanding: he may overrule a grade; the override and
his reason go in the round file. When every element and picture holds a `match` (or an owner override),
the owner may say ready; `design_round.py ready` writes the mark only when that coverage holds on the
hashes now on disk, and writes one gate row, stage `design-ready`, through `gate_phase.py` (inputs: the
docs, the page, the index, the latest round file). Why this one: restating, predicting and breaking
cannot be done by pattern-matching a yes, and the hash keeps a match from outliving an edit. What the
other costs: a self-rating ("I understand", unchecked); a score threshold (a number with no meaning).
What this one costs: a grader call per round and an owner who answers in writing. Pass/fail: an answer
copying 12 words of its element returns the question; an element edited after a `match` shows no match
again; `ready` with one element ungraded exits 1 naming it; `ready` after an owner override writes the
row and the round file names the override; a grader on the drafter's model is refused; a predict question citing a private source exits 1; a grader
off `private_models` given an owner answer is refused, and with no cleared second model the round passes
only as `owner-graded`.

#### E-DDS-14 · The owner loop stops on four rules, and never forwards by itself
Cites D-DDS-01. Decision: the loop stops when (a) `ready` is written and `design_check` passes (E-DDS-17, E-DDS-03,
E-DDS-04), the normal exit; (b) a round cap is reached (config key `max_rounds`, default 5) with open
questions left, and the skill lists them as owner decisions each with a default; (c) two rounds in a row
change no design-doc or page byte and add no new `match`, the stall stop; (d) the owner says stop. The
skill applies the stops in that order and reports which one fired. A stop never writes a `ready` mark
and never starts stakeholder review; moving on is a separate act, the owner's `design_review.py
release` (E-DDS-16). Why this one: a loop with no end spends the owner's hours and an agent's budget
on one stuck question, and a stop that forwards by itself puts an unready design in front of
stakeholders. What the other costs: no cap (endless rounds); auto-release on ready (the owner's
word skipped). What this one costs: a stalled design needs a human pick. Pass/fail: round 6 with
`max_rounds` 5 refuses to start and prints the open questions; two identical rounds in a row print
"stalled"; none of the four stops writes a `ready` row or a review packet.

#### E-DDS-15 · Pictures start from the plugin's template and carry the tags the lint reads
Cites D-PIPE-PHASES, E-DASH-01, E-DASH-05, E-DASH-06. Decision: the skill drafts the pictures the owner
needs to understand THIS design (flow, parts, rings, whatever the design calls for), copying the
starter `skills/pipeline/templates/build-dashboard.html` to `docs/design/build-dashboard.html` once
and editing only outside the marker block. Every shape for a pipeline phase gets `data-phase`, every
shape for an element `data-element`, every ring shape `data-ring`, as E-DASH-01 defines. The skill
never hand-writes the data block and never sets a status; the build dashboard's script fills it.
During rounds the skill runs `dashboard.py --lint` as advice and prints its faults; before release
(E-DDS-16) a lint exit other than 0 blocks. Where `dashboard.py` is absent the lint is unavailable: release
still runs, the packet says "page not linted", and the dashboard handoff (E-DDS-19) refuses. Why this one: the pictures the owner revises become, unchanged, the
ones that carry status, and the lint is the one place a drifted tag shows. What the other costs: the skill
re-implementing the tag rules (two copies drift); drawing the page after sign-off (the pictures never
guided the design). What this one costs: the dashboard handoff waits on the dashboard script, and the owner reads
pictures with raw tags in them. Pass/fail: the skill's edit leaves the bytes between the markers
unchanged; a page with an element id no shape tags exits 1 from the lint and `release` refuses; with
`dashboard.py` absent `release` writes the packet marked "page not linted" and `--handoff-dashboard` refuses; the skill sets no color,
status or `data-` value outside the three tag names.

#### E-DDS-16 · A review packet frozen by hash; releasing it takes the owner's act
Cites D-PIPE-INVARIANTS (V5), D-PIPE-RINGS. Decision: `design_review.py release` (refused unless the
latest `design-ready` check passed on the bytes on disk, the source check passed and, where the lint exists, it exited 0)
writes `docs/design/review/<slug>-pNN.json`: the packet id `P-<slug>-NN`, one entry per element with its
block hash, the file hashes of the docs and of the page with its data block stripped, the source ids
cited (a private source as id only), and the required stakeholders per element (the `Confirms` handles, E-DDS-09). Stakeholders come from
`.truth/design-docs.toml`: each has an opaque handle, a role label, the element ids or "all" they must
sign, and the channel the owner uses. The skill also writes one human-readable packet per stakeholder (per element: the
intent in plain words, that person's own concerns it answers and no one else's, its picture, the validation question of E-DDS-09, a yes/no/question line, plus each conflict that names that person) and a draft
note. It never sends anything; sending is the owner's act, and the connected source tools are
read-only. With the ledger present, release writes one ledger link row per element, a self-link,
`link --from element:<ID> --to element:<ID> --pin <block hash>`, so the build dashboard's
design-signoff (which reads link rows with `from_kind='element'`) shows a grey chip for every element the
packet holds. The ledger's link kinds are `element, requirement, claim, test, commit`, so a link to a
`decision:` id exits 2; the decision id therefore stays in the review log and the round file, and
`ledger.py` does not change. A self-link leaves `orphans` quiet for the element and also hides its
"no requirement yet" finding until the Spec phase links it onward. The owner accepted this on
2026-11-21: the self-link and its hidden finding stay. Why this one: stakeholders sign
what was frozen, and the dashboard shows the open set from the first packet. What the other costs:
reviewing the live docs (stakeholders sign a moving text); skill-sent messages (an outward act on its
own); a link to the decision (the ledger refuses the kind). What this one costs: any later edit needs a
new packet, and the missing-requirement finding for an element waits on the Spec phase's links. Pass/fail: `release` with a failed
`design-ready` check, a failed lint or a changed doc exits 1 and writes nothing; a release writes one link
row per element, each made by running the real `ledger.py link --from element:<ID> --to element:<ID> --pin <hash>`
on a fresh ledger, which exits 0 (a non-zero exit from it makes `release` exit 1 naming the element), after
which `ledger.py orphans` reports no finding for that element and `pills` lists it; the same call with
`--to decision:<D-ID>` exits 2; a packet for stakeholder X holds no concern text of stakeholder Y apart from
a conflict naming X; the packet names no private source text; the skill makes no call to a send or write tool.

#### E-DDS-17 · A stakeholder's yes or no lands as a signoff row, only with their words pinned
Cites D-PIPE-INVARIANTS (V5), D-PIPE-LEDGER, E-DASH-02. Decision: a reply (a message, a call's text, a
spoken answer the owner typed up) is a source of kind `transcript`, pinned like any other (E-DDS-03).
`design_review.py record` takes the packet, the element, the stakeholder handle, the verdict and the
reply's source cite, and refuses without a pinned reply that holds the cited range. The agent may
propose the mapping from a reply to elements and verdicts; the owner confirms it before `record` runs.
`record` runs `ledger.py signoff --element <ID> --owner <handle> --decision <D-ID> --verdict yes|no`.
The ledger's pill and the dashboard read the latest row per element whoever signed it, so the skill
orders its writes so the last row always equals the true aggregate: a `no` is written at once; yes rows
are written only when every required stakeholder for that element holds a yes on the same packet, one
row per stakeholder, so the last row says yes. A yes never carries across an edit: it binds to the
element's block hash in `docs/design/review/<slug>-reviews.jsonl` (packet, element, handle, verdict,
reply cite, ledger row id). The skill never writes a decision id starting `DEMO-` and refuses one;
the demo sign-off is another phase's. The dashboard's design-signoff chip does not know the packet
hash (the open question 7 of the build dashboard design, ledger decision row 6); the skill reports a
stale yes itself and the legend still says so. Why this one: a verdict traces to a person's words, and
the page cannot read green on one stakeholder's yes while another said no. What the other costs: the
owner typing verdicts by hand (no trace to words); one row per reply with no aggregate rule (a later yes
hides an earlier no). What this one costs: the aggregate rule delays a yes row until all have said yes.
Pass/fail: `record` with a reply source that does not hold the cited range exits 1, no row; two
required stakeholders, A no then B yes, leave the latest row a no; both yes write two rows, the second
a yes; an attempt with a decision id `DEMO-1` is refused; a verdict on an element whose block hash
changed since the packet exits 1 naming it.

#### E-DDS-18 · A "no" returns to the revision loop; reopening and withdrawing stay honest
Cites D-PIPE-RINGS (red at ring 3 returns to Design Docs), D-PIPE-INVARIANTS (V5). Decision: a `no` puts
the element back into step 2. The next round lists it first, with the pinned reply cite, and the owner
picks one of three: revise (a new block hash; the element goes into the next packet and every required
stakeholder reviews it again, earlier yeses on the old hash do not count); defend (the same text goes
again with the owner's reason, and the stakeholder's verdict must change; the skill never overrides a
stakeholder); or withdraw. Two further rules close ledger gaps. Reopen: `design_check --signoff` and every `design_review` call first scan for element blocks whose hash
changed since the packet; when an edit changed an element
whose latest ledger verdict is yes, the skill writes a `no` row with owner `reopened` and a decision id
ending `:reopened`, so the page reads red until the new packet is signed (fail closed; the review log
holds the reason). Withdraw: a link row cannot be deleted, so an element that held a link row and then
leaves the docs would keep design-signoff grey for ever; withdrawing therefore goes into a packet as one
item the stakeholders sign, and their yes writes yes rows with a decision id ending `:withdrawn`. An
element dropped before any packet needs nothing. After 3 `no` replies on one element (config key
`max_no`, default 3) the skill stops and hands the owner a decision. Why this one: red keeps the failure
visible, and no edit can turn a no into a yes. What the other costs: letting an edit leave the old
yes standing (the page claims a sign-off for text nobody saw); deleting ledger rows (the record stops
being append-only). What this one costs: a `no` row the stakeholders never wrote, labelled by its
owner name and suffix; the page's red chip for a reopen reads like a rejection. Pass/fail: an edit
to a signed element writes a `no` row with owner `reopened` and the dashboard chip reads red; the old yes
does not count toward the new packet; a withdrawn element signed by all required stakeholders reads
green on design-signoff; `design_review.py record` for one element, run after an edit to another signed
element, writes that element's `reopened` row first; `design_check --signoff` may write `reopened` rows (it is not read-only), so a caller expects ledger writes from it; a 4th `no` on one element stops the loop and prints the owner decision; a
"defend" resend leaves the stakeholder's `no` as the latest row until a new verdict lands.

#### E-DDS-19 · Sign-off completes; the page and rows go to the build dashboard when the repo has one
Cites D-PIPE-PHASES, E-DASH-01, E-DASH-02, E-DASH-06. Decision: `design_check --signoff` exits 0 only when
every element in `docs/design/*.md` has, in the review log, a yes from every required stakeholder on
its current block hash; no `open` conflict, no concern neither rolled nor parked, no `Open` decision,
no unwithdrawn element with a reopen row; the source check passes; and, when a ledger exists, every
ledger row id the review log names matches a ledger row of the same element, owner and verdict (exit 1 on a
mismatch). That ends the skill's own work.
Where the repo also holds the build dashboard, `design_check --handoff-dashboard` then requires the lint
to pass, checks that the page holds one marker pair and a data block (the template's), runs
`dashboard.py --repo R --page P` once so the chips fill from the rows already written, runs `--check`,
and prints the one workflow arg line, `build_page = docs/design/build-dashboard.html`, for the owner to
pass. It writes no `dashboard-lint` row (the workflow writes that), no phase row and no status; the
`design-sources` and `design-ready` rows it wrote name stages the phase table does not list, so the
page shows them under "other rows" and colors nothing (open question 6). The ledger's `design-signoff`
phase turns green from the yes rows, as E-DASH-02 reads them. Why this one: the signed pictures arrive
at the dashboard as the dashboard design expects them, and the two designs share no code. What the other
costs: the skill filling the data block (the dashboard's job, and a hand-set status); a second checker for
tags (drift). What this one costs: the dashboard handoff runs after the dashboard script exists.
Pass/fail: with one stakeholder's yes missing `--signoff` exits 1 naming the element; with all yes it
exits 0 in a repo with no ledger and no dashboard script; with the dashboard present
`--handoff-dashboard` exits 0 and the dashboard's `--check` on the page exits 0 afterward; the handoff
leaves the bytes between the markers to `dashboard.py` alone and writes no row of stage `dashboard-lint`;
a page lacking a marker pair exits 1 and the dashboard script is not called; a review log row naming a
ledger row id the ledger lacks, or one with a different verdict, makes `--signoff` exit 1 naming it.

#### E-DDS-20 · The handoff file: what the pipeline's next phase reads
Cites D-DDS-04, D-PIPE-STAGES (row "Agents · Spec": requirements with ids, each reaching an element),
D-PIPE-INVARIANTS (M1). Decision: after sign-off `design_check --handoff` writes
`docs/design/<slug>-design-handoff.json`, version 1, and the Spec phase reads that file and the design
docs, nothing else from this skill. It holds: per element, its id, block hash, the decision ids it
satisfies, the concern ids and person handles it answers, the source ids cited, its draft `Confirms`
handles, and its sign-off state per stakeholder (packet id, verdict, review-log line); the decisions
with their intents' locations; every `parked` concern with a reason hash and the reason's file location (path and entry id); every
conflict with its status, and a reason hash and file location for the owner's reason; the dimension record, or its `waived` line (a reason hash and file location); the page path and its stripped-page
hash; the source index path and hash; the hash of every design doc. It holds ids, handles, hashes, status
words and file locations only, never a register text, a source text or a free-text reason, so a downstream
phase never receives private bytes it was not cleared for. What the Spec phase does with it is
informational; the Spec phase's own design decides, and this design fixes only the inputs: one or
more requirements per element, each carrying `Why:` from the concern ids and `Asked by:` from the
handles; the human-verifiable Pass/fail from the draft `Confirms` line; each parked concern and each
conflict decided against a stakeholder as an assumption or open question of the spec. The Claim phase
then negates the intents (L4), the Test phase writes the tests (L5), Build and the review lenses do the
rest (L6, L6.5). Informational (the Spec phase's own design decides): the manifest hash is an input of the Spec phase's gate row, so an edit to the design
after sign-off makes the Spec phase re-run. Why this one: one pinned file lets the pipeline pick up
the signed design without reading the skill's folders, and the trail from a person's worry to the
spec stays unbroken. What the other costs: the Spec phase reading the register and sources (private text
travels downstream); a prose hand-over (nothing pins it). What this one costs: a manifest format to keep
stable (a version field) and one more file per project. Pass/fail: `--handoff` exits 1 while any
sign-off is missing; the file holds no run of 8 words from any register, source or reason text, and every parked-concern and
conflict entry, and a `waived` line, holds a reason hash and location with no free-text reason field; every element
in the docs appears once in the file, and an element the file names that no doc holds exits 1; changing a
design doc by one byte makes `design_check --handoff --check` exit 1 naming the doc; the file holds no
key named `l4`, `l5`, `test` or `pass_fail` with a value.

## Non-goals
- No change to `ledger.py`, `gate_phase.py`, `dashboard.py`, `pipeline_config.py` or the build dashboard
  design; this skill only writes what they already read.
- No sending: no message, mail or post goes out from the skill; every outward act is the owner's.
- No write to any source system; the skill reads.
- No L4 failure, L5 test, binding Pass/fail, formal predicate or code: the Spec, Claim, Test and Build
  phases own them; the skill stops at a signed design whose elements are L3 intents.
- No dependence on the rest of the pipeline: ledger rows, gate rows and the dashboard handoff happen
  only in a repo that holds those scripts.
- No model ranking of designs and no auto-sign: a stakeholder's yes is a person's, never inferred.
- No pinning of a sign-off to design bytes in the ledger (decision row 6, pending); the skill keeps the
  hash in its own review log and reports a stale yes itself.
- No names of any project, company, account, person, tool or model in the plugin; those live in the
  adopting repo's `.truth/design-docs.toml`.

## Open questions (each with the default this design assumes)
1. **The wire (E-DDS-02):** the pin list guards the record, not the call. Default: the adopting project
   adds a tool-permission rule of its own for read-only; the plugin documents it and builds no hook.
2. **Where answers live (E-DDS-12):** owner answers stay gitignored. Default: yes; a project may commit
   them by config, and the 8-word scan then skips answer files.
3. **Leak scan length (E-DDS-04):** 8 words. Default: 8, a config key may raise it, never lower it below 6.
4. **Copy test length (E-DDS-13):** 12 words. Default: 12.
5. **Grader model (E-DDS-13):** any model on the project's `private_models` list other than the drafter
   (a model off the list never sees private-class input, E-DDS-04 rule b). Default: the second cleared
   model the project's I2 inspection already uses; with none, the owner grades and the round file says
   `owner-graded`.
6. **Gate stages in the phase table:** `design-sources` and `design-ready` color nothing today.
   Default: leave them under "other rows"; a later slice of the build dashboard may add a phase.
7. **Reopen label (E-DDS-18):** a `no` row labelled `reopened` can read as a rejection. Default: keep,
   and the chip's reason line names it, until the ledger gains the baseline table (decision row 6).
8. **Several stakeholders per element (E-DDS-17):** the ledger reads the latest row whoever signed.
   Default: the aggregate write order of E-DDS-17; a ledger change waits for decision row 6.
9. **Round cap (E-DDS-14) and `max_no` (E-DDS-18):** Default: 5 rounds, 3 refusals; both config keys.
10. **Lint before the dashboard script exists (E-DDS-15):** Default: release runs marked "page not
    linted"; only the dashboard handoff refuses.
11. **Transcripts of calls (E-DDS-02):** a recording needs transcribing, and transcribing may leave the
    machine. Default: only text already on the machine is intake; a project's own local transcriber
    may be named as a read tool, never an outside service.
12. **This design's own elements:** the dashboard lint covers every element in the project's own
    `docs/design/*.md`, so the plugin's own design docs also need shapes (E-DDS-01..20 here, and the
    elements of every other design doc in that folder). Default: yes, each needs a shape; tracked with
    the build dashboard design's open question 4.
13. **Folder layout (top table):** Default: as written; a project may rename `docs/design/sources/`
    through config, never the `*.md` element rule.
14. **Where the register lives (E-DDS-05):** values and fears are personal. Default: gitignored text,
    committed index of ids and hashes; a project may commit the text by config.
15. **Dimension trigger (E-DDS-07):** more than 3 independent concerns. Default: 3; a lower number by
    config, never off without a `waived` line (a reason hash and file location).
16. **Conflict reader (E-DDS-10):** which different model lists the conflicts. Default: the same second
    cleared model as the grader of E-DDS-13; with none, the owner reads (`owner-graded`).
17. **Parked concerns have no ledger row (E-DDS-08):** the ledger's signoff table is per element. Default:
    a stakeholder's pinned objection to a parked concern reopens it in the review log only.
18. **Stakeholder elicitation (E-DDS-05):** the skill writes a question draft; sending is the owner's.
    Default: no outward message from the skill, ever.
19. **Handoff manifest carries no words (E-DDS-20):** the Spec phase may need a concern's own words or a
    reason's text. Default: it asks the owner, who may share the text by hand; the manifest stays ids,
    hashes and file locations.
20. **Draft `Confirms` line (E-DDS-09):** Default: optional per element with `none: <reason>`; the
    Spec phase may overrule it when it writes the binding Pass/fail.
21. **Standalone use (E-DDS-01):** without a ledger, sign-off lives in the review log. Default: the log
    is the record, and the ledger rows get written from it when the repo adopts the ledger.
