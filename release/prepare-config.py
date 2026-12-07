#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 ownback and the Ryzentosh contributors.
# Derived from the control plane's tools/efi-stage (insert_kernel_patches, insert_identity; same project, same licence).
"""Prepare the released config.plist for your machine. The user runs this once, before the first boot.

The release zip ships config.plist without two things it can't ship:
  1. the AMD_Vanilla kernel patches (AMD-OSX/AMD_Vanilla publishes no licence), pinned in kernel-patches.json by
     commit and SHA-256;
  2. an SMBIOS identity (serial, MLB, UUID, ROM): every Mac needs its own, so the zip has placeholders.

This script puts both in. It downloads patches.plist at the pinned commit (or takes a local copy), checks its SHA-256,
sets your physical core count in the four cpuid_cores_per_package patches, puts the upstream patches in front of the
config's own Kernel/Patch entries, and fills PlatformInfo/Generic from a small JSON file you write yourself.

  python3 prepare-config.py EFI/OC/config.plist --recipe kernel-patches.json --smbios my-smbios.json --download
  python3 prepare-config.py EFI/OC/config.plist --recipe kernel-patches.json --smbios my-smbios.json --patches patches.plist

my-smbios.json: {"SystemSerialNumber": "...", "MLB": "...", "SystemUUID": "...", "ROM": "112233445566"} for model
MacPro7,1 (generate them with a tool such as GenSMBIOS; check the serial is not in use). SystemProductName must stay
MacPro7,1: the USB port map (RyzentoshPlatform) matches on the model.

The file is changed in place; the original is kept next to it as config.plist.orig. Nothing else is touched.
"""
import argparse
import hashlib
import json
import plistlib
import shutil
import sys
import urllib.request
from pathlib import Path

MODEL = "MacPro7,1"
IDENTITY_KEYS = ("SystemSerialNumber", "MLB", "SystemUUID", "ROM")
ZERO_UUID = "00000000-0000-0000-0000-000000000000"


def die(msg):
    sys.exit("prepare-config: " + msg)


def is_placeholder(key, val):
    if key == "ROM":
        return not isinstance(val, bytes) or len(val) != 6 or val == bytes(6)
    if not isinstance(val, str) or not val.strip():
        return True
    v = val.strip().upper()
    return "PLACEHOLDER" in v or v == ZERO_UUID or set(v) <= set("0-")


def load_patches(src, args):
    if args.patches:
        data = Path(args.patches).read_bytes()
    elif args.download:
        url = "https://raw.githubusercontent.com/%s/%s/%s" % (
            src["url"].rstrip("/").split("github.com/", 1)[1], src["commit"], src["path"])
        print("downloading %s" % url)
        with urllib.request.urlopen(url, timeout=60) as r:
            data = r.read()
    else:
        die("give --patches <patches.plist> or --download")
    got = hashlib.sha256(data).hexdigest()
    if got != src["sha256"]:
        die("patches.plist SHA-256 is %s, the recipe pins %s (commit %s). Refusing." % (got, src["sha256"], src["commit"][:12]))
    return plistlib.loads(data)["Kernel"]["Patch"]


def apply_edits(upstream, edits, cores):
    for n, e in enumerate(edits):
        i, key, pos, value = e.get("index"), e.get("key"), e.get("byte"), e.get("value")
        if cores is not None:
            value = cores
        if not (isinstance(i, int) and 0 <= i < len(upstream)):
            die("recipe edit %d: index %r out of range (0..%d)" % (n, i, len(upstream) - 1))
        field = upstream[i].get(key)
        if not isinstance(field, bytes):
            die("recipe edit %d: patch %d has no data field %r" % (n, i, key))
        if not (isinstance(pos, int) and 0 <= pos < len(field)):
            die("recipe edit %d: byte %r out of range for %s (%d bytes)" % (n, pos, key, len(field)))
        if not (isinstance(value, int) and 0 <= value <= 255):
            die("recipe edit %d: value %r is not a byte" % (n, value))
        val = bytearray(field)
        val[pos] = value
        upstream[i][key] = bytes(val)


def insert_identity(cfg, smbios_path):
    gen = cfg.setdefault("PlatformInfo", {}).setdefault("Generic", {})
    if smbios_path:
        ident = json.loads(Path(smbios_path).read_text())
        if ident.get("SystemProductName", MODEL) != MODEL:
            die("%s sets SystemProductName %r; this EFI is built for %s only" % (smbios_path, ident["SystemProductName"], MODEL))
        missing = [k for k in IDENTITY_KEYS if k not in ident]
        if missing:
            die("%s lacks %s" % (smbios_path, ", ".join(missing)))
        for k in IDENTITY_KEYS[:-1]:
            gen[k] = str(ident[k]).strip()
        rom = ident["ROM"]
        gen["ROM"] = bytes.fromhex(rom.replace(":", "").replace("-", "")) if isinstance(rom, str) else bytes(rom)
    if gen.get("SystemProductName") != MODEL:
        die("PlatformInfo/Generic/SystemProductName is %r; it must be %s" % (gen.get("SystemProductName"), MODEL))
    bad = [k for k in IDENTITY_KEYS if is_placeholder(k, gen.get(k))]
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("config", help="EFI/OC/config.plist from the release")
    ap.add_argument("--recipe", required=True, help="kernel-patches.json from the release")
    ap.add_argument("--patches", help="a local patches.plist (checked against the recipe's SHA-256)")
    ap.add_argument("--download", action="store_true", help="download patches.plist at the pinned commit")
    ap.add_argument("--cores", type=int, help="physical core count, if your CPU differs from the reference 7900X3D (12)")
    ap.add_argument("--smbios", help="JSON with SystemSerialNumber, MLB, SystemUUID, ROM")
    ap.add_argument("--allow-placeholder-identity", action="store_true",
                    help="test only: leave the placeholder identity (macOS boots, Apple services will not work)")
    args = ap.parse_args()
    if args.cores is not None and not 1 <= args.cores <= 255:
        die("--cores must be 1..255")

    cfg_path = Path(args.config)
    recipe = json.loads(Path(args.recipe).read_text())
    with open(cfg_path, "rb") as f:
        cfg = plistlib.load(f)

    upstream = load_patches(recipe["source"], args)
    apply_edits(upstream, recipe.get("edits", []), args.cores)
    own = cfg.setdefault("Kernel", {}).setdefault("Patch", [])
    up_keys = {(p.get("Identifier"), p.get("Find"), p.get("Base"), p.get("Comment")) for p in upstream}
    dup = [p.get("Comment", "?") for p in own if (p.get("Identifier"), p.get("Find"), p.get("Base"), p.get("Comment")) in up_keys]
    if dup:
        die("this config already contains the AMD_Vanilla patches (%s ...). Run it on the config from the release zip." % dup[0])
    cfg["Kernel"]["Patch"] = upstream + own

    bad = insert_identity(cfg, args.smbios)
    if bad and not args.allow_placeholder_identity:
        die("identity is still a placeholder: %s. Pass --smbios my-smbios.json" % ", ".join(bad))

    backup = cfg_path.with_name(cfg_path.name + ".orig")
    if not backup.exists():
        shutil.copy2(cfg_path, backup)
    with open(cfg_path, "wb") as f:
        plistlib.dump(cfg, f)
    print("kernel patches: %d from %s@%s (%d edits%s) + %d own" % (
        len(upstream), recipe["source"]["url"], recipe["source"]["commit"][:12], len(recipe.get("edits", [])),
        ", cores=%d" % args.cores if args.cores is not None else "", len(own)))
    print("identity: %s" % ("placeholders left: " + ", ".join(bad) if bad else "set (%s)" % MODEL))
    print("wrote %s (original kept as %s). Next: ocvalidate %s" % (cfg_path, backup.name, cfg_path))


if __name__ == "__main__":
    main()
