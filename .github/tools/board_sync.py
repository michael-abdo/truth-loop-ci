#!/usr/bin/env python3
"""Truth-loop board sync. GitHub user project 2 (michael-abdo) = the source of truth for truth-loop v2 work.

Rows with a Key = tracked items (seeded from manifest.json). Rows with no Key = Workflow run rows (legacy writers).

  board_sync.py seed                 add every manifest item whose Key has no row yet (never overwrites)
  board_sync.py show                 tracked rows, phase order
  board_sync.py set KEY [--status S] [--progress P] [--proof T] [--waits T]
                        [--run-id T] [--tests T] [--step S] [--feature T] [--model T] [--title T]
  board_sync.py tick RUN_ID TEXT     append one work report line to ticks.log (a cron-<id> row's heartbeat)
  board_sync.py check [--apply] [--json]
                                     drift report for the driver loop: stale running rows (STUCK), blocked rows whose
                                     waits cleared, roll-ups, dashboard drift, git tip + unmerged branches, next item.
                                     --apply writes only the mechanical fixes (roll-ups, STUCK, blocked→queued).
  board_sync.py --board FILE [--root REPO] set KEY Ring|Targets VALUE | list [--page N] | check
                                     file board mode (C-VTRACE-31..38): a {read_at, items} file stands in for the board.
                                     Ring = text 0..3 ("" unset); Targets = ids or ranges that exist in REPO's files.
                                     Exit 0 clean/stored, 1 findings, 2 refusal (nothing stored). Never touches GitHub.
  board_sync.py --page PAGE [--trace-dir DIR] [--backup-dir BK]
                                     page mode (C-VTRACE-43..47): write the TRACE block of PAGE from DIR/<slug>.json (backup first).
                                     No --trace-dir: PAGE untouched. Exit 0 rendered or skipped, 2 refusal.
  board_sync.py dashboard            rewrite the STATUS block of pipeline-visuals.html from the board (backup first)

Status: queued = nothing blocks it, nobody works on it · running = live job, fresh work evidence · blocked = waits on
a row or a person · STUCK = running row with stale or no work evidence · done = Proof cites a commit or test run.

Job protocol (job-board tools/job-board/job_board.py + TRUTH-TELLING-DESIGN R11, Mike 11-30):
  Run id = wf_<id> (Workflow run) · agent-<agentId> (background Agent) · cron-<jobId> (driver loop). A plan row that
  no job works on leaves Run id blank. Last heartbeat is never typed by hand: check --apply reads it from work evidence
  (agent transcript mtime, Workflow run files, the cron's last ticks.log report line). A bare ping never counts.
  Stale = 30 min for agent/wf (job_board DEFAULT_STALE_MIN), 120 min = 2 hourly ticks for cron (MANAGER-SPEC heartbeat card; Mike 11-30 hourly loop).
  A running row needs Run id, Step and Model; a queued row needs Step (the next truth-loop step it takes).
"""
import argparse
import datetime as dt
import json
import pathlib
import re
import shutil
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

GH = '/opt/homebrew/bin/gh'
PROJECT_ID = 'PVT_kwHOCbAlq84Bs7JV'
HERE = pathlib.Path(__file__).resolve().parent
MANIFEST = HERE / 'manifest.json'
DASH = pathlib.Path('/Volumes/EXTENDED/outputs/truth-loop/pipeline-visuals.html')
REPO = HERE  # GHA copy: the local repo path is scrubbed; file and page modes never call git
BRANCH = 'truth-loop/v2'
STALE_MIN = {'agent': 30, 'wf': 30, 'cron': 120}
TICKS = HERE / 'ticks.log'
PROJECTS = pathlib.Path.home() / '.claude' / 'projects'
RUN_ID_RE = re.compile(r'(?:(wf)_[0-9a-f]{8}-[0-9a-f]{3}|(agent)-([0-9a-f]{12,})|(cron)-([0-9a-f]{8}))')
CHI = ZoneInfo('America/Chicago')
PHASES = ['1-6 core', '7 workflow', '8 thin skills', '9 ship', 'boxes', 'loops', 'rings', 'task']
STATUSES = ['queued', 'running', 'blocked', 'STUCK', 'done']
PROGRESS = ['todo', 'partial', 'done']
STATE_OF = {'done': 'done', 'partial': 'wip', 'todo': 'todo'}
TEXT_FIELDS = {'proof': 'Proof', 'waits': 'Waits on', 'heartbeat': 'Last heartbeat', 'run_id': 'Run id',
               'tests': 'Tests', 'feature': 'Feature', 'model': 'Model', 'key': 'Key'}
SELECT_FIELDS = {'status': 'Status', 'progress': 'Progress', 'phase': 'Phase', 'step': 'Step'}
BLOCK_START = '/* ==================  STATUS — edit only this block'
BLOCK_END = '/* ======================  end of STATUS block'


# ---------- GitHub GraphQL ----------
_GH_ENV = None


def gh_env():
    """Read the gh token once per run and pass it as GH_TOKEN, so a slow keyring read under load
    never drops a later call to unauthenticated (seen 11-30: HTTP 403 'unauthenticated' rate limit).
    The token stays in this process's env only: never printed, logged or written."""
    global _GH_ENV
    if _GH_ENV is None:
        import os
        env = dict(os.environ)
        if not env.get('GH_TOKEN'):
            try:
                t = subprocess.run([GH, 'auth', 'token', '-h', 'github.com'], capture_output=True, text=True, timeout=60)
                if t.returncode == 0 and t.stdout.strip():
                    env['GH_TOKEN'] = t.stdout.strip()
            except subprocess.TimeoutExpired:
                pass
        _GH_ENV = env
    return _GH_ENV


def gql(query, retry=True):
    """retry=False for non-idempotent calls (draft adds): a 5xx may still have created the rows."""
    for attempt in range(5):
        try:
            r = subprocess.run([GH, 'api', 'graphql', '-f', f'query={query}'], capture_output=True, text=True,
                               env=gh_env(), timeout=90)
        except subprocess.TimeoutExpired:
            if attempt < 4 and retry:
                time.sleep(5)
                continue
            raise SystemExit('gh graphql failed: timed out after 90 s')
        out = (r.stdout or '') + (r.stderr or '')
        if r.returncode == 0:
            d = json.loads(r.stdout)
            if not d.get('errors'):
                return d['data']
        if attempt < 4 and re.search(r'secondary rate limit|abuse', out, re.I):
            time.sleep(60)
            continue
        if attempt < 4 and retry and re.search(r'HTTP 5\d\d|Bad Gateway|timed? ?out|EOF|internet connection', out, re.I):
            time.sleep(5 * (attempt + 1))
            continue
        raise SystemExit(f'gh graphql failed: {out.strip()[:600]}')


def s(v):  # GraphQL string literal
    return json.dumps(str(v))


def fields():
    q = ('query{node(id:%s){... on ProjectV2{fields(first:50){nodes{'
         '... on ProjectV2Field{id name dataType} '
         '... on ProjectV2SingleSelectField{id name dataType options{id name}}}}}}}' % s(PROJECT_ID))
    out = {}
    for f in gql(q)['node']['fields']['nodes']:
        if f:
            out[f['name']] = {'id': f['id'], 'options': {o['name']: o['id'] for o in f.get('options', [])}}
    return out


FV_Q = ('fieldValues(first:30){nodes{__typename '
        '... on ProjectV2ItemFieldTextValue{text field{... on ProjectV2FieldCommon{name}}} '
        '... on ProjectV2ItemFieldSingleSelectValue{name field{... on ProjectV2FieldCommon{name}}}}}')


def field_values(n):
    v = {}
    for fv in n['fieldValues']['nodes']:
        if fv and fv.get('field'):
            v[fv['field']['name']] = fv.get('text') if 'text' in fv else fv.get('name')
    return v


def item_values(iid):
    """One item's field values by node id: the set read-back, without paging all rows (SHRINK 11-30)."""
    return field_values(gql('query{node(id:%s){... on ProjectV2Item{%s}}}' % (s(iid), FV_Q))['node'])


def items():
    rows, after = [], None
    while True:
        a = f', after:{s(after)}' if after else ''
        q = ('query{node(id:%s){... on ProjectV2{items(first:100%s){pageInfo{hasNextPage endCursor} nodes{id isArchived '
             'content{__typename ... on DraftIssue{id title} ... on Issue{title url} ... on PullRequest{title url}} '
             'fieldValues(first:30){nodes{__typename '
             '... on ProjectV2ItemFieldTextValue{text field{... on ProjectV2FieldCommon{name}}} '
             '... on ProjectV2ItemFieldSingleSelectValue{name field{... on ProjectV2FieldCommon{name}}}}}}}}}}'
             % (s(PROJECT_ID), a))
        page = gql(q)['node']['items']
        for n in page['nodes']:
            if n['isArchived']:
                continue
            v = field_values(n)
            c = n.get('content') or {}
            rows.append({'id': n['id'], 'draft_id': c.get('id') if c.get('__typename') == 'DraftIssue' else None,
                         'title': c.get('title') or v.get('Title') or '', 'v': v})
        if not page['pageInfo']['hasNextPage']:
            return rows
        after = page['pageInfo']['endCursor']


def run_mutations(muts, chunk=25, retry=True):
    done = []
    for i in range(0, len(muts), chunk):
        part = muts[i:i + chunk]
        body = ' '.join(f'm{j}: {m}' for j, m in enumerate(part))
        d = gql('mutation{' + body + '}', retry=retry)
        done.append(d)
        if i + chunk < len(muts):
            time.sleep(2)
    return done


def set_mut(item_id, fdefs, name, value):
    f = fdefs[name]
    if value in (None, ''):
        return 'clearProjectV2ItemFieldValue(input:{projectId:%s,itemId:%s,fieldId:%s}){clientMutationId}' % (
            s(PROJECT_ID), s(item_id), s(f['id']))
    if f['options']:
        if value not in f['options']:
            raise SystemExit(f'{name}: no option {value!r}; options: {list(f["options"])}')
        val = '{singleSelectOptionId:%s}' % s(f['options'][value])
    else:
        val = '{text:%s}' % s(value)
    return 'updateProjectV2ItemFieldValue(input:{projectId:%s,itemId:%s,fieldId:%s,value:%s}){clientMutationId}' % (
        s(PROJECT_ID), s(item_id), s(f['id']), val)


# ---------- helpers ----------
def now_str():
    return dt.datetime.now(CHI).strftime('%Y-%m-%d %H:%M %Z')


def fmt_epoch(e):
    return dt.datetime.fromtimestamp(e, CHI).strftime('%Y-%m-%d %H:%M %Z')


def run_kind(run_id):
    m = RUN_ID_RE.fullmatch((run_id or '').strip())
    if not m:
        return None
    return m.group(1) or m.group(2) or m.group(4)


def evidence(run_id):
    """(epoch of the newest work output, model or '') for a job, or None when nothing on disk proves work."""
    run_id = (run_id or '').strip()
    kind = run_kind(run_id)
    if kind == 'agent':
        aid = run_id.split('-', 1)[1]
        hits = list(PROJECTS.glob(f'*/*/subagents/agent-{aid}.jsonl'))
        if not hits:
            return None
        f = max(hits, key=lambda x: x.stat().st_mtime)
        model = ''
        try:
            model = json.loads(f.with_suffix('.meta.json').read_text()).get('model', '') or ''
        except (OSError, ValueError):
            pass
        return f.stat().st_mtime, model
    if kind == 'wf':
        files = [x for d in PROJECTS.glob(f'*/*/workflows/{run_id}*') for x in ([d] + (list(d.rglob('*')) if d.is_dir() else []))]
        files = [x for x in files if x.is_file()]
        if not files:
            return None
        newest = max(files, key=lambda x: x.stat().st_mtime)
        model = ''
        metas = sorted((x for x in files if x.name.endswith('.meta.json')), key=lambda x: x.stat().st_mtime)
        if metas:
            try:
                model = json.loads(metas[-1].read_text()).get('model', '') or ''
            except (OSError, ValueError):
                pass
        return newest.stat().st_mtime, model
    if kind == 'cron':
        try:
            lines = [ln for ln in TICKS.read_text().splitlines() if f' {run_id} ' in ln]
        except OSError:
            return None
        if not lines:
            return None
        t = dt.datetime.strptime(lines[-1][:16], '%Y-%m-%d %H:%M').replace(tzinfo=CHI)
        return t.timestamp(), ''
    return None


def age_h(hb):
    m = re.match(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2})', hb or '')
    if not m:
        return None
    t = dt.datetime.strptime(m.group(1), '%Y-%m-%d %H:%M').replace(tzinfo=CHI)
    return (dt.datetime.now(CHI) - t).total_seconds() / 3600


def manifest():
    return json.loads(MANIFEST.read_text())['items']


def tracked(rows):
    out = {}
    for r in rows:
        k = r['v'].get('Key')
        if k:
            if k in out:
                print(f'WARN duplicate Key {k}', file=sys.stderr)
            out[k] = r
    return out


def waits_split(text, keys):
    toks = [t.strip() for t in (text or '').split(',') if t.strip()]
    return [t for t in toks if t in keys], [t for t in toks if t not in keys]


def values_for(it):
    vals = {}
    for k, name in SELECT_FIELDS.items():
        if it.get(k):
            vals[name] = it[k]
    for k, name in TEXT_FIELDS.items():
        if it.get(k):
            if k == 'heartbeat':
                continue  # heartbeat comes from work evidence only (R11)
            vals[name] = it[k]
    vals['Key'] = it['key']
    return vals


# ---------- commands ----------
def cmd_seed(_a):
    """Resumable: a manifest item with no Key row first adopts a Key-less row with its exact title
    (left by an add whose field writes never ran), else gets a new draft. Fields go on right after each chunk."""
    fdefs = fields()
    rows = items()
    have = tracked(rows)
    orphans = {}
    for r in rows:
        if not r['v'].get('Key') and r['draft_id']:
            orphans.setdefault(r['title'], r['id'])
    new = [it for it in manifest() if it['key'] not in have]
    if not new:
        print('seed: nothing to add; every manifest key already has a row')
        return
    adopted = added = writes = 0
    for c in range(0, len(new), 10):
        part = new[c:c + 10]
        for it in part:  # roll-ups get their state from check --apply
            if it.get('rollup'):
                it.setdefault('status', 'blocked')
                it.setdefault('progress', 'todo')
        ids, to_add = {}, []
        for it in part:
            if it['title'] in orphans:
                ids[it['key']] = orphans.pop(it['title'])
                adopted += 1
            else:
                to_add.append(it)
        if to_add:
            adds = ['addProjectV2DraftIssue(input:{projectId:%s,title:%s,body:%s}){projectItem{id}}' % (
                s(PROJECT_ID), s(it['title']), s('truth-loop v2 tracked item; key=' + it['key'] + '. State lives in the fields.'))
                for it in to_add]
            d = run_mutations(adds, chunk=10, retry=False)[0]
            for j, it in enumerate(to_add):
                ids[it['key']] = d[f'm{j}']['projectItem']['id']
            added += len(to_add)
        muts = [set_mut(ids[it['key']], fdefs, name, val) for it in part for name, val in values_for(it).items()]
        run_mutations(muts)
        writes += len(muts)
        print(f'seed: chunk {c // 10 + 1}: {len(part)} rows keyed', flush=True)
    print(f'seed: {added} added, {adopted} adopted, {writes} field writes')


def cmd_show(_a):
    rows = tracked(items())
    order = {k: i for i, k in enumerate(it['key'] for it in manifest())}
    lines = sorted(rows.items(), key=lambda kv: (PHASES.index(kv[1]['v'].get('Phase', 'task'))
                                                 if kv[1]['v'].get('Phase') in PHASES else 99, order.get(kv[0], 999)))
    print(f'{"key":24} {"phase":13} {"status":8} {"prog":8} {"hb age":7} waits / proof')
    for k, r in lines:
        v = r['v']
        a = age_h(v.get('Last heartbeat'))
        print(f'{k:24} {v.get("Phase",""):13} {v.get("Status",""):8} {v.get("Progress",""):8} '
              f'{"" if a is None else f"{a:5.1f}h":7} {v.get("Waits on","") or v.get("Proof","")}'[:200])
    print(f'{len(rows)} tracked rows')


def cmd_set(a):
    fdefs = fields()
    rows = tracked(items())
    r = rows.get(a.key)
    upd = {}
    if a.run_id and run_kind(a.run_id) is None:
        raise SystemExit(f'Run id {a.run_id!r}: use wf_<id>, agent-<agentId> or cron-<jobId> (or "" for none)')
    for k in list(SELECT_FIELDS) + list(TEXT_FIELDS):
        val = getattr(a, k, None)
        if val is not None and k not in ('key', 'heartbeat'):
            name = SELECT_FIELDS.get(k) or TEXT_FIELDS[k]
            upd[name] = val
    muts = []
    if r is None:
        if not (a.title and a.phase):
            raise SystemExit(f'no row with Key {a.key}; pass --title and --phase to add one')
        d = gql('mutation{m0: addProjectV2DraftIssue(input:{projectId:%s,title:%s,body:%s}){projectItem{id}}}' % (
            s(PROJECT_ID), s(a.title), s('truth-loop v2 tracked item; key=' + a.key)))
        iid = d['m0']['projectItem']['id']
        upd['Key'] = a.key
        man = json.loads(MANIFEST.read_text())
        if all(it['key'] != a.key for it in man['items']):
            man['items'].append({'key': a.key, 'phase': a.phase, 'title': a.title})
            MANIFEST.write_text(json.dumps(man, indent=2, ensure_ascii=False) + '\n')
    else:
        iid = r['id']
        if a.title and r['draft_id']:
            muts.append('updateProjectV2DraftIssue(input:{draftIssueId:%s,title:%s}){draftIssue{id}}' % (
                s(r['draft_id']), s(a.title)))
    for name, val in upd.items():
        muts.append(set_mut(iid, fdefs, name, val))
    if muts:
        run_mutations(muts)
    v = item_values(iid)
    print(a.key, '->', {k: v.get(k) for k in ['Status', 'Step', 'Progress', 'Waits on', 'Last heartbeat', 'Proof', 'Run id', 'Model'] if v.get(k)})


def git(*args):
    r = subprocess.run(['git', '-C', str(REPO), *args], capture_output=True, text=True)
    return r.stdout.strip()


def analyse(rows_all):
    rows = tracked(rows_all)
    man = {it['key']: it for it in manifest()}
    keys = set(rows)
    prog = {k: r['v'].get('Progress') for k, r in rows.items()}
    fixes, notes = [], []
    for k, r in rows.items():
        v = r['v']
        st, pg = v.get('Status'), v.get('Progress')
        dep, ext = waits_split(v.get('Waits on'), keys)
        if man.get(k, {}).get('rollup'):
            states = [prog.get(d) for d in dep]
            # partial only when a member sits partial (ring3 = formulas done + demo/sign-off untouched stays todo)
            want_p = 'done' if states and all(x == 'done' for x in states) else (
                'partial' if any(x == 'partial' for x in states) else 'todo')
            want_s = 'done' if want_p == 'done' else ('running' if any(rows[d]['v'].get('Status') == 'running' for d in dep) else 'blocked')
            if (st, pg) != (want_s, want_p):
                fixes.append((k, {'Status': want_s, 'Progress': want_p}, f'roll-up of {", ".join(dep)}'))
            continue
        rid = (v.get('Run id') or '').strip()
        kind = run_kind(rid)
        if rid and kind is None:
            notes.append(f'PROTOCOL {k}: Run id {rid!r} not wf_<id> / agent-<id> / cron-<id>')
        if st in ('running', 'queued') and not v.get('Step'):
            notes.append(f'PROTOCOL {k}: {st} with no Step')
        if st in ('running', 'STUCK'):
            ev = evidence(rid) if kind else None
            upd = {}
            if ev is None:
                if st == 'running':
                    upd['Status'] = 'STUCK'
                why = 'no Run id' if not rid else ('Run id form' if kind is None else f'no work evidence on disk for {rid}')
            else:
                t, model = ev
                hb = fmt_epoch(t)
                if v.get('Last heartbeat') != hb:
                    upd['Last heartbeat'] = hb
                if model and v.get('Model') != model:
                    upd['Model'] = model
                mins = (time.time() - t) / 60
                lim = STALE_MIN[kind]
                if mins > lim and st == 'running':
                    upd['Status'] = 'STUCK'
                elif mins <= lim and st == 'STUCK':
                    upd['Status'] = 'running'
                why = f'{rid}: last work {mins:.0f} min ago (limit {lim})'
            if not (v.get('Model') or (ev and ev[1])):
                notes.append(f'PROTOCOL {k}: {st} with no Model')
            if upd:
                fixes.append((k, upd, why))
        if st == 'blocked':
            open_dep = [d for d in dep if prog.get(d) != 'done']
            if not open_dep and not ext:
                fixes.append((k, {'Status': 'queued'}, f'waits cleared ({", ".join(dep) or "none"})'))
            elif not open_dep and ext:
                notes.append(f'{k}: rows done; still waits on {"; ".join(ext)}')
        if st == 'queued':
            open_dep = [d for d in dep if prog.get(d) != 'done']
            if open_dep or ext:
                fixes.append((k, {'Status': 'blocked'}, f'queued but waits on {", ".join(open_dep + ext)}'))
        if st == 'done' and pg != 'done':
            notes.append(f'{k}: Status done but Progress {pg}')
        if pg == 'done' and st != 'done':
            notes.append(f'{k}: Progress done but Status {st}')
        if st == 'done' and not v.get('Proof'):
            notes.append(f'{k}: done with no Proof')
    legacy = []
    for r in rows_all:
        v = r['v']
        if not v.get('Key') and v.get('Status') and v.get('Status') != 'done':
            a = age_h(v.get('Last heartbeat'))
            legacy.append({'title': r['title'][:70], 'status': v.get('Status'), 'feature': v.get('Feature'),
                           'age_h': None if a is None else round(a, 1),
                           'stale': a is None or a > STALE_MIN['agent'] / 60})
    ready = [k for k in (it['key'] for it in manifest()) if k in rows and rows[k]['v'].get('Status') == 'queued'
             and not man.get(k, {}).get('rollup')]
    running = [k for k, r in rows.items() if r['v'].get('Status') == 'running' and not man.get(k, {}).get('rollup')]
    return rows, fixes, notes, legacy, ready, running


def dash_read():
    text = DASH.read_text()
    i, j = text.find(BLOCK_START), text.find(BLOCK_END)
    if i < 0 or j < 0:
        raise SystemExit('STATUS block markers not found in ' + str(DASH))
    return text, i, j


def dash_drift(rows):
    _t, i, j = dash_read()
    block = _t[i:j]
    out = []
    for it in manifest():
        k, d = it['key'], it.get('dash') or {}
        if k not in rows or not d:
            continue
        want = STATE_OF.get(rows[k]['v'].get('Progress'))
        if 'status' in d:
            m = re.search(r"\b%s:'(done|wip|todo)'" % re.escape(d['status']), block)
        else:
            m = re.search(r"\['%s','(done|wip|todo)'\]" % re.escape(d['steps']), block)
        have = m.group(1) if m else None
        if have != want:
            out.append(f'{k}: dashboard {have} vs board {want}')
    return out


def cmd_check(a):
    rows_all = items()
    rows, fixes, notes, legacy, ready, running = analyse(rows_all)
    tip = git('log', '-1', '--format=%h %ad %s', '--date=format:%m-%d', BRANCH)[:110]
    since = (dt.date.today() - dt.timedelta(days=3)).isoformat()  # older truth/* sub-branches = merged by squash
    unmerged = [ln for ln in git('for-each-ref', '--no-merged', BRANCH, '--sort=-committerdate',
                                 '--format=%(refname:short) %(objectname:short) %(committerdate:short)',
                                 'refs/heads/truth', 'refs/heads/build').splitlines() if ln.split()[-1] >= since]
    # folded = every commit already in BRANCH as a same-patch commit (git cherry '-'), e.g. a cherry-pick
    unmerged = [ln for ln in unmerged
                if any(c.startswith('+') for c in git('cherry', BRANCH, ln.split()[0]).splitlines())]
    if a.apply and fixes:
        fdefs = fields()
        muts = [set_mut(rows[k]['id'], fdefs, n, val) for k, f, _w in fixes for n, val in f.items()]
        run_mutations(muts)
        rows = tracked(items())  # drift + counts from the board as it stands after the fixes
    drift = dash_drift(rows)
    counts = {}
    for r in rows.values():
        counts[r['v'].get('Status')] = counts.get(r['v'].get('Status'), 0) + 1
    rep = {'asof': now_str(), 'tip': tip, 'counts': counts, 'running': running, 'ready': ready,
           'fixes': [{'key': k, 'set': f, 'why': w} for k, f, w in fixes], 'notes': notes,
           'legacy_open': legacy, 'unmerged_7d': unmerged, 'dashboard_drift': drift}
    if a.apply and fixes:
        rep['applied'] = sum(len(f) for _k, f, _w in fixes)
    if a.json:
        print(json.dumps(rep, indent=1, ensure_ascii=False))
        return
    print(f'board check {rep["asof"]} · tip {tip}')
    print('counts: ' + ', '.join(f'{k} {v}' for k, v in sorted(counts.items(), key=lambda kv: STATUSES.index(kv[0]) if kv[0] in STATUSES else 9)))
    print('running: ' + (', '.join(running) or 'none'))
    print('ready (queued, waits clear): ' + (', '.join(ready) or 'none'))
    for k, f, w in fixes:
        print(f'FIX {k}: {f} ({w}){" [applied]" if a.apply else ""}')
    for n in notes:
        print('NOTE ' + n)
    for l in legacy:
        print(f'RUN-ROW {l["status"]} {l["feature"]} age {l["age_h"]}h{" STALE" if l["stale"] else ""}: {l["title"]}')
    for u in unmerged:
        print('UNMERGED ' + u)
    for d in drift:
        print('DASH-DRIFT ' + d)
    if not (fixes or notes or legacy or drift):
        print('no drift')


def cmd_tick(a):
    if run_kind(a.run_id) != 'cron':
        raise SystemExit('tick takes a cron-<jobId> Run id')
    text = ' '.join(a.text.split())[:300]
    if not text:
        raise SystemExit('tick needs the report text (counts + lever)')
    with TICKS.open('a') as fh:
        fh.write(f'{now_str()} {a.run_id} {text}\n')
    print(f'tick logged: {now_str()} {a.run_id}')


def cmd_dashboard(_a):
    rows = tracked(items())
    text, i, j = dash_read()
    block = text[i:j]
    new = re.sub(r"asOf:'[^']*'", "asOf:'%s'" % dt.datetime.now(CHI).date().isoformat(), block, count=1)
    changed = []
    for it in manifest():
        k, d = it['key'], it.get('dash') or {}
        if k not in rows or not d:
            continue
        v = rows[k]['v']
        want = STATE_OF.get(v.get('Progress'))
        if want is None:
            raise SystemExit(f'{k}: Progress {v.get("Progress")!r} has no dashboard state')
        if 'status' in d:
            key = re.escape(d['status'])
            line_re = re.compile(r"^(\s*%s:')(done|wip|todo)(',\s*)//.*$" % key, re.M)
            note = (v.get('Proof') or v.get('Waits on') or '').replace('\n', ' ')
            label = it['title'].split('·', 1)[-1].strip()
            comment = f'// {label}' + (f' · {note}' if note else '') + ' [board]'
            if line_re.search(new):
                new = line_re.sub(lambda m: m.group(1) + want + m.group(3) + comment[:150], new, count=1)
            else:
                new, n = re.subn(r"(\b%s:')(done|wip|todo)(')" % key, r'\g<1>' + want + r'\g<3>', new, count=1)
                if n != 1:
                    raise SystemExit(f'{k}: key {d["status"]} not found in STATUS block')
        else:
            new, n = re.subn(r"(\['%s',')(done|wip|todo)('\])" % re.escape(d['steps']), r'\g<1>' + want + r'\g<3>', new, count=1)
            if n != 1:
                raise SystemExit(f'{k}: STEPS item {d["steps"]!r} not found')
        changed.append(k)
    if new == block:
        print('dashboard: already matches the board')
        return
    bak = DASH.with_name(DASH.name + '.bak-' + dt.datetime.now(CHI).strftime('%m%d-%H%M'))
    shutil.copy2(DASH, bak)
    out = text[:i] + new + text[j:]
    assert out[:i] == text[:i] and out[i + len(new):] == text[j:], 'edit escaped the STATUS block'
    DASH.write_text(out)
    left = dash_drift(rows)
    if left:
        raise SystemExit('dashboard still drifts after write: ' + '; '.join(left))
    print(f'dashboard: STATUS block rewritten from {len(changed)} board rows, 0 drift; backup {bak.name}')


# ---------- file board mode (V-trace C-VTRACE-31..38; open question 11: exit 0 clean, 1 findings, 2 refusal) ----------
ID_RE = r'[ERC]-[A-Z0-9]+-[0-9]{2,}'
ITEM_RE = r'%s(?:\.\.%s)?' % (ID_RE, ID_RE)
TARGETS_RE = re.compile(r'%s(?:, ?%s)*' % (ITEM_RE, ITEM_RE))
HEADER_RE = re.compile(r'^#### (%s) · ' % ID_RE, re.M)
FILE_RINGS = ('0', '1', '2', '3')
PAGE_SIZE = 100


class Refusal(Exception):
    pass


def fb_load(path):
    try:
        obj = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise Refusal('board file is unreadable or not json')
    if not isinstance(obj, dict) or not isinstance(obj.get('items'), list):
        raise Refusal('board file is not a {read_at, items} object')
    return obj


def fb_save(path, obj):
    p = pathlib.Path(path)
    tmp = p.with_name(p.name + '.tmp')
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8')
    tmp.replace(p)


def fb_row(obj, key):
    for r in obj['items']:
        if isinstance(r, dict) and r.get('Key') == key:
            return r
    raise Refusal('no row with Key %s' % key)


def fb_text(v):
    return v if isinstance(v, str) else ('' if v is None else str(v))


def fb_ids(root, feature):
    """Ids the repo defines, by kind: C in the claims file, R in the spec, E in the design (header lines `#### ID · title`)."""
    root = pathlib.Path(root)
    if feature:
        files = [root / 'docs/specs' / f'{feature}-claims.md', root / 'docs/specs' / f'{feature}-spec.md',
                 root / 'docs/design' / f'{feature}-design.md']
    else:
        files = (sorted((root / 'docs/specs').glob('*-claims.md')) + sorted((root / 'docs/specs').glob('*-spec.md'))
                 + sorted((root / 'docs/design').glob('*-design.md')))
    out = {'C': set(), 'R': set(), 'E': set()}
    for f in files:
        try:
            text = f.read_text(encoding='utf-8')
        except OSError:
            continue
        for m in HEADER_RE.finditer(text):
            out[m.group(1)[0]].add(m.group(1))
    return out


def fb_parse_targets(text):
    """-> (kinds, ids to find) or raises Refusal on grammar faults. Ranges check both ends; ends/singles must exist."""
    if not TARGETS_RE.fullmatch(text):
        raise Refusal('Targets text breaks the grammar (items = id or id..id, joined by a comma and at most one space)')
    kinds, need = set(), []
    for item in re.split(r', ?', text):
        ends = item.split('..')
        if len(ends) == 2:
            a, b = ends
            pa, pb = a.rsplit('-', 1), b.rsplit('-', 1)
            if a[0] != b[0]:
                raise Refusal('range %s spans two kinds' % item)
            if pa[0] != pb[0]:
                raise Refusal('range %s spans two areas' % item)
            if int(pa[1]) > int(pb[1]):
                raise Refusal('range %s is reversed' % item)
        kinds.add(item[0])
        need.extend(ends)
    return kinds, need


def fb_want_rings(kinds):
    return {'0'} if 'C' in kinds else ({'1'} if 'R' in kinds else {'2', '3'})


def fb_kinds_lenient(text):
    return {t.strip()[:1] for t in text.split(',') if t.strip()[:1] in ('C', 'R', 'E')}


def fb_set(a, obj):
    row = fb_row(obj, a.key)
    if a.field == 'Ring':
        if a.value not in FILE_RINGS:
            raise Refusal('Ring takes exactly 0, 1, 2 or 3')
        kinds = fb_kinds_lenient(fb_text(row.get('Targets')))
        if kinds and a.value not in fb_want_rings(kinds):
            raise Refusal('ring mismatch: Ring %s does not fit the Targets of %s' % (a.value, a.key))
        row['Ring'] = a.value
    elif a.field == 'Targets':
        if a.value != '':
            kinds, need = fb_parse_targets(a.value)
            have = fb_ids(a.root, fb_text(row.get('Feature')))
            missing = [i for i in need if i not in have[i[0]]]
            if missing:
                raise Refusal('\n'.join('target not found %s' % i for i in missing))
            if fb_text(row.get('Ring')) not in fb_want_rings(kinds):
                raise Refusal('ring mismatch: Ring %r does not fit these Targets of %s' % (fb_text(row.get('Ring')), a.key))
        row['Targets'] = a.value
    else:
        raise Refusal('file board mode sets Ring or Targets only, not %r' % a.field)
    fb_save(a.board, obj)
    print(f'{a.key} {a.field} stored')
    return 0


def fb_list(a, obj):
    page = a.page or 1
    rows = []
    for r in obj['items']:
        if isinstance(r, dict):
            r = dict(r)
            r['Ring'] = fb_text(r.get('Ring'))
            r['Targets'] = fb_text(r.get('Targets'))
        rows.append(r)
    chunk = rows[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    print(json.dumps({'read_at': obj.get('read_at'), 'items': chunk,
                      'next_page': page + 1 if page * PAGE_SIZE < len(rows) else None}, sort_keys=True))
    return 0


def fb_check(a, obj):
    found = 0
    cache = {}
    for r in obj['items']:
        if not isinstance(r, dict) or not fb_text(r.get('Targets')):
            continue
        try:
            kinds, need = fb_parse_targets(r['Targets'])
        except Refusal as e:
            print(f'NOTE {r.get("Key")}: {e}')
            found += 1
            continue
        feat = fb_text(r.get('Feature'))
        if feat not in cache:
            cache[feat] = fb_ids(a.root, feat)
        for i in need:
            if i not in cache[feat][i[0]]:
                print(f'NOTE {r.get("Key")}: target not found {i}')
                found += 1
        if fb_text(r.get('Ring')) not in fb_want_rings(kinds):
            print(f'NOTE {r.get("Key")}: ring mismatch')
            found += 1
    if not found:
        print('no drift')
    return 1 if found else 0


def file_main(argv):
    p = argparse.ArgumentParser(prog='board_sync.py')
    p.add_argument('--board', required=True)
    p.add_argument('--root', default='.')
    sub = p.add_subparsers(dest='cmd', required=True)
    st = sub.add_parser('set')
    st.add_argument('key')
    st.add_argument('field')
    st.add_argument('value')
    ls = sub.add_parser('list')
    ls.add_argument('--page', type=int)
    sub.add_parser('check')
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        obj = fb_load(a.board)
        if a.cmd == 'list' and a.page is not None and a.page < 1:
            raise Refusal('page starts at 1')
        return {'set': fb_set, 'list': fb_list, 'check': fb_check}[a.cmd](a, obj)
    except Refusal as e:
        print('refused: ' + str(e), file=sys.stderr)
        return 2


# ---------- page mode: the TRACE block (V-trace C-VTRACE-43..47; open question 13: this tool writes TRACE beside STATUS) ----------
# Call: board_sync.py --page PAGE [--trace-dir DIR] [--backup-dir BK]   (exit 0 rendered or skipped, 2 refusal)
TRACE_BEGIN = '<!-- TRACE:BEGIN -->'
TRACE_END = '<!-- TRACE:END -->'
TRACE_SKIP = 'trace: skipped (no trace data)'
CHIP_WORDS = ('pass', 'fail', 'stale', 'none')
TRACE_CSS = (
    '.trace-block .chip{display:inline-block;margin:1px;padding:0 6px;border-radius:8px;font-size:11px}'
    '.trace-block .chip-pass{background:#2e7d32;color:#fff}.trace-block .chip-fail{background:#c62828;color:#fff}'
    '.trace-block .chip-stale{background:#ef6c00;color:#fff}.trace-block .chip-none{background:#9e9e9e;color:#fff}'
    '.trace-block .slot-hole{display:inline-block;margin:1px;padding:0 6px;border:1px dashed #c62828;font-size:11px}')


def pg_esc(v):
    return (v if isinstance(v, str) else ('' if v is None else str(v))).replace('&', '&amp;').replace('<', '&lt;') \
        .replace('>', '&gt;').replace('"', '&quot;')


def pg_json(doc):
    """One feature's JSON, safe inside a script element and never holding marker text (< > & escaped)."""
    return json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=True).replace('&', '\\u0026').replace('<', '\\u003c') \
        .replace('>', '\\u003e')


def pg_load(trace_dir):
    d = pathlib.Path(trace_dir)
    if not d.is_dir():
        raise Refusal('trace folder is missing: ' + str(trace_dir))
    docs = {}
    for f in sorted(d.glob('*.json')):
        try:
            doc = json.loads(f.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise Refusal('trace file is unreadable or not json: ' + f.name)
        if not isinstance(doc, dict) or not isinstance(doc.get('slug'), str) or not doc['slug'] \
                or not isinstance(doc.get('rings', []), list) or not isinstance(doc.get('strip', []), list):
            raise Refusal('trace file has no slug or a bad rings/strip part: ' + f.name)
        if doc['slug'] in docs:
            raise Refusal('two trace files hold the slug ' + doc['slug'])
        for r in doc.get('rings', []):
            if not isinstance(r, dict) or not isinstance(r.get('ids', []), list):
                raise Refusal('trace file has a bad ring: ' + f.name)
            for i in r.get('ids', []):
                if not isinstance(i, dict) or i.get('result') not in CHIP_WORDS:
                    raise Refusal('trace file has an id with a result outside pass, fail, stale, none: ' + f.name)
        docs[doc['slug']] = doc
    return [docs[k] for k in sorted(docs)]


def pg_ring(r):
    ids = r.get('ids') or []
    n = len(ids)
    k = sum(1 for i in ids if i.get('result') == 'pass')
    out = ['<div data-trace-ring="%s"><span class="ring-count">%d/%d</span> ' % (pg_esc(r.get('ring')), k, n)]
    if r.get('gap'):
        out.append('<span class="slot-hole">%s</span> ' % pg_esc(r['gap']))
    for i in ids:
        out.append('<span class="chip chip-%s" title="%s">%s</span>' % (i['result'], pg_esc(i.get('id')), i['result']))
    out.append('</div>')
    return ''.join(out)


def pg_row(doc):
    slug = pg_esc(doc['slug'])
    out = ['<div class="trace-row" data-trace-row="%s"><strong>%s</strong> ' % (slug, slug)]
    br = doc.get('board_read_at')
    out.append('<span data-trace-board-read>%s</span>' % (('board read at ' + pg_esc(br)) if br else 'board read time unknown'))
    for r in doc.get('rings', []):
        out.append(pg_ring(r))
    strip = doc.get('strip') or []
    if strip:
        out.append('<ul data-trace-stuck>%s</ul>' % ''.join(
            '<li data-trace-stuck-item data-kind="%s">%s</li>' % (pg_esc(s.get('kind')), pg_esc(s.get('label'))) for s in strip))
    out.append('<p data-trace-gaps>%s</p></div>' % pg_esc(doc.get('gap_line')))
    return ''.join(out)


def pg_drill(doc):
    out = ['<details class="trace-drill" data-trace-drill="%s"><summary>%s</summary>' % (pg_esc(doc['slug']), pg_esc(doc['slug']))]
    for r in doc.get('rings', []):
        for i in r.get('ids') or []:
            out.append('<div data-trace-id="%s"><b data-trace-title>%s</b> <span>%s</span>' % (
                pg_esc(i.get('id')), pg_esc(i.get('title')), pg_esc(i.get('result'))))
            for p in i.get('parents') or []:
                out.append(' <i data-trace-parent>%s</i>' % pg_esc(p))
            for c in i.get('children') or []:
                out.append(' <i data-trace-child>%s</i>' % pg_esc(c))
            hist = sorted(enumerate(i.get('history') or []), key=lambda t: (-(t[1].get('position') or 0), -t[0]))
            for _n, h in hist:
                out.append(' <i data-trace-history>%s #%s %s</i>' % (pg_esc(h.get('result')), pg_esc(h.get('position')), pg_esc(h.get('at'))))
            for t in i.get('tasks') or []:
                out.append(' <i data-trace-task>%s %s %s</i>' % (pg_esc(t.get('Key')), pg_esc(t.get('Step')), pg_esc(t.get('Status'))))
            for g in i.get('gaps') or []:
                out.append(' <i data-trace-gap>%s</i>' % pg_esc(g))
            out.append('</div>')
    out.append('</details>')
    return ''.join(out)


def pg_block(docs):
    out = ['<div class="trace-block"><style>%s</style>' % TRACE_CSS]
    if not docs:
        out.append('<p>no features</p>')
    for d in docs:
        out.append(pg_row(d))
    for d in docs:
        out.append(pg_drill(d))
        out.append('<script type="application/json" data-trace-json="%s">%s</script>' % (pg_esc(d['slug']), pg_json(d)))
    out.append('</div>')
    return '\n'.join(out)


def pg_render(a):
    page = pathlib.Path(a.page)
    try:
        text = page.read_bytes().decode('utf-8')
    except (OSError, ValueError):
        raise Refusal('page is unreadable: ' + a.page)
    if text.count(TRACE_BEGIN) != 1 or text.count(TRACE_END) != 1:
        raise Refusal('the page needs exactly one TRACE start marker and one end marker')
    i, j = text.index(TRACE_BEGIN) + len(TRACE_BEGIN), text.index(TRACE_END)
    if i > j:
        raise Refusal('the TRACE end marker comes before the start marker')
    docs = pg_load(a.trace_dir)
    pre, suf = text[:i], text[j:]
    new = pre + '\n' + pg_block(docs) + '\n' + suf
    if new.count(TRACE_BEGIN) != 1 or new.count(TRACE_END) != 1 or new[:i] != pre or not new.endswith(suf):
        raise Refusal('the render would change a byte outside the markers')
    bk = pathlib.Path(a.backup_dir) if a.backup_dir else page.parent / 'trace-backups'
    try:
        bk.mkdir(parents=True, exist_ok=True)
        (bk / ('%s.bak-%d' % (page.name, time.time_ns()))).write_bytes(text.encode('utf-8'))
    except OSError:
        raise Refusal('the backup cannot be written; the page stays as it was')
    tmp = page.with_name(page.name + '.trace-tmp')
    try:
        tmp.write_bytes(new.encode('utf-8'))
        shutil.copymode(page, tmp)
        tmp.replace(page)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise Refusal('the page cannot be written')
    print('trace: rendered %d feature(s)' % len(docs))
    return 0


def page_main(argv):
    p = argparse.ArgumentParser(prog='board_sync.py')
    p.add_argument('--page', required=True)
    p.add_argument('--trace-dir')
    p.add_argument('--backup-dir')
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if a.trace_dir is None:
        print(TRACE_SKIP)
        return 0
    try:
        return pg_render(a)
    except Refusal as e:
        print('refused: ' + str(e), file=sys.stderr)
        return 2


def main():
    if any(x == '--board' or x.startswith('--board=') for x in sys.argv[1:]):
        sys.exit(file_main(sys.argv[1:]))
    if any(x == '--page' or x.startswith('--page=') for x in sys.argv[1:]):
        sys.exit(page_main(sys.argv[1:]))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('seed')
    sub.add_parser('show')
    c = sub.add_parser('check')
    c.add_argument('--apply', action='store_true')
    c.add_argument('--json', action='store_true')
    sub.add_parser('dashboard')
    st = sub.add_parser('set')
    st.add_argument('key')
    st.add_argument('--status', choices=STATUSES)
    st.add_argument('--progress', choices=PROGRESS)
    st.add_argument('--phase', choices=PHASES)
    st.add_argument('--step')
    for k in TEXT_FIELDS:
        if k not in ('key', 'heartbeat'):
            st.add_argument('--' + k.replace('_', '-'), dest=k)
    tk = sub.add_parser('tick')
    tk.add_argument('run_id')
    tk.add_argument('text')
    st.add_argument('--title')
    a = p.parse_args()
    {'seed': cmd_seed, 'show': cmd_show, 'set': cmd_set, 'check': cmd_check, 'dashboard': cmd_dashboard,
     'tick': cmd_tick}[a.cmd](a)


if __name__ == '__main__':
    main()
