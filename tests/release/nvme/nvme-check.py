# SPDX-License-Identifier: BSD-3-Clause
# NVMe built-in candidate check (ownback/Ryzentosh-PLATFORM docs/LLMs/bench/NVME-BUILTIN.md). Runs on the bench as the
# logged-in user, read-only (ioreg, diskutil, pmset -g, log show). No sudo, no ESP, no NVRAM, no sleep triggered:
# the operator does the three sleep/wake cycles before running it.
#   python3 -I nvme-check.py --save-baseline nvme-baseline.json     # on the current tree, before staging
#   python3 -I nvme-check.py --baseline nvme-baseline.json          # after the candidate boot and 3 sleep/wake cycles
# The baseline holds the pmset -g settings and this boot's NVMe error messages (the current tree already logs an
# "AppleNVMe Assert failed: ( 0 != data )" pair at boot); P5 flags only messages the baseline boot didn't have.
# Prints P1-P6 and a verdict. Paste only this output into PRs.
import argparse, json, re, subprocess, sys, time

SSD_NODE = 'pci1987,5026@0'          # Corsair MP700 PRO behind GPP1@1,2 (pcidebug 4:0:0)
DP_PATH = 'PciRoot(0x0)/Pci(0x1,0x2)/Pci(0x0,0x0)'
LOGLINE = re.compile(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d')


def run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=180).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ''


def pmset_settings():
    out = run('pmset', '-g')
    return '\n'.join(l.rstrip() for l in out.splitlines() if l.startswith(' '))


def nvme_lines():
    nv = run('/usr/bin/log', 'show', '--last', 'boot', '--style', 'compact', '--predicate',
             'process == "kernel" AND (sender == "IONVMeFamily" OR eventMessage CONTAINS "NVMe") AND '
             '(eventMessage CONTAINS[c] "timeout" OR eventMessage CONTAINS[c] "timed out" OR eventMessage CONTAINS[c] "fatal" '
             'OR eventMessage CONTAINS[c] "reset" OR eventMessage CONTAINS[c] "failed")')
    return [l for l in nv.splitlines() if LOGLINE.match(l)]


def msg(l):  # the message without timestamp, type and pid/tid, for comparing with the baseline boot
    return re.sub(r'^\S+ \S+ \S+ \S+ ', '', l).strip()


ap = argparse.ArgumentParser()
g = ap.add_mutually_exclusive_group(required=True)
g.add_argument('--save-baseline')
g.add_argument('--baseline')
a = ap.parse_args()

if a.save_baseline:
    json.dump({'pmset': pmset_settings(), 'nvme': sorted({msg(l) for l in nvme_lines()})}, open(a.save_baseline, 'w'), indent=1)
    print('saved pmset -g settings and this boot\'s NVMe error messages to', a.save_baseline)
    sys.exit(0)
B = json.load(open(a.baseline))

res = {}
m = re.search(r'sec = (\d+)', run('sysctl', '-n', 'kern.boottime'))
boottime = int(m.group(1)) if m else 0

# P1: the property reached the SSD node (not only the root port, which macOS marks built-in by itself).
node = run('ioreg', '-p', 'IODeviceTree', '-l', '-w0', '-r', '-n', SSD_NODE, '-d', '1')
ssd_builtin = re.search(r'"built-in" = <00>', node) is not None
blob = 'device-properties' in run('ioreg', '-p', 'IODeviceTree', '-l', '-w0', '-r', '-n', 'efi', '-d', '1')
res['P1'] = (ssd_builtin, f'{SSD_NODE} found={bool(node.strip())} built-in=<00> on the SSD node={ssd_builtin}, '
                          f'efi device-properties blob present={blob} (path {DP_PATH})')

# P2 / P3: macOS now reports the disk as internal.
du = run('diskutil', 'info', '/')
loc = re.search(r'Device Location:\s*(\S+)', du)
res['P2'] = (bool(loc) and loc.group(1) == 'Internal', f'diskutil info / Device Location: {loc.group(1) if loc else "?"} (before: External)')
ctl = run('ioreg', '-l', '-w0', '-r', '-c', 'IONVMeController', '-d', '1')
pil = re.search(r'"Physical Interconnect Location" = "([^"]+)"', ctl)
polled = 'IOPolledInterface' in run('ioreg', '-l', '-w0', '-r', '-c', 'IONVMeController', '-d', '3')
res['P3'] = (bool(pil) and pil.group(1) == 'Internal',
             f'IONVMeController Physical Interconnect Location: {pil.group(1) if pil else "?"}; IOPolledInterface present: {polled} (expected with built-in)')

# P4: power settings unchanged.
now, base = pmset_settings(), B['pmset']
diff = sorted(set(now.splitlines()) ^ set(base.splitlines()))
res['P4'] = (not diff, 'pmset -g settings identical to the baseline' if not diff else f'pmset -g differs: {diff}')

# P5: three sleep/wake cycles since boot without NVMe errors.
pmlog = run('pmset', '-g', 'log')
wakes = 0
for l in pmlog.splitlines():
    mm = re.match(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) [+-]\d{4} (Wake|DarkWake)\s', l)
    if mm and time.mktime(time.strptime(mm.group(1), '%Y-%m-%d %H:%M:%S')) >= boottime and mm.group(2) == 'Wake':
        wakes += 1
allnv = nvme_lines()
nverr = [l for l in allnv if msg(l) not in set(B['nvme'])]
res['P5'] = (wakes >= 3 and not nverr, f'full wakes since boot: {wakes} (need 3); NVMe error/timeout lines: {len(allnv)}, '
             f'not seen on the baseline boot: {len(nverr)}' + (' first new: ' + nverr[0][:160] if nverr else ''))

# P6: clean boot.
banner = run('/usr/bin/log', 'show', '--last', 'boot', '--style', 'compact', '--predicate',
             'process == "kernel" AND eventMessage CONTAINS "Darwin Kernel Version"')
banners = len([l for l in banner.splitlines() if LOGLINE.match(l)])
panics = [l for l in run('ls', '-1', '/Library/Logs/DiagnosticReports').splitlines() if l.endswith('.panic')]
recent = []
for f in panics:
    st = run('stat', '-f', '%m', '/Library/Logs/DiagnosticReports/' + f).strip()
    if st.isdigit() and int(st) >= boottime:
        recent.append(f)
res['P6'] = (banners == 1 and not recent, f'kernel banners this boot: {banners}; panic reports since boot: {recent}')

for k, (ok, why) in res.items():
    print(f'{k}: {"PASS" if ok else "FAIL"}  {why}')
if recent:
    verdict = 'ABORT (panic: roll back)'
elif not res['P1'][0]:
    verdict = 'FAIL (the property did not reach the SSD: path or DeviceProperties injection; roll back, nothing else to judge)'
elif all(ok for ok, _ in res.values()):
    verdict = 'PASS'
elif res['P5'][0] is False and wakes < 3 and not nverr:
    verdict = 'INCOMPLETE (do the three sleep/wake cycles, then rerun)'
else:
    verdict = 'FAIL (see the failing checks; roll back)'
print('VERDICT:', verdict)
