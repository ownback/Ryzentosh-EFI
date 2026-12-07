# SPDX-License-Identifier: BSD-3-Clause
# NVMe built-in candidate check (ownback/Ryzentosh-PLATFORM docs/LLMs/bench/NVME-BUILTIN.md). Runs on the bench as the
# logged-in user, read-only (ioreg, diskutil, pmset -g, log show). No sudo, no ESP, no NVRAM, no sleep triggered:
# no sleep/wake cycles are needed: the GPU-neutral 0.1 can't sleep (pmset lists ".Display_boot" as a system sleep
# preventer on every boot: firmware framebuffer, no GPU driver; Orchestrator 2026-12-07), so P5 reports the wake part as
# N/A while that preventer is present and judges only the NVMe messages. If a later tree can sleep, do 3 cycles first.
#   python3 -I nvme-check.py --save-baseline nvme-baseline.json     # current tree
#   python3 -I nvme-check.py --baseline nvme-baseline.json          # candidate boot
# The baseline holds the pmset -g settings and this boot's NVMe error messages with counts (the current tree already
# logs two "AppleNVMe Assert failed" lines at boot); P5 flags messages the baseline boot didn't have, or had fewer of.
# Prints P1-P6 and a verdict. Paste only this output into PRs.
import argparse, json, re, subprocess, sys
from collections import Counter
from datetime import datetime

SSD_NODE = 'pci1987,5026@0'          # Corsair MP700 PRO behind GPP1@1,2 (pcidebug 4:0:0)
DP_PATH = 'PciRoot(0x0)/Pci(0x1,0x2)/Pci(0x0,0x0)'
LOGLINE = re.compile(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d')
NVME_PREDICATE = ('process == "kernel" AND (sender == "IONVMeFamily" OR eventMessage CONTAINS "NVMe") AND '
                  '(eventMessage CONTAINS[c] "timeout" OR eventMessage CONTAINS[c] "timed out" OR eventMessage CONTAINS[c] "fatal" '
                  'OR eventMessage CONTAINS[c] "reset" OR eventMessage CONTAINS[c] "failed")')


class Err(Exception):
    pass


def run(*cmd, need=None):
    """stdout of cmd; raises Err on a failure or timeout, or when `need` (a marker) is missing from the output."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Err(f'{cmd[0]}: {e}')
    if p.returncode != 0 or (need and need not in p.stdout):
        raise Err(f'{" ".join(cmd[:3])}: rc={p.returncode} {p.stderr.strip()[:120]}')
    return p.stdout


def pmset_settings():
    # setting lines only; drop live holder text such as "(sleep prevented by mds_stores, ...)"
    out = run('pmset', '-g')
    return sorted(re.sub(r'\s*\(.*\)\s*$', '', l).rstrip() for l in out.splitlines() if l.startswith(' '))


def nvme_counts():
    out = run('/usr/bin/log', 'show', '--last', 'boot', '--style', 'compact', '--predicate', NVME_PREDICATE, need='Timestamp')
    return Counter(re.sub(r'^\S+\s+\S+\s+\S+\s+\S+\s+', '', l).strip() for l in out.splitlines() if LOGLINE.match(l))


def boot_time():
    m = re.search(r'sec = (\d+)', run('sysctl', '-n', 'kern.boottime'))
    if not m:
        raise Err('kern.boottime unreadable')
    return int(m.group(1))


def sleep_blocked():
    """True when IONDRV's .Display_boot holds a system sleep preventer (no sleep possible on this tree)."""
    out = run('pmset', '-g', 'assertions')
    return any('.Display_boot' in l for l in out.splitlines() if 'sleep' in l.lower() and 'prevent' in l.lower()) or \
        bool(re.search(r'System sleep preventers:[^\n]*\.Display_boot', out))


def full_wakes(since):
    """Count pmset log entries whose domain is exactly "Wake" (not DarkWake, not "Wake Requests") since `since`."""
    n = 0
    for l in run('pmset', '-g', 'log').splitlines():
        m = re.match(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4}) ([^\t]+)\t', l)
        if m and m.group(2).strip() == 'Wake':
            if datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S %z').timestamp() >= since:
                n += 1
    return n


ap = argparse.ArgumentParser()
g = ap.add_mutually_exclusive_group(required=True)
g.add_argument('--save-baseline')
g.add_argument('--baseline')
a = ap.parse_args()

try:
    boottime = boot_time()
    if a.save_baseline:
        wakes = full_wakes(boottime)
        json.dump({'pmset': pmset_settings(), 'nvme': nvme_counts(), 'wakes': wakes}, open(a.save_baseline, 'w'), indent=1)
        print(f'saved pmset -g settings and this boot\'s NVMe error messages to {a.save_baseline}; full wakes this boot: {wakes}')
        if wakes < 3 and not sleep_blocked():
            print('WARNING: fewer than 3 wakes on the baseline boot: messages the current tree logs on wake would later look new')
        sys.exit(0)
    B = json.load(open(a.baseline))

    res = {}
    # P1: the property reached the SSD node (not only the root port, which macOS marks built-in by itself).
    node = run('ioreg', '-p', 'IODeviceTree', '-l', '-w0', '-r', '-n', SSD_NODE, '-d', '1')
    ssd_builtin = re.search(r'"built-in" = <00>', node) is not None
    blob = 'device-properties' in run('ioreg', '-p', 'IODeviceTree', '-l', '-w0', '-r', '-n', 'efi', '-d', '1')
    res['P1'] = (ssd_builtin and blob, f'{SSD_NODE} found={bool(node.strip())} built-in=<00> on the SSD node={ssd_builtin}, '
                                       f'efi device-properties blob present={blob} (path {DP_PATH})')

    # P2 / P3: macOS reports the disk as internal.
    loc = re.search(r'Device Location:\s*(\S+)', run('diskutil', 'info', '/'))
    res['P2'] = (bool(loc) and loc.group(1) == 'Internal', f'diskutil info / Device Location: {loc.group(1) if loc else "?"} (before: External)')
    ctl = run('ioreg', '-l', '-w0', '-r', '-c', 'IONVMeController', '-d', '1')
    pil = re.search(r'"Physical Interconnect Location" = "([^"]+)"', ctl)
    polled = 'IOPolledInterface' in run('ioreg', '-l', '-w0', '-r', '-c', 'IONVMeController', '-d', '3')
    res['P3'] = (bool(pil) and pil.group(1) == 'Internal',
                 f'IONVMeController Physical Interconnect Location: {pil.group(1) if pil else "?"}; IOPolledInterface present: {polled} (expected with built-in)')

    # P4: power settings unchanged (holder text stripped).
    diff = sorted(set(pmset_settings()) ^ set(B['pmset']))
    res['P4'] = (not diff, 'pmset -g settings identical to the baseline' if not diff else f'pmset -g differs: {diff}')

    # P5: no NVMe error message beyond the baseline boot's; three full wakes since boot unless sleep is impossible (N/A).
    wakes = full_wakes(boottime)
    blocked = sleep_blocked()
    now, base = nvme_counts(), Counter(B['nvme'])
    new = {m: c for m, c in now.items() if c > base.get(m, 0)}
    res['P5'] = ((blocked or wakes >= 3) and not new,
                 ('sleep/wake: N/A (.Display_boot prevents system sleep: GPU-neutral 0.1); ' if blocked else
                  f'full wakes since boot: {wakes} (need 3; baseline boot had {B.get("wakes", "?")}); ') +
                                         f'NVMe error/timeout messages: {sum(now.values())}, beyond the baseline: {len(new)}' +
                 (' first new: ' + next(iter(new))[:160] if new else ''))

    # P6: clean boot.
    banner = run('/usr/bin/log', 'show', '--last', 'boot', '--style', 'compact', '--predicate',
                 'process == "kernel" AND eventMessage CONTAINS "Darwin Kernel Version"', need='Timestamp')
    banners = len([l for l in banner.splitlines() if LOGLINE.match(l)])
    recent = []
    for f in run('ls', '-1', '/Library/Logs/DiagnosticReports').splitlines():
        if f.endswith('.panic'):
            st = run('stat', '-f', '%m', '/Library/Logs/DiagnosticReports/' + f).strip()
            if st.isdigit() and int(st) >= boottime:
                recent.append(f)
    res['P6'] = (banners == 1 and not recent, f'kernel banners this boot: {banners}; panic reports since boot: {recent}' +
                 ('  (check the report\'s own date: it may belong to the previous boot)' if recent else ''))
except Err as e:
    print('ERROR:', e)
    print('VERDICT: INCOMPLETE (a read failed; rerun)')
    sys.exit(2)

for k, (ok, why) in res.items():
    print(f'{k}: {"PASS" if ok else "FAIL"}  {why}')
others_ok = all(res[k][0] for k in ('P1', 'P2', 'P3', 'P4', 'P6'))
if recent:
    verdict = 'ABORT (panic: roll back)'
elif not res['P1'][0]:
    verdict = 'FAIL (the property did not reach the SSD: path or DeviceProperties injection; roll back, nothing else to judge)'
elif others_ok and res['P5'][0]:
    verdict = 'PASS'
elif others_ok and not blocked and wakes < 3 and not new:
    verdict = 'INCOMPLETE (everything else passes: do the three sleep/wake cycles, then rerun)'
else:
    verdict = 'FAIL (see the failing checks; roll back)'
print('VERDICT:', verdict)
