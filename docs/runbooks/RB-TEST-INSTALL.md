# RB-TEST-INSTALL: the Ryzentosh dev installation (macOS 26.7.1) and the permanent internal dev EFI

Status: **approved by the owner on 2026-12-06 (O1); the window is now. Permanent layout:** the internal ESP's `EFI/OC`
(BIOS boot #1) is the **dev EFI** and boots only the dev installation "Ryzentosh" ("our new macOS developer
environment only, no iCloud"), **by itself after 5 s** (owner addendum 2026-12-06, §3). The daily "Macintosh HD" (iCloud)
boots only with **F8 → USB known-good** (Ryzentosh-EFI b2b2252, untouched); Linux with **F8 → "Limine"**. Author: Ryzentosh-EFI Lead (claude-opus-5-5 / high), 2026-12-04, rewritten for the permanent layout on
2026-12-06. Reviews: §11. Request: owner 2026-12-04 "Yes plan the test install" (Ryzentosh-GPU ADR-0001 owner point 2 /
Q6); owner addition "Shouldn't we do this externally? Like boot into linux to resize?" became Option L (done, §1).

Legend: [V] verified here (how is given), [I] inferred, [O] from Vermilion's source or notes (study only, read for
coexistence, nothing copied), **OWNER** = an owner-only step.

**Disk references.** macOS renumbers `diskN`/`disk0sN` between boots (it has done so twice since 2026-12-04). This runbook
names partitions and containers **only by UUID or byte offset**. Every command that needs a `diskN` takes it from a fresh
`diskutil apfs list <container UUID>` or `diskutil info <partition UUID>` right before it runs.

## 0. Summary

- **Where:** the **test container** (APFS container `1D582BDF-95B2-462C-9C94-DF527C9F2826`, on the partition at byte
  offset 616562688000), 276.3 GB, created from space taken off the Linux partition (Option L, done 2026-12-04). It has its
  own Preboot, Recovery and VM volumes once installed. 25G241 plus the KDK and developer tools needs about 35 GB.
- **How:** Apple's installer app ("Install macOS Tahoe"), run in the daily macOS (booted from the USB or from the internal
  C′ tree; both load Vermilion), with the owner picking the volume "Ryzentosh" in its disk list. (`startosinstall` in
  25G241 rejects `--volume` [V, 2026-12-06].) The copy phase runs with the
  daily picture. The installer's restarts land on the internal **dev EFI** (BIOS boot #1): the live C′ tree minus the
  three Vermilion kexts, with `AllowSetDefault` false, `InstanceIdentifier` `RZTEST` and the daily entry hidden from that
  picker, and an autostart that needs no shared default: `ScanPolicy` APFS on NVMe only, `HideAuxiliary` true, `Timeout`
  5 (§2.3, §3). Ryzentosh-EFI PR #25. Without `VermilionBoot` nothing squats the framebuffer category,
  so IONDRV can show the GOP picture [I]. That is ADR-0001 rung 0b, so the installation also answers rung 0b.
- **Two EFIs, two installations:** internal = dev EFI → Ryzentosh; USB = known-good (Vermilion) → Macintosh HD. The
  dev EFI stays; there is **no rollback to C′** after the installation (§6.A).
- **Default:** OpenCore's default is one shared NVRAM variable, `Boot0080` = "Macintosh HD" on the daily partition
  [V, 2026-12-06]. The USB tree needs it, so it **stays**. The dev EFI can't move it (`AllowSetDefault` false) and hides
  that entry, and macOS can't write it (`DisableVariableWrite`). No BootNext, no Ctrl+Enter. With the default entry hidden,
  OpenCore 1.0.8 makes the **first listed entry** the default [V, source, §3], and the dev EFI lists only the test
  container's entry: "macOS Installer" during the installation, "Ryzentosh" afterwards. It boots that after 5 s.
- **If IONDRV shows no picture:** the installer phases still finish on their own. The account is then created offline from
  the daily installation (§5, fallback). No Vermilion stack goes onto the dev installation.
- **Installer:** `softwareupdate --list-full-installers` lists none, but Apple's catalog has `InstallAssistant.pkg` for
  **26.7.1 25G241** (product 142-28081, 18.38 GB) [V, §2.1]. The daily container has only 16.1 GB free, so the installer
  goes onto the scratch volume "Ryzentosh-Installer" in the test container. **Downloaded and checked 2026-12-06** [V]:
  Apple signature, TOC SHA-1 = catalog digest, all 1753 chunklist hashes match. The app was assembled by route 2b (route 2
  is unsafe, §2.1). The installer app still needs about 17.7 GB free on the **boot** volume (§2.4).
- **Decided (Orchestrator, technical):** route 2b (route 2 dropped); hide the daily entry in the dev EFI's picker, permanently; the
  offline-account fallback; fstab `noauto`. **Owner:** approval (given) and the window.

## 1. Where: Option L (done)

### Disk map [V, `diskutil info` / `diskutil apfs list`, read-only over ssh, 2026-12-06 19:38–20:xx]

| Name in this runbook | Partition (UUID, byte offset, size) | Container / volumes |
|---|---|---|
| **ESP** (shared with Linux/Limine) | `63F7967D-8567-4B43-A507-CEB98095FF48`, offset 1048576, 2.1 GB | FAT32 "NO NAME"; OpenCore writes only `EFI/OC*` |
| **Linux** (Omarchy) | `514771D4-4F86-4F28-B87F-89F32C8E1FDD`, offset 2148532224, 614.4 GB; type `4F68BCE3-…` (Linux root x86-64) | LUKS2 → btrfs, 569.5 GiB |
| **test container** | `27E47CA1-2466-416B-A0E8-1995B3510DB9`, offset **616562688000** (sector 1204224000, = 588000 MiB, the new end of Linux), 276.3 GB, ends exactly where the daily partition starts | container `1D582BDF-95B2-462C-9C94-DF527C9F2826`, 274.0 GB not allocated; volume "Ryzentosh" `683623C6-56FE-40FD-A870-AFB58444E3B3` (renamed from "Ryzentosh-Test" by the owner 2026-12-06 20:26; empty, no role); scratch volume "Ryzentosh-Installer" `DF643392-B2BC-48DC-B4D5-6661DEA53F9B` (created by the Orchestrator for route 2) |
| **daily container** | `C3F0D09D-D020-41B9-9EF4-F8162967C459`, offset **892828909568** (sector 1743806464), 107.4 GB | container `165E0022-E2FF-4ED0-A8F3-666021660DE2`, **16.1 GB not allocated**; Macintosh HD (System, seal broken), Data, Preboot (volume group folder `0CE349F0-8FC4-4B9A-9BCD-C563CB9D8DA3`), Recovery, VM; FileVault off |
| **USB known-good** | FAT32 volume `09529A66-EA62-3722-B753-6172ED2D3E2F` ("BIOS") | OpenCore 1.0.8 bootstrap + Ryzentosh-EFI b2b2252 tree |

Earlier facts that still hold: bridge 0002 Step B (owner yes, backup confirmed) shrank Linux to 2049–588000 MiB
(`swapoff` → `btrfs filesystem resize -260G /` → `cryptsetup resize root --size 1196425216` → `parted resizepart 2
588000MiB` → `swapon` → scrub; SMART clean, device stats 0, scrub clean, `resume_offset` unchanged, `limine.conf`
untouched; control-plane `logs-local/bridge/0002-disk-resize/`). Omarchy rebooted fine afterwards (owner, 2026-12-04).

### Why not the daily container

| | **Option L: test container (done)** | Same container as the daily installation |
|---|---|---|
| Space | 276.3 GB | 16.1 GB free, shared with the daily installation's growth: **doesn't fit** |
| Preboot / Recovery / VM | own | shared with the daily installation |
| A broken test fills the disk | only the test container | the daily installation too |
| Removal | delete the container; optionally give the space back to Linux (§6.B) | `deleteVolumeGroup` plus hand cleanup [I] |

### Space needed

| Item | Size | Mark |
|---|---|---|
| System volume 25G241 | 12.6 GB (the daily one) | V |
| Data after Setup Assistant, no user files | about 5 GB | I |
| Preboot + Recovery | 2.8 + 1.5 GB (the daily ones) | V |
| VM (swap; `HibernateMode` None) | 0 to about 4 GB | I |
| KDK 26.7.1 25G241 | 2.0 GB | V |
| Command Line Tools / Xcode as installed in the daily installation | 1.9 / 4.4 GB | V |
| Logs, test builds, boot reports | under 5 GB | I |
| **Total** | **about 35 GB** | I |

The installer (18.38 GB; route 2b hard-links it into the app, so no second copy) lives on the scratch volume in the
test container, **never on the daily container**. The scratch volume is deleted in §6.A.

## 2. How to install without a picture during the installer phases

### 2.1 The installer

`softwareupdate --list-full-installers` printed the header and **no installers** (2026-12-04; no MDM, automatic updates
off). Why it hides them is open [I]. **Apple's catalog lists it** [V, 2026-12-04: catalog plist and the product's
`.dist`/`.pkm` metadata read, package URL checked with a HEAD request, nothing downloaded; re-verified by the reviewer]:

| Field | Value |
|---|---|
| Catalog | `swscan.apple.com/content/catalogs/others/index-26-15-14-13-12-10.16-…-leopard.merged-1.sucatalog.gz` (the `index-15-14-…` catalog lists the same product) |
| Product | **142-28081**, posted 2026-09-28, state "ramped" |
| Build | `.dist` auxinfo: VERSION **26.7.1**, BUILD **25G241** |
| Package | `https://swcdn.apple.com/content/downloads/51/17/142-28081-A_616Q67X32N/5atqz1miz61kmrim7fwkn7yi62xuzzcc0s/InstallAssistant.pkg` |
| Size | 18380974544 B (18.38 GB); the HEAD request's `Content-Length` matches |
| Integrity | catalog `Digest` (SHA-1) `b9162b38ba3143231e6c308e9c6d3c439a14714e` = the SHA-1 of the xar's **compressed TOC**, not of the whole file (the file's own SHA-1 is `3ddcf86a385791c0dc7aca7c3f3f4adb2ca25f73`); the whole-file check is the chunklist `InstallAssistant.pkg.integrityDataV1` (63176 B, 1753 SHA-256 chunks covering the file) |
| Package info (`.pkm`) | `com.apple.pkg.InstallAssistant.macOSTahoe` 25.6.241, `relocatable="true"`, bundle `./Applications/Install macOS Tahoe.app` (21.7.02), a `postinstall` script |
| Checks after the download (all three) | (1) `pkgutil --check-signature`: "signed Apple Software", chain Software Update → Apple Software Update CA → Apple Root CA; (2) the TOC SHA-1 equals the catalog `Digest`; (3) every chunklist SHA-256 matches and the chunks cover the whole file. Any one fails: delete it, stop. **Done 2026-12-06 by the Orchestrator, 18380974544 B, all three pass [V]** |

Newer builds in the catalog (25G332, 25G342, 27.x) are **not** used: macOS is pinned to 25G241.

Route (route 1, `softwareupdate --fetch-full-installer`, would write to the daily `/Applications` and is out: 16.1 GB free):

- **Route 2 (`installer -pkg -target`): unsafe, dropped** [V, 2026-12-06]. `installer -volinfo` accepts the scratch volume,
  but the `postinstall` (`link_shared_support.bash`) builds its path as `"${3}Applications"`. With `-target
  /Volumes/Ryzentosh-Installer` (no trailing slash) that is `/Volumes/Ryzentosh-InstallerApplications`, a new folder on
  the **boot** volume, and the hard link fails across devices, so it falls back to copying 18 GB there. It filled the
  daily volume for about a minute (105 MB free) before the Orchestrator removed it. Never run route 2 again; if ever, only
  with a trailing slash on the target and the daily's free space watched.
- **Route 2b (used, worked) [V]:** `pkgutil --expand-full <pkg> /Volumes/Ryzentosh-Installer/ia-expanded`, `ditto` the
  expanded app to `/Volumes/Ryzentosh-Installer/Install macOS Tahoe.app`, then do what `postinstall` does, on the scratch
  volume: hard-link the `.pkg` as `Contents/SharedSupport/SharedSupport.dmg`, `chmod 0644`, `chown root:wheel`, `chflags
  norestricted`. Nothing is written to the daily container.
- **Signature check of the app:** `codesign --verify --strict` rejects Apple's own installer app ("resource envelope is
  obsolete (custom omit rules)"), the pristine payload too [V]. Use `codesign --verify --deep --no-strict` plus a diff of the
  assembled app against the expanded payload (only `SharedSupport.dmg` added). Either fails: stop.
- **Build check before use:** the app's `Contents/SharedSupport` metadata names **25G241**. Any other build: stop.

### 2.2 Why the USB (daily) EFI can't be used for the installation [V/O]

- The USB tree (b2b2252), like C′, has `VermilionBoot` [V, git], and NVRAM `phxfb-squat=1` is set [V, `nvram`].
- `PhxFBSquatter::probe` returns NULL if `-phxbringupoff` is in the boot-args, if `phxfb-squat` is absent, or if its
  in-kernel removal of the variable is refused ("STILL SET"). Otherwise it takes `IOFramebuffer` at score 30000, ahead of
  IONDRV (20000). Here every boot squats, because the firmware copy survives (macOS can't commit the delete) [O: Vermilion
  source `phx_classes.cpp`, 2026-11-20; that the installed binary matches it is not checked].
- The kext is injected for **every** volume OpenCore boots: installer phases, Recovery, a second installation. In those
  boots there is no auxiliary KC with `PhxAMDFB` and no `phxboot` daemon, so the screen stays dark after the kernel takes
  over (ADR-0001 [O], consistent with the source). The dev EFI doesn't load the kext.
- `boot-args` and `csr-active-config` are in `NVRAM/Add` and `NVRAM/Delete`, so each EFI sets its own at every boot
  [V, config].

### 2.3 The dev EFI (permanent internal tree)

Built by the Lead as a normal Ryzentosh-EFI candidate (**PR #25**, branch `feat/dev-efi`), staged by the Orchestrator with
the lock (`tools/efi-stage`, dry run first). **Base:** the live internal tree, C′ (PR #18, d802e4f). Verified read-only on
2026-12-06: the live binaries equal the C′ package file for file (apart from the libsbc license that FAT fsck renamed to
`FSCK0000.000`, same bytes); the live `config.plist` differs from d802e4f only by the injected kernel patches and the
identity; live boot-args = C′'s. **Package:** `temp/dev-efi/EFI/OC` (Mac checkout of Ryzentosh-EFI), 34 files, efi-stage
`sha_tree` hash `f1ca76dc…53bc53` (exact value and method in PR #25; it changes if a review fix changes the package). One stage; `EFI/OC.prev` then holds C′ as a plain
fallback (the copy in `backups-local/efi/<ts>/OC` too). PR #18 is superseded as the internal tree once this is staged.

| Change vs C′ | Why |
|---|---|
| Remove `VermilionBoot`, `VermilionTrust`, `VermilionAudio` from `Kernel/Add` and `Kexts/` (16 → 13 entries, the others unchanged and in the same order) | Decision 6: no Vermilion code in a boot that isn't Vermilion's. No squatter, so IONDRV can attach. VermilionTrust only allow-lists Vermilion's cdhashes, VermilionAudio is inert without the daemon [V, KEXTS.md] |
| `Misc/Security/ScanPolicy` 0 → **524547** (`0x80103` = `OC_SCAN_FILE_SYSTEM_LOCK` + `OC_SCAN_DEVICE_LOCK` + `OC_SCAN_ALLOW_FS_APFS` + `OC_SCAN_ALLOW_DEVICE_NVME`) | Only APFS containers on NVMe are scanned. Not listed any more: the ESP (Limine, `EFI\BOOT\BOOTX64.EFI`), the USB stick, the LUKS partition. They stay reachable through F8 (§3). Without this, the ESP's entry could be listed first and become the autostart target [I: the list follows the firmware's handle order]. The internal SSD is NVMe: `Boot0080`'s device path has an NVMe namespace node (`03 17`) [V, 2026-12-06] |
| `Misc/Boot/HideAuxiliary` false → **true** | Recovery entries (both containers), Time Machine, the UEFI Shell tool and system entries are no longer listed, so none can become the autostart target. Space in the picker shows them. APFS recoveries aren't even added with it [V, 1.0.8 `BootEntryManagement.c`] |
| `Misc/Boot/Timeout` 10 → **5** | Autostart of the one listed entry (§3). An arrow key stops the timer (Enter and Space act, Shift is Safe Mode) |
| `Misc/Security/AllowSetDefault` true → **false** | Ctrl+Enter or a held `=`/`+` key while picking would otherwise move the shared default (`Boot0080`) to "macOS Installer" or "Ryzentosh", and the USB tree would then boot that through VermilionBoot, dark [V, OpenCore docs per the review] |
| `Misc/Boot/InstanceIdentifier` "" → **`RZTEST`**, plus the same file `.contentVisibility` containing `RZTEST:Disabled` in **two** places in the daily Preboot: (a) next to the daily `boot.efi`, `<daily Preboot>/0CE349F0-8FC4-4B9A-9BCD-C563CB9D8DA3/System/Library/CoreServices/.contentVisibility`, and (b) `<daily Preboot>/0CE349F0-8FC4-4B9A-9BCD-C563CB9D8DA3/.contentVisibility` (written by the Orchestrator **before the stage**, O3; **both stay permanently**) | The shared default is "Macintosh HD": without the hiding the dev EFI would highlight it and **autostart the daily installation without the squat.** The instance-scoped line hides it in the dev EFI only; a hidden entry isn't added at all, so it can't be the default [V, 1.0.8 `ReadEntryVisibility`]. An instance with an empty identifier (the USB tree b2b2252 and C′: `""` [V, git]) ignores lines with a colon, so the USB picker still shows "Macintosh HD" [V: OpenCore source/docs per the re-check]. **Byte check after writing, both files:** `xxd` must show exactly `RZTEST:Disabled` plus an optional LF; a file with only `Disabled` would hide the daily entry in the USB picker too, and Linux can't write APFS to undo it. **Fail-open:** if OpenCore can't read the file, the entry shows (`ReadEntryVisibility` returns Normal), and with the autostart the dev EFI would then boot the daily installation after 5 s. Hence two copies: OpenCore reads the leaf first, then the `<UUID>` folder (`InternalGetBootEntryFile`; docs: macOS updates remove non-Apple files next to `boot.efi`, the folder copy is the documented update-proof place). **Recurring check:** O2 (and every daily boot report) confirms both files are present and byte-exact; if either is missing, rewrite it before the next restart without F8 |

Nothing else changes: `SecureBootModel` Disabled, `csr-active-config` 0x0A03, AMFIPass, boot-args (`phxdebug=1` stays;
without VermilionBoot nothing reads it [I]), `DisableVariableWrite`, `RequestBootVarRouting`, `WriteFlash`, `ShowPicker`
true, `PickerMode` Builtin, `NVRAM/Delete`, kernel patches. **No new SIP/AMFI change.** ocvalidate 1.0.8: only the known E3
warning.

**Rule for the internal picker (permanent):** "Macintosh HD" is **never** booted through the dev EFI. Reason: Decision 6.
IONDRV would take the card in the daily installation, WindowServer would store settings for it, and `local.phxboot` would
run without VermilionBoot. Normally the picker lists one entry and starts it after 5 s. **If it lists anything else, or
highlights anything but "macOS Installer"/"Ryzentosh": press an arrow key (that stops the timer), move to the target,
then press Enter; if there is no target, power off and use F8 → USB.** If "Macintosh HD" shows, the hiding failed: move
off it and report it.

The internal ESP is BIOS boot #1 (owner, 2026-12-05). Every restart without F8 therefore lands on the dev EFI's picker,
which OpenCore draws through GOP before any kernel runs, so it has a picture [I: the same picker as every boot].

### 2.4 Phases

| Phase | Runs in | Picture | Input needed |
|---|---|---|---|
| A. Prepare (installer app) | the running daily installation, booted from the USB or from internal C′ | the daily Vermilion desktop [V] | the owner: open the app, accept the licence, **pick the volume "Ryzentosh"**, enter the password |
| B. Installer phases (1–3 restarts) | macOS installer environment from the test container's Preboot, via the dev EFI | **IONDRV/GOP if rung 0b holds [I]**, otherwise dark | at each restart: check that the picker highlights **"macOS Installer"** / **"Ryzentosh"** and let it start after 5 s; otherwise none [I: the phases are unattended] |
| C. First boot, Setup Assistant | Ryzentosh via the dev EFI | same as B | account creation (§5) |

Phase A (owner at the Mac, Orchestrator over ssh). `startosinstall` in 25G241 rejects `--volume` (prints its usage, with
or without `--nointeraction`) [V, 2026-12-06], so phase A is Apple's installer app,
`/Volumes/Ryzentosh-Installer/Install macOS Tahoe.app`:

- **Before opening it (Orchestrator):** `diskutil info /Volumes/Ryzentosh` must show volume UUID
  `683623C6-56FE-40FD-A870-AFB58444E3B3` in container `1D582BDF-…`. Anything else: stop.
- **Free space on the boot volume:** the app wants about **17.7 GB free on the daily (boot) volume** even when the target
  is another volume [V: it refused at 17.2 GB, "additional 448.3 MB needed"]. Free space only by deleting caches the
  Orchestrator names (2026-12-06: the Go build cache, 1.3 GB, gave 18.4 GB). Never delete user files for it.
- **Disk pick (owner):** "Show All Disks" if needed, then pick **"Ryzentosh"** (the empty one, about 274 GB available).
  **Never "Macintosh HD"** (that would reinstall the daily installation) and never "Ryzentosh-Installer". Read the name
  under the selected disk before pressing Continue.
- The installer creates the System/Data group in the target and that container's own Preboot, Recovery and VM [I:
  standard behaviour; the result is read with `diskutil apfs list 1D582BDF-95B2-462C-9C94-DF527C9F2826` after phase A].
- The prepare phase tries to bless the target as the startup disk. `DisableVariableWrite` refuses runtime `SetVariable`
  calls with the non-volatile attribute, from the start of `boot.efi` on [I, OpenCore source per the review]; evidence:
  `phxfb-squat` survives every boot although the squatter removes it in the kernel [V/O]. So the bless doesn't change
  OpenCore's default. The dev EFI finds the installer entry anyway: it is the only one it lists (§3).
- **No restart without F8 between O3 (stage) and the end of the prepare phase.** Until the prepare phase has written the
  installer entry, the test container has nothing bootable, and the dev EFI's fallback would show auxiliary entries and
  start the daily Recovery after 5 s (§3, "zero entries"). If the Mac restarts by itself in that time: F8 → USB.
- **Pre-restart check (Orchestrator):** when the app finishes preparing and shows its restart countdown, check read-only
  that the test container now has a Preboot volume holding `683623C6-56FE-40FD-A870-AFB58444E3B3/com.apple.installer/boot.efi`
  (or another `com.apple.installer` folder in that container) [I: where the installer stages; this check turns it into V].
  If it's absent: the owner holds F8 at the restart and picks the USB; stop and report. Never an erase-install.
- The app restarts the Mac by itself after the prepare phase. The agents run on the Dell, so they don't stop;
  the Orchestrator watches `tailscale ping` / ssh and reads the Mac again after the installation. The owner has O5 to O7
  on their phone (this file on GitHub) before phase A starts.

What the internal picker shows: normally **one entry**, "macOS Installer" (during the installation; its name comes from the
`com.apple.installer` folder [V, 1.0.8 `BootEntryInfo.c`]) or "Ryzentosh", with a 5 s countdown. Anything else is a
deviation: "Macintosh HD" (the hiding failed, **never**), Recovery entries or "UEFI Shell" (the zero-entry fallback or
Space was pressed, **never**). ("Reset NVRAM" can't appear: `ResetNvramEntry.efi` isn't loaded.) Limine and the USB stick aren't listed any more; they are in the F8 menu. **Don't hold Shift
during the countdown or while picking:** that boots Safe Mode [V, OpenCore hotkey source per the review]. Don't press
Space (shows the auxiliary entries) or Ctrl.

### 2.5 Firmware and T2 side effects [I]

The installer for a MacPro7,1 SMBIOS may stage a bridgeOS/firmware update. There is no T2, and `BlacklistAppleUpdate` is
on [V, config]. The daily installation went through the same installer type. Expected: nothing happens. If the installer
stops with a firmware error: stop, collect `/var/log/install.log` from the test container (§7), no workaround.

## 3. Boot selection: USB = daily, internal = dev

| Fact | Mark |
|---|---|
| Owner (2026-12-05/06): internal `EFI/OC` is BIOS boot #1 and boots only the dev installation; the daily "Macintosh HD" boots with F8 → USB | V (DECISIONS "Boot roles"; owner's approval message) |
| `RequestBootVarRouting` true: OpenCore keeps its boot variables under its own GUID (`OCBtOrder`, `OCBt####`), seen by macOS as `8BE4DF61…:BootOrder`/`Boot####`. **One default for both EFIs** | V config; names from the OpenCore source per the review |
| `BootOrder` = `0080`, `Boot0080` = "Macintosh HD": a device path to the partition `C3F0D09D-…` (start sector 1743806464) and the daily Preboot's `boot.efi` | V (read-only `nvram`, 2026-12-06 19:38, Orchestrator) |
| `DisableVariableWrite` true in both trees: macOS can't commit non-volatile NVRAM writes | V config; behaviour I (§2.4) |

Normal operation after the installation:

1. **Daily:** F8 → USB "BIOS" → its picker shows "Macintosh HD" (the default) and boots it after 10 s. Unchanged.
2. **Dev:** power on or restart without F8 → internal dev EFI → its picker lists only "Ryzentosh" and **boots it after
   5 s by itself**. Remote and agent restarts of the dev installation come back without the owner.
3. **Linux:** F8 → "Limine" (firmware entry `Boot0000`, `HD(1,GPT,63F7967D-…)/\EFI\limine\limine_x64.efi`; also `Boot0001`
   "UEFI OS" = `\EFI\BOOT\BOOTX64.EFI`, which is Limine) [V: the Ryzentosh's own `efibootmgr -v`, bridge 0001,
   2026-11-27; the owner has since moved OpenCore first, which reorders but doesn't delete entries. Re-check at O7]. The
   Dell's `efibootmgr` lists the Dell's own firmware and says nothing about this machine. The dev EFI no longer lists
   Limine.
4. **O2 (Orchestrator, read-only, before phase A and after O7):** read `BootOrder`/`Boot0080` and check that it still names
   "Macintosh HD" on the partition `C3F0D09D-…`, and that both `.contentVisibility` files are present and byte-exact
   (§2.3). Repeat after any daily update or Preboot change. No owner action.
5. **Daily updates** (off; if ever enabled): their restarts would land on the dev EFI, where the daily entries are hidden.
   Hold F8 → USB at each update restart.
6. The dev EFI has `AllowSetDefault` false, so nothing picked there can move the default. In the USB picker
   `AllowSetDefault` is still true (separate proposal #23; the USB stays untouched): **never press Ctrl, `=` or `+` while
   picking in the USB picker, and never use Ctrl+Enter there to get the autostart**: it would move the shared default
   to Ryzentosh and the USB would autostart it through VermilionBoot. Undo is Ctrl+Enter on "Macintosh HD" there.
7. **No agent-set BootNext** (ADR-0006; it would need `RequestBootVarRouting` off, an owner decision).

**How the autostart works without touching the shared default** [V: OpenCore 1.0.8 source, tag `1.0.8`
(6fe4d15), `Library/OcBootManagementLib`; read 2026-12-06]:

1. `OcRunBootPicker` with `ShowPicker` true calls `OcScanForBootEntries`. It first creates the entries named in
   `BootOrder` (`0080` = Macintosh HD), then walks the filesystems in the firmware's handle order and adds the blessed entry
   of every filesystem that has none yet (`BootEntryManagement.c`, `OcScanForBootEntries`).
2. **The default is the first entry that gets registered** and isn't a tool or system entry (`RegisterBootOption`:
   "If no options were previously found … this is the default one"). The highlight and the timeout go to that entry
   (`BuiltinPicker.c`).
3. An entry hidden by `.contentVisibility` (`RZTEST:Disabled`) is **never registered**: `AddBootEntryOnFileSystem` returns
   `EFI_UNSUPPORTED` before registration ("Discarding disabled entry by visibility"). So the `Boot0080` entry doesn't
   become the default; the default falls to the **first listed** entry. The Orchestrator's expectation holds: [V].
4. With `HideAuxiliary` true, recoveries are discarded before registration (path type `com.apple.recovery.boot`, and the
   APFS-recovery branch is skipped), and so is Time Machine; the UEFI Shell tool is auxiliary and tools are never default.
   The installer entry is a `boot.efi` path, type macOS, so it is **not** hidden [V].
5. `ScanPolicy` `0x80103` drops every filesystem that isn't on an APFS partition (by GPT type GUID) on an NVMe device
   (by the device path) before any entry is made (`InternalCheckScanPolicy`, `PolicyManagement.c`) [V]. Left: the two APFS
   containers. Daily container: Macintosh HD hidden, its Recovery hidden. Test container: the installer entry, later
   Ryzentosh, its Recovery hidden. The scratch volume and the empty data volume have no blessed booter [I].
6. Result: **one listed entry, and it is the target, in both phases.** During phase B, if the installer leaves two target
   entries at once (installer folder plus a half-installed system) [I], the first one starts; the owner watches every phase-B
   restart anyway (O5) and can stop the timer with an arrow key.

**Zero entries (the one unsafe case)** [V, `OcBootManagementLib.c` `OcRunBootPicker`]: if the scan finds no entry while
`HideAuxiliary` is on, OpenCore re-scans with auxiliary entries shown **and keeps the timeout**, so **the daily Recovery**
would start after 5 s (`Boot0080` is processed first, and once `HideAuxiliary` is off the hidden daily entry's APFS
recovery is added). That happens only when the test container has nothing bootable: between the stage (O3) and the end
of the prepare phase, after an installer failure that removed its folder, or after §6.B. After a failed install,
**every power-on without F8 boots the daily Recovery until another tree is staged.** A Recovery writes nothing by itself,
but it isn't the target and breaks the "never Recovery" rule. Mitigations: no restart without F8 in that gap and the
pre-restart check (§2.4), the stop rule (§8), and §6.B stages another tree before the container goes. Decided by the
Orchestrator 2026-12-06: one stage, no `Timeout` 0 window.

Firmware handle order isn't known for this machine (the saved OpenCore logs have no `OCB:` scan lines), so the plan doesn't
rely on it: with the ESP and the USB excluded there is nothing that could come before the target.

**Booting candidates for later GPU rungs:** a GPU candidate is the dev EFI plus our kext or property, staged on internal
with the lock (efi-stage), rolled back to the dev EFI. The daily installation is never affected (it boots from the USB).
The earlier "(ii) per-installation Kernel Flags" idea (booting the test installation through a Vermilion EFI) is obsolete
with two separate trees.

## 4. Isolation: what is separate, what stays shared

| Thing | Separate? | Notes |
|---|---|---|
| System, Data, Preboot, Recovery, VM volumes | **separate** (own container) | V for the container; the volumes come from the installer [I] |
| Auxiliary KC, kext approvals, LaunchDaemons, WindowServer preferences, user accounts | **separate** (on the test container's Data and Preboot) | I (they live on the booted group's volumes) |
| `local.phxboot`, Vermilion's auxiliary kext, `/Library/GPUBundles` | **absent** from the dev installation | nothing of Vermilion is installed there |
| **OpenCore tree and config.plist** | **separate**: internal = dev EFI, USB = known-good | new with the permanent layout. A broken dev candidate affects only internal boots; F8 → USB stays the way to the daily installation |
| **ESP** | **shared** with Linux (and with OpenCore's internal tree) | OpenCore writes only `EFI/OC*`; Linux files never touched |
| **Firmware NVRAM** | **shared** | `phxfb-squat`, OpenCore's default (`Boot0080`), firmware boot entries. Non-volatile writes from macOS in either installation aren't committed [V config, I behaviour]. Pre-boot writes (Ctrl+Enter in the USB picker, Reset NVRAM) affect both. **Never Reset NVRAM** |
| **SIP / AMFI state** | per tree, **identical values, unchanged** | `csr-active-config` 0x0A03 and AMFIPass in both trees [V] |
| **GPU** | **shared hardware** | a test that leaves the GPU in a bad state can carry over a **warm** restart. Rule: after a failed GPU test, **power off fully** (hold the power button, wait 10 s) before booting the daily installation [I] |
| **The SSD** | **shared** | **The daily Data volume is mounted automatically, read-write, in the dev installation and in the installer environment** (FileVault off), and Spotlight and fseventsd write there [I]. Root in the dev installation (SIP relaxed, `0x2`) can also write the daily container, the ESP and the Linux partition. Mitigations: at O7 the Orchestrator writes `<mount>/private/etc/fstab` (root:wheel 0644) on the dev installation's Data volume (offline, from the daily installation) with `UUID=<vol> none apfs rw,noauto` lines for every volume of the daily container `165E0022-…` (taken from `diskutil apfs list 165E0022-E2FF-4ED0-A8F3-666021660DE2` at that time), so later dev boots don't mount them; the driver never writes storage (ADR-0001 rule); test scripts never mount other volumes. **Not covered:** the installer phases and the first boot. **A limit, not a wall** |
| Bluetooth pairing, Wi-Fi | shared hardware, separate keychains | don't pair devices in the dev installation; use the wired keyboard and mouse |
| BIOS settings, ESP files outside `EFI/OC*` | shared | never touched (Limine, Linux) |

**What a broken test can still do to the daily installation:** (1) leave the GPU hung until a full power-off; (2) as root
or as a kernel bug, write to other partitions (prevented only by discipline and code rules); (3) through Ctrl+Enter in the
USB picker, move the default (the dev EFI can't); (4) touch files on the daily Data volume if the fstab lines are missing.
It **can't** change the USB tree, the daily installation's auxiliary KC, approvals, LaunchDaemons or WindowServer settings
(with the fstab lines and no deliberate mount), or commit NVRAM writes from macOS.

## 5. Graphics in the dev installation before our driver works

- **Not the Vermilion stack.** It needs the auxiliary kext, the `phxboot` daemon and VermilionBoot's squat; Decision 6
  keeps Vermilion out of non-Vermilion boots.
- **GOP framebuffer through IONDRV** is the target: the dev EFI has no squatter, and IONDRV is in the system KC
  [V, ADR-0001]. **Never observed on this card under 25G241** [V, ADR-0001]; Vermilion's notes describe a registered
  firmware framebuffer before the squat existed [O]. This is rung 0b, and the installation is its first run.
- **Login and kext approval:**
  - With a picture: Setup Assistant on the screen. Local admin account, **no Apple ID**, no FileVault, no Location
    Services, no analytics, automatic updates **off** (macOS stays on 25G241). Kexts: with `0x200`
    (`CSR_ALLOW_UNAPPROVED_KEXTS`) the user-approval prompt for `/Library/Extensions` kexts is expected to be skipped [I];
    otherwise the approval happens in System Settings on this screen.
  - **Without a picture (fallback):** the installer phases need no input [I]. The owner can't tell "installing" from
    "Setup Assistant waiting" from "hung", so the end criterion is time: **90 minutes after the last picker (autostart) with no
    return to the picker**, hold the power button. This can interrupt writes in the test container and on the daily Data volume,
    which is mounted read-write in these phases (§4); the next daily boot report is checked for APFS errors. Then boot the
    daily installation (F8 → USB) and check read-only: `/var/log/install.log` on the dev installation's Data volume (did
    it finish?) and whether `/var/db/.AppleSetupDone` is absent. If the install didn't finish: stop, evidence to the PR.
    Otherwise, from the daily installation, create the account offline on that Data volume: a local admin user in the
    offline directory node, the Setup-done marker and auto-login (Orchestrator, writes **only** to the test container,
    owner-approved as part of this plan) [I: standard offline technique, exact commands written and reviewed before use].
    Kext approval without a picture relies on `0x200` [I]; if that isn't enough, the GPU work stops at rung 0b with the
    evidence. **No** new SIP/AMFI change and no Vermilion stack as a way round it.
- **Evidence from the dev installation:** install the control-plane boot reporter there (LaunchAgent,
  `tools/launchd/install-boot-report.sh`, run in the dev installation or placed offline from the daily one). It writes to
  the test container; the daily installation reads it afterwards with a read-only mount (`diskutil mount readOnly <dev
  Data volume>`). Remote access to the dev installation (ssh/Tailscale as on the daily one) is the Orchestrator's call
  after the installation, not part of this plan.

## 6. Cleanup and removal

**A. After the installation (always):** **no rollback** of the internal tree: the dev EFI stays, and so do both
`.contentVisibility` files. The only cleanup:

1. Delete the scratch volume "Ryzentosh-Installer" (`DF643392-B2BC-48DC-B4D5-6661DEA53F9B`) with `diskutil apfs
   deleteVolume <its current diskNsM>`, taking the identifier from `diskutil info DF643392-B2BC-48DC-B4D5-6661DEA53F9B`
   right before and checking that it is in container `1D582BDF-…` and named "Ryzentosh-Installer". Nothing else in the
   test container is touched.
2. Write the fstab lines (§4).
3. Re-read `Boot0080` (O2) and confirm one daily boot via F8 → USB and one dev boot via the internal picker.
4. `EFI/OC.prev` (C′) stays on the ESP as a plain fallback until the next stage replaces it; `EFI/OC.bad` (the rung-1A
   tree from 2026-12-04) is the Orchestrator's to keep or remove.

**B. Remove the dev installation (owner decides, OWNER):**

1. Boot the daily installation (F8 → USB). Omarchy must be **shut down, not hibernated**.
2. Find the container by UUID: `diskutil apfs list 1D582BDF-95B2-462C-9C94-DF527C9F2826`; its physical store must be the
   partition `27E47CA1-…` at offset 616562688000. Anything else: stop.
3. `diskutil apfs deleteContainer <that container's current diskN>` (Orchestrator, owner-approved, guard
   `RYZENTOSH_OWNER_APPROVED=1`). The partition becomes free space [V: `man diskutil`]; OpenCore's pickers drop the entries
   by themselves; the fstab goes with it.
4. **Before step 3:** the Orchestrator stages another internal tree. With the container gone, the dev EFI would have zero
   entries and start the daily Recovery after 5 s (§3). Which tree is an owner decision then: a copy of the USB tree
   (b2b2252, Vermilion, autostarts "Macintosh HD" after 10 s, the daily boots without F8 again), or C′ (also Vermilion,
   the same 10 s autostart of "Macintosh HD"). After step 3: remove both `.contentVisibility` files from the daily Preboot
   (an empty-identifier tree ignores them anyway).
5. Optional, give the space back to Linux: bridge task draft
   [`bridge-drafts/0007-grow-linux-after-test-removal.md`](bridge-drafts/0007-grow-linux-after-test-removal.md)
   (grow the Linux partition to sector 1743806463, then `cryptsetup resize root`, then `btrfs filesystem resize max /`).
   It names partitions by PARTUUID and start sector and derives their numbers in Linux right before use. Not synced to
   the ESP.
6. Firmware NVRAM: nothing to undo; the default points at the daily installation.

## 7. Owner steps

| # | Step | Who | Time |
|---|---|---|---|
| O0 | ~~Reboot Omarchy after the resize~~: done 2026-12-04 | owner | — |
| O1 | ~~Approval~~: given 2026-12-06 ~19:40, with the permanent layout | owner | — |
| O2 | Orchestrator reads `BootOrder`/`Boot0080` (passed 2026-12-06 19:38) | Orch. | 1 min |
| — | Orchestrator: fetch and check the installer onto the scratch volume (done 2026-12-06: route 2 copied 18 GB onto the daily volume by Apple's path bug, removed; app assembled by route 2b); Lead builds the dev EFI (PR #25); Fable review; dry run | agents | 30–60 min, no owner |
| O3 | Orchestrator: take the lock, record PR #18's result, record the live tree's hash; **first** write both `.contentVisibility` files and byte-check them (C′ and the USB tree ignore them), **then** stage the dev EFI (once) and re-hash. Owner: confirm the BIOS order is internal first. The running daily boot (internal C′ or USB) isn't affected by the stage, so phase A needs no restart; **from here to the end of the prepare phase, any restart is F8 → USB** (§2.4) | owner + Orch. | 10 min |
| O4 | Orchestrator checks the target volume's UUID and the boot volume's free space (≥ 17.7 GB). Owner opens `/Volumes/Ryzentosh-Installer/Install macOS Tahoe.app`, accepts the licence, **picks "Ryzentosh"** (never "Macintosh HD"), reads the name, then Continue and the password. Orchestrator does the pre-restart check; the app restarts the Mac by itself after the prepare phase | owner + Orch. | 20–40 min [I] |
| O5 | At each restart (1–3 times [I]): the internal picker should list only "macOS Installer" (later "Ryzentosh") and start it after 5 s; do nothing. If it lists or highlights anything else: arrow key (stops the timer), move to the target, Enter; no target: power off, F8 → USB, report. **Never "Macintosh HD", never Recovery, no Shift/Ctrl/Space/`=`/`+`.** Report what the picker listed and what the screen shows after it (picture or dark: rung 0b's result). Dark: wait 90 min after the last picker with no picker return, then hold power (§5) | owner | 30–90 min, mostly waiting |
| O6 | Setup Assistant (if there's a picture): local account, no Apple ID, no FileVault, updates off | owner | 10 min |
| O7 | Full power-off; power on with F8: **check that the F8 menu lists "Limine" or "UEFI OS"** (don't pick it), pick the USB (daily). Orchestrator: fstab lines, delete the scratch volume, re-read `Boot0080` (§6.A). Then one restart without F8: the internal picker must list only "Ryzentosh" and start it after 5 s with no key pressed (the autostart check) | owner + Orch. | 15 min |
| O7′ | Only if dark at O5/O6: the offline account creation (approved with the plan), then one boot of "Ryzentosh" to check auto-login through the boot report | owner | 15 min |

Total owner time: about 1.5 to 3 hours, mostly waiting at O4/O5. Any power-on without F8 resumes the installation by
itself (autostart of "macOS Installer") [I]; to pause, power off and use F8 → USB.

## 8. Stop rules

- The installer isn't 25G241, or fails any of the three checks (Apple signature, TOC SHA-1 = catalog `Digest`, chunklist
  all-match): stop.
- The target isn't volume `683623C6-…` in container `1D582BDF-…`: stop.
- A picker that doesn't show "macOS Installer" / "Ryzentosh" after phase A: stop, boot F8 → USB, read
  `/var/log/install.log` in the test container read-only.
- An installer error screen or a restart loop: power off, F8 → USB, collect the logs, no workaround.
- Anything that wants to write to the daily container, the ESP outside `EFI/OC*`, NVRAM, or the Linux partition: stop.
  **The one approved exception** is the two `.contentVisibility` files in the daily Preboot (next to `boot.efi` and in
  the `0CE349F0-…` folder; permanent).
- Never route 2 (`installer -pkg -target`): its `postinstall` writes 18 GB onto the boot volume (§2.1). Stop if the route 2b
  checks fail (`codesign --no-strict`, the payload diff, or the 25G241 check).
- The installer app's disk list doesn't show "Ryzentosh", or the selected disk reads anything else: don't continue; quit
  the app and report. Never "Macintosh HD", never an erase-install.
- The boot volume has less than about 17.7 GB free: free space only by deleting caches the Orchestrator names; never
  user files.
- The daily goes black at idle during the window (§9): F8 → USB restart is allowed **before** the app starts preparing;
  once it prepares, wait for its own restart.
- One EFI stage for the dev EFI in this window. If it needs a fix, the fix is a new reviewed candidate, staged after the
  installation is finished or abandoned.
- "Macintosh HD" shows in the internal picker (the hiding didn't work): arrow key, move off it, pick the target, report it.
- The internal picker lists Recovery, "UEFI Shell" or anything but the target (zero-entry fallback or the scan policy
  didn't hold): arrow key to stop the timer; pick the target if it is listed, otherwise power off, F8 → USB, report.
- The F8 menu has neither "Limine" nor "UEFI OS" at O7: report it. Linux is still reachable through F8 → USB: the USB
  picker (`ScanPolicy` 0) lists the internal ESP's `EFI\BOOT\BOOTX64.EFI`, which is Limine. No fix in this window.
- O2 or a boot report finds a `.contentVisibility` file missing or not byte-exact: no restart without F8 until the
  Orchestrator has rewritten it.
- Never Reset NVRAM, never Safe Mode (don't hold Shift while picking), never Recovery from the internal picker.

## 9. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| The 25G241 package fails a check | no installation | downloaded and passed all three checks 2026-12-06; a different build is never used (pin) |
| IONDRV gives no picture (rung 0b fails) | blind Setup Assistant | offline account (§5); still evidence for ADR-0001 |
| The dev EFI autostarts the daily installation | daily boots without the squat: IONDRV, WindowServer stores settings, `phxboot` runs without VermilionBoot (Decision 6) | daily entry hidden and never registered (§2.3, §3 [V]); two hiding files, byte-checked, written before the stage; O5/O7 check what the picker lists; if it happens: power off, F8 → USB, report it |
| Zero entries in the dev EFI (test container has nothing bootable) | fallback lists auxiliary entries and starts a Recovery after 5 s | only in the O3-to-prepare gap, after a failed install or after §6.B: no restart without F8 in the gap; stop rule; §6.B stages another tree first (§3) |
| Default moved by Ctrl+Enter/`=`/`+` in the USB picker (e.g. to get the autostart) | the USB tree boots the dev installation through VermilionBoot, dark | autostart lives in the dev EFI instead; owner briefing; separate proposal #23; undo with Ctrl+Enter on "Macintosh HD" in the USB picker |
| Limine no longer in the dev EFI's picker | Linux only through F8 | firmware entry "Limine" [V 2026-11-27], re-checked at O7 |
| A `.contentVisibility` file is lost (a daily macOS update removes the one next to `boot.efi`) or unreadable | fail-open: the dev EFI autostarts the daily installation without the squat | two copies (leaf + `<UUID>` folder); updates off; O2 and the boot report check both; rewrite before any restart without F8 |
| A daily macOS update (if ever enabled) | its restarts land on the dev EFI, where the daily entries are hidden | hold F8 → USB at each update restart |
| Dev installation or installer writes to the daily Data volume (automount) | stray files or Spotlight indexes on the daily installation | fstab `noauto` from O7 on; installer phases and first boot not covered |
| GPU state carried over a warm restart | dark daily boot | full power-off after a failed GPU test |
| The daily (C′/Vermilion) goes black at idle during the window, with macOS still reporting the display online (`displaysleep` 0) [V, 2026-12-06; same symptom as 2026-12-01] | the owner can't see the installer app's disk list or the countdown | recovered by a restart via F8 → USB; do it before the app starts preparing; the agents watch over ssh |
| Installer app needs about 17.7 GB free on the boot volume [V] | the app refuses (it did at 17.2 GB) | free caches the Orchestrator names (Go build cache, 1.3 GB, 2026-12-06) |
| Route 2's `postinstall` path bug (`"${3}Applications"`) [V] | 18 GB copied onto the daily volume, which fills | route 2 dropped; route 2b only |
| Wrong disk picked in the installer app | "Macintosh HD" reinstalled | owner reads the name before Continue; stop rule |
| Root or kernel code in the dev installation writes other partitions | data loss outside the test container | code rules, no mounts of other volumes from test scripts; backups as today |

## 10. What this plan doesn't decide

- How kexts get into the dev installation's auxiliary KC (in that installation vs `kmutil` from outside): GPU Lead,
  Decision 1.
- Remote access and agents in the dev installation: Orchestrator, after the installation.

## 11. Review record

**2026-12-06, rewrite for the permanent layout** (Orchestrator's brief after the owner's approval): T-EFI → permanent
internal dev EFI (PR #25), no rollback to C′, hiding kept permanently, §6.A reduced to the scratch volume, §3 = USB daily /
internal dev, every disk reference by UUID or offset (the GPT entries were renumbered twice), the daily container now has
16.1 GB free, route 1 dropped, agents on the Dell (a Mac restart no longer stops them), Kernel Flags (ii) obsolete, the
internal auto-boot as a separate proposal. **Addendum the same evening (owner via the Orchestrator):** power-on must boot
Ryzentosh by itself, without moving the shared default. Designed into the same single stage from the OpenCore 1.0.8
source: `ScanPolicy` 0x80103, `HideAuxiliary` true, `Timeout` 5 (§2.3, §3), zero-entry case and Linux via F8 recorded.
Review of this rewrite and of PR #25 (claude-fable-5-2 / high, 2026-12-06): **"ready after small fixes"**, package unchanged
(sha_tree `f1ca76dc…53bc53` reproduced). Applied: the hiding file is fail-open under autostart, so two copies (leaf and
`<UUID>` folder), written and byte-checked **before** the stage, rechecked at O2 and in boot reports; `--rebootdelay 300`
plus a pre-restart check for the installer folder; zero-entry target named (the daily Recovery); Linux also via F8 → USB
picker, "UEFI OS" accepted at O7; bridge draft 0007 by PARTUUID/start sector; §6.B names the replacement trees; nits
(`RegisterBootOption`, no "Reset NVRAM" entry, Timeout-0 leftovers, arrow-key wording, daily updates need F8).

**2026-12-06 window facts (Orchestrator, docs only, no review needed):** installer verified (signature, TOC SHA-1, chunklist);
the target volume renamed "Ryzentosh"; `startosinstall` in 25G241 rejects `--volume`, so phase A is the installer app
with the owner's disk pick and needs about 17.7 GB free on the boot volume; route 2 dropped (Apple's `"${3}Applications"`
path bug copied 18 GB onto the daily volume), route 2b used; `codesign --no-strict` plus a payload diff; black-at-idle
risk on the daily during the window.

**Earlier passes (claude-fable-5-2 / high), all applied:** fff26a4 "not yet" (OpenCore's default was already set; `Timeout
0` alone doesn't stop an Enter on the preselected daily entry; plus 8 should-fix, 7 nits); cac4c3d "ready after small
fixes" (byte check of `.contentVisibility`, cursor rule, route 2 refusal, fstab path, nits); delta cac4c3d..ff2e8e6 "ready
after small fixes" (route 2b, one stage per window, `OC.bad`); final ff2e8e6..cafd5c7 "ready for the owner" (two
fail-safe wording fixes applied in 455d8db). The §2.1 catalog table was re-verified by the reviewer against Apple's
catalog. Confirmed by the reviewer: OpenCore refuses to chainload itself, so F8 is the only way to the USB tree.
