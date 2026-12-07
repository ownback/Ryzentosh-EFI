# SPDX-License-Identifier: BSD-3-Clause
"""Bench overlays on top of the release config (release/README.md section 1).

The repo's EFI/OC/config.plist is the RELEASE config. The bench never boots it as is: it boots the release config plus
an overlay, generated here and never hand-edited.

  python3 -I release/overlay.py apply rc     EFI/OC/config.plist OUT.plist   # RC test tree (24 h soak, SIP on)
  python3 -I release/overlay.py apply postrc EFI/OC/config.plist OUT.plist   # dev install after the RC (kext dev)
  python3 -I release/overlay.py check rc     RELEASE.plist OVERLAID.plist     # differ in exactly the overlay keys?

`check` walks both plists and prints every differing key path; it exits 1 unless the differences are exactly the
overlay's keys with the overlay's values. Run it on the generated file and on any staged tree (identity and the
AMD_Vanilla patches are injected by efi-stage afterwards, so check before staging).
"""
import plistlib
import sys

G = '7C436110-AB2A-4BBB-A880-FE41995C9F82'

# key path -> bench value. The release values are in EFI/OC/config.plist.
RC = {
    ('Misc', 'Boot', 'InstanceIdentifier'): 'RZTEST',     # bench .contentVisibility hiding of the daily install
    ('Misc', 'Security', 'ScanPolicy'): 0x80103,          # APFS on NVMe only: the picker can't autostart the daily disk
    ('Misc', 'Security', 'AllowSetDefault'): False,       # nobody changes the bench default by accident
    ('Misc', 'Debug', 'AppleDebug'): True,                # boot.efi log into the OpenCore log ...
    ('Misc', 'Debug', 'Target'): 67,                      # ... written to the ESP: evidence during the soak
}
# After the RC (Orchestrator 2026-12-07): the dev install loads ad-hoc test kexts into the aux KC again.
POSTRC = dict(RC)
POSTRC[('NVRAM', 'Add', G, 'csr-active-config')] = bytes.fromhex('030a0000')
POSTRC[('Misc', 'Security', 'SecureBootModel')] = 'Disabled'
OVERLAYS = {'rc': RC, 'postrc': POSTRC}


def load(p):
    with open(p, 'rb') as f:
        return plistlib.load(f)


def get(d, path):
    for k in path:
        d = d[k]
    return d


def put(d, path, v):
    for k in path[:-1]:
        d = d[k]
    if path[-1] not in d:
        sys.exit(f'overlay key missing in the release config: {"/".join(path)}')
    d[path[-1]] = v


def leaves(x, p=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, p + (k,))
    elif isinstance(x, list) and any(isinstance(i, (dict, list)) for i in x):
        for i, v in enumerate(x):
            yield from leaves(v, p + (i,))
    else:
        yield p, x


def main(a):
    if len(a) != 4 or a[0] not in ('apply', 'check') or a[1] not in OVERLAYS:
        sys.exit(__doc__)
    cmd, name, src, dst = a
    ov = OVERLAYS[name]
    if cmd == 'apply':
        d = load(src)
        for path, v in ov.items():
            put(d, path, v)
        with open(dst, 'wb') as f:
            plistlib.dump(d, f, sort_keys=False)
        print(f'wrote {dst}: release + {name} overlay ({len(ov)} keys)')
        return 0
    A, B = dict(leaves(load(src))), dict(leaves(load(dst)))
    diff = {p for p in set(A) | set(B) if A.get(p, '<absent>') != B.get(p, '<absent>')}
    ok = True
    for p in sorted(diff, key=lambda t: [str(x) for x in t]):
        want = ov.get(p, '<not an overlay key>')
        good = p in ov and B.get(p) == want
        ok &= good
        print(f'{"ok  " if good else "BAD "} {"/".join(map(str, p))}: {A.get(p, "<absent>")!r} -> {B.get(p, "<absent>")!r}')
    for p in ov:
        if p not in diff and A.get(p) != ov[p]:
            ok = False
            print(f'BAD  {"/".join(map(str, p))}: overlay value missing')
    print(f'{name} overlay check: {"PASS" if ok else "FAIL"} ({len(diff)} differing keys, overlay has {len(ov)})')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
