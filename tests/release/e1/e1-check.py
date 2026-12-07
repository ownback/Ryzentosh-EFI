# SPDX-License-Identifier: BSD-3-Clause
# Judges E-1 (RyzentoshSSE removed) from the files e1-evidence.sh wrote, per the ownback/Ryzentosh-PLATFORM#4 test plan.
# Usage: python3 -I e1-check.py <dir> [--baseline]
#   --baseline: the directory is from a boot that still has RyzentoshSSE (d079c0c); P1 then expects the stand-in loaded.
# Prints one line per check and a verdict: ABORT / PASS / PASS WITH COST / INCOMPLETE.
# Thresholds follow the PLATFORM Lead's reference analyzer (ownback/Ryzentosh-PLATFORM tools/bench/e1_analyze.py,
# docs/LLMs/bench/E1-SSE.md): PASS_MAX 5 s, CRASH_LOOP_RUNS 3 (runs or crash reports), retries only in passd/nfcd/seserviced.
# The last line prints the matching e1-sse.sh command with the probe seconds measured here.
import sys, os, re, json
from datetime import datetime

d = sys.argv[1]
baseline = '--baseline' in sys.argv[2:]
EXPECTED_BOOTARGS = '-v keepsyms=1 debug=0x100 pci=0x8000000 ipc_control_port_options=0 phxdebug=1'
SSE_PROCS = {'passd', 'nfcd', 'seserviced'}
WATCHED = ('passd', 'nfcd', 'seserviced', 'seld')


def r(f):
    try:
        return open(os.path.join(d, f), errors='replace').read()
    except OSError:
        return ''


def logjson(f):
    t = r(f).strip()
    if not t:
        return []
    try:
        v = json.loads(t)
    except ValueError:
        return None  # not JSON: log show failed; treated as missing evidence
    return v if isinstance(v, list) else []


def ts(e):
    return datetime.strptime(e['timestamp'], '%Y-%m-%d %H:%M:%S.%f%z').timestamp()


def proc(e):
    return os.path.basename(e.get('processImagePath', '') or '')


res = {}
boot = r('boot.txt').splitlines()
m = re.search(r'sec = (\d+)', boot[0] if boot else '')
boottime = int(m.group(1)) if m else None
bootargs = boot[1].strip() if len(boot) > 1 else ''

# P1: the intended tree booted cleanly.
ryz = [l for l in r('kexts-ryzentosh.txt').splitlines() if l.strip()]
sse_loaded = any('org.ryzentosh.sse' in l for l in ryz)
applesse = [l for l in (r('ioreg-applesse-class.txt') + r('ioreg-applesse-name.txt')).splitlines() if '+-o' in l]
banners = len(re.findall(r'Darwin Kernel Version', r('banner.txt')))
wspids = r('ws-pids.txt').split()
reports = []
for l in r('diagnostics-after.txt').splitlines():
    p = l.split(' ', 1)
    if len(p) == 2 and p[0].isdigit() and boottime and int(p[0]) >= boottime:
        reports.append(os.path.basename(p[1]))
panics = [f for f in reports if 'panic' in f.lower()]
if baseline:
    sse_ok = sse_loaded and bool(applesse)
else:
    sse_ok = not ryz and not applesse
res['P1'] = (sse_ok and bootargs == EXPECTED_BOOTARGS and banners == 1 and len(wspids) == 1 and not panics,
             f'stand-in {"loaded" if sse_loaded else "absent"} (want {"loaded" if baseline else "absent"}), '
             f'ryzentosh kexts={len(ryz)}, AppleSSE nodes={len(applesse)}, bootargs-match={bootargs == EXPECTED_BOOTARGS}, '
             f'banners={banners}, ws-pids={len(wspids)}, panics={panics}')

# P2: no crash loop in passd / nfcd / seserviced / seld.
crash_reports = [f for f in reports if f.lower().startswith(WATCHED)]
bad_signal = re.compile(r'last terminating signal = (Segmentation|Abort|Illegal|Bus|Trace|Floating)', re.I)
runs, signals = {}, []
for f in ('passd-after.txt', 'nfcd-after.txt', 'seld-after.txt', 'seserviced-after.txt', 'seserviced-system-after.txt'):
    t = r(f)
    mm = re.search(r'^\s*runs = (\d+)', t, re.M)
    if mm:
        runs[f.replace('-after.txt', '')] = int(mm.group(1))
    signals += [f + ': ' + x.group(0) for x in bad_signal.finditer(t)]
CRASH_LOOP_RUNS = 3
res['P2'] = (len(crash_reports) < CRASH_LOOP_RUNS and all(v < CRASH_LOOP_RUNS for v in runs.values()) and not signals,
             f'crash reports={crash_reports} bad signals={signals} runs={runs} (abort at {CRASH_LOOP_RUNS} runs or reports)')

# P3: libAppleSSE retries only in passd / nfcd / seserviced.
retries = logjson('sse-retries.json')
per = {}
if retries is not None:
    for e in retries:
        per.setdefault(proc(e), []).append(ts(e))
others = sorted(set(per) - SSE_PROCS)
summary = {p: f'{len(v)} lines, span {max(v) - min(v):.1f}s' for p, v in sorted(per.items())}
res['P3'] = (None if retries is None else not others,
             'log query failed' if retries is None else f'retries per process: {summary or "none"}; outside passd/nfcd/seserviced: {others}')


# P4: PassKit canMakePayments timing, cold then warm (<= 5 s pass, more = cost; no answer in 90 s = incomplete).
def probe(f):
    t = r(f).split()
    if len(t) == 2 and t[0] in ('true', 'false'):
        return t[0], float(t[1])
    return (t[0] if t else 'missing'), None


cold, warm = probe('probe-cold.txt'), probe('probe-warm.txt')
times = [x[1] for x in (cold, warm)]
if None in times:
    p4 = (None, 'incomplete')
else:
    worst = max(times)
    p4 = (True, 'pass') if worst <= 5 else (True, 'cost')
res['P4'] = (p4[0], f'cold={cold} warm={warm} -> {p4[1]}' + ('' if baseline else ' (baseline with the stand-in: true)'))

# P5: start-up timings (information; the abort rule lives in P3).
spawns = logjson('spawns.json') or []
first = {}
for e in spawns:
    msg = e.get('eventMessage', '')
    for k in ('com.apple.Dock', 'passd', 'nfcd', 'seld', 'seserviced'):
        if k in msg and k not in first:
            first[k] = ts(e)
nfcd_started = [ts(e) for e in (logjson('nfcd-started.json') or [])]
info = []
if boottime and 'com.apple.Dock' in first:
    info.append(f'Dock spawned at boot+{first["com.apple.Dock"] - boottime:.1f}s')
if 'nfcd' in first and nfcd_started:
    after = [x for x in nfcd_started if x >= first['nfcd'] - 1]
    lat = min(after) - first['nfcd'] if after else None
    info.append(f'nfcd started {lat * 1000:.0f} ms after its first spawn (baseline 34-70 ms)' if lat is not None else 'nfcd started: no line after spawn')
if 'seld' in first and 'nfcd' in first:
    info.append(f'nfcd spawned seld+{first["nfcd"] - first["seld"]:.1f}s')
info.append(f'seserviced spawned: {"yes" if "seserviced" in first else "no"}')
hangs = [l for l in r('hangs.txt').splitlines() if l.strip() and not l.startswith(('Timestamp', 'Filtering'))]
info.append(f'hang/unresponsive lines: {len(hangs)}')
res['P5'] = (None, '; '.join(info))

for k, (ok, why) in res.items():
    print(f'{k}: {"PASS" if ok else ("FAIL" if ok is False else "info")}  {why}')

if panics or res['P2'][0] is False or res['P3'][0] is False:
    verdict = 'ABORT (roll back to d079c0c)'
elif res['P1'][0] is False:
    verdict = 'ABORT (wrong tree or unclean boot: roll back, then check what booted)'
elif res['P3'][0] is None or res['P4'][0] is None:
    verdict = 'INCOMPLETE (evidence missing: rerun e1-evidence.sh)'
elif p4[1] == 'cost':
    verdict = 'PASS WITH COST (do not re-add the stand-in; report action, duration, process to the Orchestrator)'
else:
    verdict = 'PASS'
print('VERDICT:', verdict if not baseline else verdict + '  [baseline run: for comparison only]')
if None not in times:
    print(f'PLATFORM reference: tools/bench/e1-sse.sh --probe-seconds {times[0]:.1f} {times[1]:.1f} '
          f'--desktop-stall-seconds <D> {"--ui-ok" if not hangs else "--ui-stall-seconds <S...>"}'
          '   (D and the UI flag are the operator\'s call; hang lines here: %d)' % len(hangs))
