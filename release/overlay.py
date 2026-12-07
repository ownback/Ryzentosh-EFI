# SPDX-License-Identifier: BSD-3-Clause
"""Bench overlays on top of the release config (release/README.md section 1).

The repo's EFI/OC/config.plist is the RELEASE config. The bench boots it through an overlay generated here, never
hand-edited:

  python3 -I release/overlay.py apply rc      EFI/OC/config.plist OUT.plist   # RC soak tree (SIP on, file log)
  python3 -I release/overlay.py apply reltest EFI/OC/config.plist OUT.plist   # one owner-attended boot of the release bytes
  python3 -I release/overlay.py apply postrc  EFI/OC/config.plist OUT.plist   # dev install after the RC (kext dev)
  python3 -I release/overlay.py check rc      RELEASE.plist OVERLAID.plist     # differ in exactly the overlay keys?
  python3 -I release/overlay.py check release EFI/OC/config.plist              # the release values themselves

`check NAME` walks both plists and prints every differing key path; it exits 1 unless the differences are exactly the
overlay's keys with the overlay's values (type and value). Run it on the generated file, before staging: efi-stage
injects identity and the AMD_Vanilla patches afterwards, so a staged tree differs in those too.
`check release` exits 1 unless every key in RELEASE has its release value, so an overlaid config can't ship by mistake.
"""
import os
import plistlib
import sys

G = '7C436110-AB2A-4BBB-A880-FE41995C9F82'

# The values the zip ships (and that every overlay starts from).
RELEASE = {
    ('Misc', 'Boot', 'InstanceIdentifier'): '',
    ('Misc', 'Security', 'ScanPolicy'): 0,
    ('Misc', 'Security', 'AllowSetDefault'): True,
    ('Misc', 'Security', 'SecureBootModel'): 'Default',
    ('Misc', 'Debug', 'AppleDebug'): False,
    ('Misc', 'Debug', 'Target'): 0,
    ('NVRAM', 'Add', G, 'csr-active-config'): bytes.fromhex('00000000'),
    ('NVRAM', 'Add', G, 'boot-args'): 'pci=0x8000000',
    ('PlatformInfo', 'Generic', 'SystemProductName'): 'MacPro7,1',
    ('PlatformInfo', 'Generic', 'SystemSerialNumber'): 'PLACEHOLDER',
}
ABSENT_IN_RELEASE = [('NVRAM', 'Add', G, 'prev-lang:kbd')]   # and not in NVRAM/Delete/G either

# key path -> bench value.
RC = {
    ('Misc', 'Boot', 'InstanceIdentifier'): 'RZTEST',     # bench .contentVisibility hiding of the daily install
    ('Misc', 'Security', 'ScanPolicy'): 0x80103,          # APFS on NVMe only: the picker can't autostart the daily disk
    ('Misc', 'Security', 'AllowSetDefault'): False,       # nobody changes the bench default by accident
    ('Misc', 'Debug', 'AppleDebug'): True,                # boot.efi log into the OpenCore log ...
    ('Misc', 'Debug', 'Target'): 67,                      # ... written to the ESP: evidence during the soak
}
# The release bytes with only the picker held open, for one boot with the owner at the screen (HFS+ installer test,
# boot-screen and power-on-to-desktop timing without the file log). Timeout 0 = the picker waits for a choice.
RELTEST = {('Misc', 'Boot', 'Timeout'): 0}
# After the RC (Orchestrator 2026-12-07): the dev install loads ad-hoc test kexts into the aux KC again.
POSTRC = dict(RC)
POSTRC[('NVRAM', 'Add', G, 'csr-active-config')] = bytes.fromhex('030a0000')
POSTRC[('Misc', 'Security', 'SecureBootModel')] = 'Disabled'
OVERLAYS = {'rc': RC, 'reltest': RELTEST, 'postrc': POSTRC}
EMPTY = object()


def load(p):
    with open(p, 'rb') as f:
        return plistlib.load(f)


def tv(v):
    """Type-strict comparison key: True must not equal 1, b'' must not equal ''."""
    return (type(v).__name__, v)


def get(d, path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return EMPTY
        d = d[k]
    return d


def put(d, path, v):
    for k in path[:-1]:
        if not isinstance(d, dict) or k not in d:
            sys.exit(f'overlay key missing in the release config: {"/".join(path)}')
        d = d[k]
    if path[-1] not in d:
        sys.exit(f'overlay key missing in the release config: {"/".join(path)}')
    if type(d[path[-1]]) is not type(v):
        sys.exit(f'overlay type differs from the release config: {"/".join(path)}')
    d[path[-1]] = v


def leaves(x, p=()):
    if isinstance(x, dict):
        if not x:
            yield p, {}
        for k, v in x.items():
            yield from leaves(v, p + (k,))
    elif isinstance(x, list) and any(isinstance(i, (dict, list)) for i in x):
        for i, v in enumerate(x):
            yield from leaves(v, p + (i,))
    else:
        yield p, x


def show(p):
    return '/'.join(map(str, p))


def check_release(d):
    ok = True
    for p, want in RELEASE.items():
        got = get(d, p)
        good = got is not EMPTY and tv(got) == tv(want)
        ok &= good
        print(f'{"ok  " if good else "BAD "} {show(p)} = {got!r}' + ('' if good else f' (release: {want!r})'))
    for p in ABSENT_IN_RELEASE:
        good = get(d, p) is EMPTY and p[-1] not in (get(d, ('NVRAM', 'Delete', G)) or [])
        ok &= good
        print(f'{"ok  " if good else "BAD "} {show(p)} absent from NVRAM Add and Delete')
    print(f'release check: {"PASS" if ok else "FAIL"}')
    return 0 if ok else 1


def main(a):
    if len(a) == 3 and a[:2] == ['check', 'release']:
        return check_release(load(a[2]))
    if len(a) != 4 or a[0] not in ('apply', 'check') or a[1] not in OVERLAYS:
        sys.exit(__doc__)
    cmd, name, src, dst = a
    ov = OVERLAYS[name]
    if cmd == 'apply':
        if os.path.exists(dst) and os.path.samefile(src, dst):
            sys.exit('refusing to overwrite the release config: give a different OUT path')
        d = load(src)
        for path, v in ov.items():
            put(d, path, v)
        with open(dst, 'wb') as f:
            plistlib.dump(d, f, sort_keys=False)
        print(f'wrote {dst}: release + {name} overlay ({len(ov)} keys)')
        return 0
    A, B = dict(leaves(load(src))), dict(leaves(load(dst)))
    diff = {p for p in set(A) | set(B) if tv(A.get(p, EMPTY)) != tv(B.get(p, EMPTY))}
    ok = True
    for p in sorted(diff, key=lambda t: [str(x) for x in t]):
        good = p in ov and tv(B.get(p, EMPTY)) == tv(ov[p])
        ok &= good
        print(f'{"ok  " if good else "BAD "} {show(p)}: {A.get(p, "<absent>")!r} -> {B.get(p, "<absent>")!r}')
    for p in ov:
        if p not in diff and tv(A.get(p, EMPTY)) != tv(ov[p]):
            ok = False
            print(f'BAD  {show(p)}: overlay value missing')
    print(f'{name} overlay check: {"PASS" if ok else "FAIL"} ({len(diff)} differing keys, overlay has {len(ov)})')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
