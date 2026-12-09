# SPDX-License-Identifier: BSD-3-Clause
# Judges E-1 (RyzentoshSSE removed) from the files e1-evidence.sh wrote, per the ownback/Ryzentosh-PLATFORM#4 test plan.
# Usage: python3 -I e1-check.py <dir> [--baseline]
#   --baseline: the directory is from a boot that still has RyzentoshSSE (d079c0c); P1 then expects the stand-in loaded.
# Prints one line per check and a verdict: ABORT / PASS / PASS WITH COST / STALL / INCOMPLETE.
# Thresholds follow the PLATFORM Project Architect's reference analyzer (ownback/Ryzentosh-PLATFORM tools/bench/e1_analyze.py,
# docs/LLMs/bench/E1-SSE.md): PASS_MAX 5 s, CRASH_LOOP_RUNS 3, retries only in passd/nfcd/seserviced. One deliberate
# difference is printed when it matters: a run count >= 3 alone is not called a crash loop here (passd is on-demand and
# the script itself starts it several times); it needs a crash report or a crash signal too.
# The last line prints the matching e1-sse.sh command with the probe seconds measured here.
# Only paste this script's output into PRs: the evidence directory holds the home path and uid.
import sys, os, re, json
from datetime import datetime

d = sys.argv[1]
baseline = '--baseline' in sys.argv[2:]
# Pinned to the E-1 trees (d079c0c / E-1, 2026-12-07); later trees changed the boot-args (#33, #32). Override with
# E1_EXPECTED_BOOTARGS='…' to reuse the checker on another tree.
EXPECTED_BOOTARGS = os.environ.get('E1_EXPECTED_BOOTARGS', '-v keepsyms=1 debug=0x100 pci=0x8000000 ipc_control_port_options=0 phxdebug=1')
SSE_PROCS = {'passd', 'nfcd', 'seserviced'}
UI_PROCS = {'E1Probe', 'Safari', 'Music', 'System Settings'}
WATCHED = ('passd', 'nfcd', 'seserviced', 'seld')
PASS_MAX, CRASH_LOOP_RUNS = 5.0, 3
LOGLINE = re.compile(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d')  # real compact-style log lines, not the header/footer


def path(f):
    return os.path.join(d, f)


def r(f):
    try:
        return open(path(f), errors='replace').read()
    except OSError:
        return ''


def logjson(f):
    """List of log entries, or None when the file is missing, empty or not JSON (log show prints [] for no match)."""
    t = r(f)
    i = t.find('[')
    if i < 0:
        return None
    try:
        v = json.loads(t[i:])
    except ValueError:
        return None
    return v if isinstance(v, list) else None


def ts(e):
    return datetime.strptime(e['timestamp'], '%Y-%m-%d %H:%M:%S.%f%z').timestamp()


def proc(e):
    return os.path.basename(e.get('processImagePath', '') or '')


def loglines(f):
    return [l for l in r(f).splitlines() if LOGLINE.match(l)]


res = {}
missing = []
steps = [l for l in r('steps.txt').splitlines() if l.strip()]
if not steps or not steps[-1].endswith(' done'):
    missing.append('steps.txt does not end in "done" (run cut short?)')
if not os.path.exists(path('diagnostics-after.txt')):
    missing.append('diagnostics-after.txt')

boot = r('boot.txt').splitlines()
m = re.search(r'sec = (\d+)', boot[0] if boot else '')
boottime = int(m.group(1)) if m else None
bootargs = boot[1].strip() if len(boot) > 1 else ''
if boottime is None:
    missing.append('boot time')

# P1: the intended tree booted cleanly.
ryz = [l for l in r('kexts-ryzentosh.txt').splitlines() if 'org.ryzentosh.' in l]
sse_loaded = any('org.ryzentosh.sse' in l for l in ryz)
kmutil_ok = 'as.vit9696.Lilu' in r('kexts-all.txt')
applesse = [l for l in (r('ioreg-applesse-class.txt') + r('ioreg-applesse-name.txt')).splitlines() if '+-o' in l]
banners = len([l for l in loglines('banner.txt') if 'Darwin Kernel Version' in l])
wspids = r('ws-pids.txt').split()
reports = []
for l in r('diagnostics-after.txt').splitlines():
    p = l.split(' ', 1)
    if len(p) == 2 and p[0].isdigit() and boottime and int(p[0]) >= boottime:
        reports.append(os.path.basename(p[1]))
panics = [f for f in reports if 'panic' in f.lower()]
sse_ok = (sse_loaded and bool(applesse)) if baseline else (not ryz and not applesse)
p1_ok = sse_ok and bootargs == EXPECTED_BOOTARGS and banners == 1 and len(wspids) == 1 and not panics
res['P1'] = (None if not kmutil_ok else p1_ok,
             ('kmutil list unreadable (no Lilu line): ' if not kmutil_ok else '') +
             f'stand-in {"loaded" if sse_loaded else "absent"} (want {"loaded" if baseline else "absent"}), '
             f'org.ryzentosh kexts={len(ryz)}, AppleSSE nodes={len(applesse)}, bootargs-match={bootargs == EXPECTED_BOOTARGS}, '
             f'banners={banners}, ws-pids={len(wspids)}, panics={panics}' +
             ('  (a .panic written after boot time may still belong to the previous boot: check its own date first)' if panics else ''))

# P2: no crash loop in passd / nfcd / seserviced / seld.
crash_reports = [f for f in reports if f.lower().startswith(WATCHED)]
bad_signal = re.compile(r'last terminating signal = (Segmentation|Abort|Illegal|Bus|Trace|Floating)[^\n]*', re.I)


def runs_of(t):
    mm = re.search(r'^\s*runs = (\d+)', t, re.M)
    return int(mm.group(1)) if mm else None


runs, signals, exits = {}, [], {}
for name in ('passd', 'nfcd', 'seld', 'seserviced'):
    after, before = r(f'{name}-after.txt'), r(f'{name}-before.txt')
    a, b = runs_of(after), runs_of(before)
    if a is not None:
        runs[name] = (b, a)
    signals += [f'{name}: ' + x.group(0) for x in bad_signal.finditer(after)]
    mm = re.search(r'last exit code = ([^\n]+)', after)
    if mm:
        exits[name] = mm.group(1).strip()
if 'passd' not in runs or 'nfcd' not in runs:
    missing.append('launchctl runs for passd/nfcd')
high_runs = {k: v for k, v in runs.items() if v[1] >= CRASH_LOOP_RUNS}
loop = len(crash_reports) >= CRASH_LOOP_RUNS or (bool(high_runs) and bool(crash_reports or signals))
res['P2'] = (not loop,
             f'crash reports={crash_reports} crash signals={signals} runs (before->after)={runs} last exit={exits}' +
             (f'  NOTE: runs >= {CRASH_LOOP_RUNS} without a crash ({sorted(high_runs)}): e1_analyze.py would ABORT here; '
              'compare with the baseline and tell the Orchestrator' if high_runs and not loop else ''))

# P3: libAppleSSE retries only in passd / nfcd / seserviced.
retries = logjson('sse-retries.json')
per = {}
for e in retries or []:
    if proc(e) == 'log' or e.get('subsystem') == 'com.apple.log':
        continue  # /usr/bin/log logging its own arguments (the query text), not a libAppleSSE retry
    per.setdefault(proc(e), []).append(ts(e))
others = sorted(set(per) - SSE_PROCS)
ui_others = sorted(set(others) & UI_PROCS)
summary = {p: f'{len(v)} lines, span {max(v) - min(v):.1f}s' for p, v in sorted(per.items())}
res['P3'] = (None if retries is None else not others,
             'log query missing or failed (see sse-retries.err)' if retries is None else
             f'retries per process: {summary or "none"}; outside passd/nfcd/seserviced: {others}' +
             (f'  (UI processes {ui_others}: e1_analyze.py says ABORT; the #4 plan may call this the PASS-WITH-COST case: '
              'ask the PLATFORM Project Architect before rolling back on this alone)' if ui_others else ''))


# P4: PassKit canMakePayments timing, cold then warm (<= 5 s pass, more = cost; still blocked after 90 s = stall).
def probe(f):
    t = r(f).split()
    val = (t[0], float(t[1])) if len(t) == 2 and t[0] in ('true', 'false') else None
    if os.path.exists(path(f + '.timeout')):
        return ('blocked >= 90 s' + (f', answered later after {val[1]:.3f} s' if val else ''), 90.0 if not val else max(90.0, val[1]))
    if val:
        return val
    return (t[0] if t else 'missing'), None


cold, warm = probe('probe-cold.txt'), probe('probe-warm.txt')
times = [x[1] for x in (cold, warm)]
if None in times:
    p4 = (None, 'incomplete')
elif max(times) >= 90:
    p4 = (True, 'stall')
else:
    p4 = (True, 'pass') if max(times) <= PASS_MAX else (True, 'cost')
res['P4'] = (p4[0], f'cold={cold} warm={warm} -> {p4[1]}' + ('' if baseline else ' (baseline with the stand-in: true, instant)'))

# P5: start-up timings (information; the abort rule lives in P3).
spawns = logjson('spawns.json')
first = {}
for e in spawns or []:
    msg = e.get('eventMessage', '')
    for k in ('com.apple.Dock', 'passd', 'nfcd', 'seld', 'seserviced'):
        if k in msg and k not in first:
            first[k] = ts(e)
nfcd_started = [ts(e) for e in (logjson('nfcd-started.json') or [])]
info = [] if spawns is not None else ['spawn query missing or failed']
if boottime and 'com.apple.Dock' in first:
    info.append(f'Dock spawned at boot+{first["com.apple.Dock"] - boottime:.1f}s')
if 'nfcd' in first and nfcd_started:
    after = [x for x in nfcd_started if x >= first['nfcd'] - 1]
    info.append(f'nfcd started {(min(after) - first["nfcd"]) * 1000:.0f} ms after its first spawn (baseline 34-70 ms)'
                if after else 'nfcd started: no line after spawn')
if 'seld' in first and 'nfcd' in first:
    info.append(f'nfcd spawned seld+{first["nfcd"] - first["seld"]:.1f}s')
info.append(f'seserviced spawned: {"yes" if "seserviced" in first else "no"}')
hangs = loglines('hangs.txt')
info.append(f'hang/unresponsive lines: {len(hangs)}')
info.append(f'apps already running before: {r("apps-running-before.txt").split() or "none"} (Safari must be cold)')
res['P5'] = (None, '; '.join(info))

for k, (ok, why) in res.items():
    print(f'{k}: {"PASS" if ok else ("FAIL" if ok is False else "info" if k == "P5" else "INCOMPLETE")}  {why}')
if missing:
    print('missing evidence:', '; '.join(missing))

if panics or res['P2'][0] is False or res['P3'][0] is False:
    verdict = 'ABORT (roll back to d079c0c)'
elif res['P1'][0] is False:
    verdict = 'ABORT (wrong tree or unclean boot: roll back, then check what booted)'
elif missing or res['P1'][0] is None or res['P3'][0] is None or res['P4'][0] is None:
    verdict = 'INCOMPLETE (evidence missing: rerun e1-evidence.sh with nohup)'
elif p4[1] == 'stall':
    verdict = 'STALL (a PassKit call blocked >= 90 s: the 30 s wait reaches the UI; report to the Orchestrator, the owner decides)'
elif p4[1] == 'cost':
    verdict = 'PASS WITH COST (do not re-add the stand-in; report action, duration, process to the Orchestrator)'
else:
    verdict = 'PASS'
print('VERDICT:', verdict if not baseline else verdict + '  [baseline run: for comparison only]')
if None not in times:
    print(f'PLATFORM reference: tools/bench/e1-sse.sh --probe-seconds {times[0]:.3f} {times[1]:.3f} '
          f'--desktop-stall-seconds <D> {"--ui-ok" if not hangs else "--ui-stall-seconds <S...>"}'
          '   (D and the UI flag are the operator\'s call; hang lines here: %d)' % len(hangs))
