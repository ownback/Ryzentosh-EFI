# RB-TEST-INSTALL: a separate macOS 26.7.1 installation for GPU driver tests

Status: **plan, waiting for the owner's approval. Nothing is installed on Ryzentosh-Test, nothing is staged.**
Author: Ryzentosh-EFI Lead (claude-opus-5-5 / high), 2026-12-04. Review: claude-fable-5-2 / high at fff26a4, "not yet"
(2 blocking, 8 should-fix, 7 nits); all applied in the next commit (see §11). Request: owner 2026-12-04 "Yes plan the test install"
(Ryzentosh-GPU ADR-0001, owner point 2 / Q6, draft PR ownback/Ryzentosh-GPU#19). Owner addition the same day: "Shouldn't we
do this externally? Like boot into linux to resize?" That became Option L, and it is done (§1).

Legend: [V] verified here (how is given), [I] inferred, [O] from Vermilion's source or notes (study only, read for
coexistence, nothing copied), **OWNER** = an owner-only step.

## 0. Summary

- **Where:** the separate APFS container `disk6` on the new partition `disk0s5` (276.3 GB), created from space taken off the
  Linux partition (Option L, done 2026-12-04). It gets its own Preboot, Recovery and VM volumes. 25G241 plus the KDK and
  developer tools needs about 35 GB, so the size is ample.
- **How:** `startosinstall --volume` from the running daily macOS. The copy phase runs with today's picture. For the
  installer's restarts and the first Setup Assistant, the internal ESP temporarily holds a **test-install EFI (T-EFI)**: the
  live tree minus the three Vermilion kexts, with `Timeout 0` and `AllowSetDefault` false, and the daily entry hidden from
  that picker (owner choice, §2.3). Without `VermilionBoot`, nothing squats the framebuffer category, so IONDRV can show the
  GOP picture [I]. That is exactly ADR-0001 rung 0b, so the installation also answers rung 0b. While the T-EFI is staged,
  the daily installation boots **only** with F8 → USB known-good.
- **Default:** OpenCore's default is **already** "Macintosh HD" on the daily partition [V, `OCBtOrder`/`Boot0080`]. The
  T-EFI can't move it (`AllowSetDefault` false), and macOS can't write it (`DisableVariableWrite`). The plan proposes the same
  `AllowSetDefault` false for the daily and USB trees. No BootNext.
- **If IONDRV shows no picture:** the installer phases still finish on their own. The account is then created offline from
  the daily installation (§5, fallback). No Vermilion stack goes onto the test installation.
- **Open before the start:** `softwareupdate --list-full-installers` lists **no installers** today [V]. disk1 has only
  about 30 GB free, under the 40 GB threshold, so **today the installer has to come as Apple's `InstallAssistant.pkg` onto
  a scratch volume in disk6 (route 2, an owner decision, [I] until checked)** (§2.1).

## 1. Where: Option L (done) vs the same container (fallback only)

### Facts [V]

| Fact | Source |
|---|---|
| disk0 1.0 TB GPT: s1 ESP 2.1 GB · s2 Linux 614.4 GB · **s5 APFS container disk6, 276.3 GB** · s3 APFS container disk1 (daily), 107.4 GB | `diskutil list physical`, 2026-12-04 after the resize |
| s5 starts at byte 616562688000 (= 588000 MiB, the new end of p2) and ends exactly where s3 starts (892828909568). Sectors 1204224000 to 1743806463 | `diskutil info disk0s5` |
| disk6: one empty volume "Ryzentosh-Test" (disk6s1, no role, 676 KB), 276.1 GB not allocated, FileVault off | `diskutil apfs list disk6` |
| disk1 (daily): 77.3 GB in use, **30.1 GB not allocated** (it moves: 36.4 GB earlier the same day) | `diskutil apfs list disk1`, 2026-12-04 evening |
| s2 type GUID 4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709 (Linux root x86-64, Discoverable Partitions Spec); LUKS2 aes-xts, 16 MiB header → btrfs | `diskutil info disk0s2`; bridge 0002 outputs |
| Bridge 0002 Step B (owner yes, backup confirmed): `swapoff` → `btrfs filesystem resize -260G /` → `cryptsetup resize root --size 1196425216` → `parted resizepart 2 588000MiB` → `swapon` → scrub. p2 = 2049–588000 MiB, btrfs 569.5 GiB, about 460 GiB used (82 %). SMART clean, device stats 0, scrub clean, `resume_offset` unchanged, `limine.conf` untouched | control-plane `logs-local/bridge/0002-disk-resize/{log.txt,DONE,recheck-20261204.txt}` |
| Omarchy rebooted fine after the resize (owner confirmed, 15:58) | control-plane STATE 2026-12-04 |

### Comparison

| | **Option L: own container (done)** | Same container, new volume group (fallback) |
|---|---|---|
| Space | 276.3 GB | 30.1 GB free, shared with the daily installation's growth |
| Fits 25G241 + KDK + tools (~35 GB, below) | yes, about 240 GB spare | **no** (30.1 GB free); a full container would hurt **both** installations |
| Preboot / Recovery / VM | own | **shared** with the daily installation: the installer writes into the daily Preboot and Recovery |
| A broken test fills the disk | only disk6 | disk1, so the daily installation too |
| Removal | delete the container; optionally give the space back to Linux (§6) | `deleteVolumeGroup`, then clean the shared Preboot by hand [I] |
| Cost | a Linux shrink (done, with backup) | none |

The same container stays only as a note, in case disk6 ever has to go before the GPU work is done.

### Space needed

| Item | Size | Mark |
|---|---|---|
| System volume 25G241 | 12.6 GB (the daily one) | V |
| Data after Setup Assistant, no user files | about 5 GB | I |
| Preboot + Recovery | 2.8 + 1.5 GB (the daily ones) | V |
| VM (swap; `HibernateMode` None) | 0 to about 4 GB | I |
| KDK 26.7.1 25G241 | 2.0 GB | V (`du` of the installed KDK) |
| Command Line Tools / Xcode as installed today | 1.9 / 4.4 GB | V (`du`) |
| Logs, test builds, boot reports | under 5 GB | I |
| **Total** | **about 35 GB** | I |

The installer app is about 17 GB [I], and while a package is expanded the package and the app can both exist for a
while. **Stop threshold:** re-check `diskutil apfs list disk1` right before the fetch. Route 1 (§2.1, `softwareupdate`,
which can only write to the booted volume's `/Applications`) runs only with ≥ 40 GB free on disk1. **Today disk1 has
29.7–30.1 GB free, so route 2 applies.** The app and the scratch volume are deleted in §6.A.

## 2. How to install without a picture during the installer phases

### 2.1 The installer [V: none listed]

`softwareupdate --list-full-installers` printed the header and **no installers** (2026-12-04; no MDM, automatic updates
off). Why is open [I]: Apple's catalog may no longer offer 26.7.1 to this machine. Ways to get it, in order:

1. `softwareupdate --fetch-full-installer --full-installer-version 26.7.1` (Orchestrator, after the plan is approved;
   downloads about 17 GB to `/Applications`).
2. **Route 2** (needed when Apple doesn't serve route 1, or when disk1 is under 40 GB free, which is the case today):
   - Create one scratch APFS volume "Ryzentosh-Installer" in disk6 (`diskutil apfs addVolume <disk6> APFS
     Ryzentosh-Installer`; a write to disk6 only).
   - Download Apple's own `InstallAssistant.pkg` for 25G241 from Apple's CDN **to that volume** (about 17 GB), and check it
     with `pkgutil --check-signature` (Apple Software). Third-party installer mirrors: no.
   - Read-only check first: `installer -volinfo -pkg <pkg>` must list the scratch volume as a target. Then
     `installer -pkg <pkg> -target /Volumes/Ryzentosh-Installer` puts the app at
     `/Volumes/Ryzentosh-Installer/Applications/Install macOS Tahoe.app` [I: unverified]. **Stop** if the package refuses
     the target.
   - Phase A then runs `startosinstall` from that path.
   - **OWNER** decides whether to use route 2 (O1a).
3. Check before use: the app's `Contents/SharedSupport` metadata names build **25G241**. Any other build: stop (macOS is
   pinned).

### 2.2 Why the daily EFI can't be used for the installation [V/O]

- The live config has `VermilionBoot` [V, `efi-state.yaml`], and NVRAM `phxfb-squat=1` is set [V, `nvram`].
- `PhxFBSquatter::probe` returns NULL if `-phxbringupoff` is in the boot-args, if `phxfb-squat` is absent, or if its
  in-kernel removal of the variable is refused ("STILL SET"). Otherwise it takes `IOFramebuffer` at score 30000, ahead of
  IONDRV (20000). The source describes one boot per arming. Here every boot squats, because the firmware copy survives
  (macOS can't commit the delete) [O: Vermilion source `phx_classes.cpp`, 2026-11-20; that the installed binary matches it
  is not checked]. None of this matters to the T-EFI, which doesn't load the kext.
- The kext is injected for **every** volume OpenCore boots: installer phases, Recovery, a second installation. In those boots
  there is no auxiliary KC with `PhxAMDFB` and no `phxboot` daemon. So the screen stays dark after the kernel takes over
  (ADR-0001 [O], consistent with the source).
- `boot-args` and `csr-active-config` are in `NVRAM/Add` and `NVRAM/Delete`, so they are global and set by the config at
  every boot [V, config]. A boot-arg in the config changes the daily boots too.

### 2.3 The test-install EFI (T-EFI)

Built by the Lead as a normal Ryzentosh-EFI candidate and staged by the Orchestrator with the lock (`tools/efi-stage`, dry
run first). **Base:** the tree that is on internal at stage time (today C′ of PR #18; the live boot-args already differ
from main). **When:** only after PR #18's lock is released, because `efi-stage` overwrites `EFI/OC.prev`, which is #18's
rollback target.

| Change vs the base tree | Why |
|---|---|
| Remove `VermilionBoot`, `VermilionTrust`, `VermilionAudio` from `Kernel/Add` and `Kexts/` | Decision 6: no Vermilion code in a boot that isn't Vermilion's. No squatter, so IONDRV can attach. VermilionTrust only allow-lists Vermilion's cdhashes, and VermilionAudio is inert without the daemon [V, KEXTS.md] |
| `Misc/Boot/Timeout` 10 → **0** (the timer is off; the picker waits) | No automatic boot while the T-EFI is staged [V, OpenCore source per the review] |
| `Misc/Security/AllowSetDefault` true → **false** | Ctrl+Enter or a held `=`/`+` key while picking would otherwise make "macOS Installer" or "Ryzentosh-Test" the default for **all** EFIs (the default is one NVRAM variable) [V, OpenCore docs per the review] |
| **Owner choice:** hide the daily entry in this picker: `Misc/Boot/InstanceIdentifier` = `RZTEST` in the T-EFI, plus one file `.contentVisibility` with the line `RZTEST:Disabled` next to the daily installation's `boot.efi` in its Preboot (written by the Orchestrator, removed in §6.A). **Byte check before the O3 restart:** `xxd` of the file must show exactly `RZTEST:Disabled` plus an optional LF. A file with only `Disabled` would hide the daily entry in **all three** EFIs, and Linux can't write APFS to undo it | The picker's cursor starts on the default entry whatever the timeout, and in the T-EFI that is "Macintosh HD": **one Enter would boot the daily installation without the squat.** With the instance-scoped file, only the T-EFI hides it. An instance with an empty identifier (the daily tree: `""`) ignores lines with a colon, so the daily EFI still shows the entry [V: OpenCore source/docs per the re-check]; the USB tree's identifier is read before staging. With updates off, the file next to `boot.efi` survives (macOS updates remove non-Apple files there; `<Preboot>/<UUID>/.contentVisibility` is the documented alternative) |

Nothing else changes: same `SecureBootModel` (Disabled), same `csr-active-config` (0x0A03), same AMFIPass, same
boot-args, same `DisableVariableWrite`, `RequestBootVarRouting`, `ScanPolicy` 0. **No new SIP/AMFI change.**
`phxdebug=1` stays in the boot-args: without VermilionBoot nothing reads it [I].

**Rule while the T-EFI is staged:** the daily installation ("Macintosh HD") is **never** chosen in the T-EFI's picker. It
boots only with F8 → USB "BIOS" (known-good, Vermilion picture). Reason: Decision 6. IONDRV would take the card in the daily
installation, WindowServer would store settings for it, and `local.phxboot` would run without VermilionBoot. `Timeout 0`
only removes the automatic boot. Hiding the entry (owner choice above) removes the most likely wrong pick, but the cursor
then starts on the first listed entry, which may be Limine or a Recovery. So **in every case: look at the highlighted
entry, move to the target, then press Enter.** If the owner declines the hiding, the preselected entry is "Macintosh HD"
itself.

The internal ESP stays "BIOS boot #1" (precondition checked at O3: the owner confirms the BIOS order; if it were USB-first,
the restarts would boot the daily installation from the USB and the installation would simply not proceed, which is
harmless). Every restart during the installation therefore lands on the T-EFI's picker, which is
drawn by OpenCore through GOP before any kernel runs, so it has a picture [I: same picker as every boot today].

### 2.4 Phases

| Phase | Runs in | Picture | Input needed |
|---|---|---|---|
| A. Prepare (`startosinstall`) | the running daily installation (booted from the USB known-good, see O3) | today's Vermilion desktop [V] | none (command line) |
| B. Installer phases (1–3 restarts) | macOS installer environment from disk6's Preboot, via the T-EFI | **IONDRV/GOP if rung 0b holds [I]**, otherwise dark | at each restart: pick **"macOS Installer"** / **"Ryzentosh-Test"** in the picker; otherwise none [I: the phases are unattended] |
| C. First boot, Setup Assistant | the new installation via the T-EFI | same as B | account creation (§5) |

Phase A command (Orchestrator, owner present, after approval; with route 2 the app path is
`/Volumes/Ryzentosh-Installer/Applications/Install macOS Tahoe.app`):

```
sudo "/Applications/Install macOS Tahoe.app/Contents/Resources/startosinstall" \
  --volume /Volumes/Ryzentosh-Test --agreetolicense --nointeraction --rebootdelay 60
```

- `--volume` installs into the given volume. On a volume in its own container the installer creates the System/Data
  group and that container's own Preboot, Recovery and VM [I: standard Intel behaviour; the resulting volume names are read
  with `diskutil apfs list` after phase A].
- The prepare phase tries to bless the target as the startup disk. `DisableVariableWrite` refuses runtime `SetVariable`
  calls that carry the non-volatile attribute, from the start of `boot.efi` on, so the installer's `boot.efi` is covered
  too [I, OpenCore source per the review]. Evidence that deletes from macOS don't reach the firmware: `phxfb-squat`
  survives every boot although the squatter removes it in the kernel [V/O]. So the bless doesn't change OpenCore's default,
  and the owner picks the installer entry by hand. The T-EFI waits (`Timeout 0`).
- `startosinstall --usage` may not list `--volume` or `--nointeraction`; in recent releases they aren't printed although
  they're accepted [I, reviewer's memory; no installer present to check]. **Stop rule:** if `startosinstall` refuses
  `--volume`, stop. Never `--eraseinstall`, and never pick a target in a GUI installer.
- `--rebootdelay 60` restarts the daily installation by itself after the prepare phase. Every agent thread stops with it.
  So the Orchestrator has all Leads save first, and the owner has steps O5 to O7 on their phone (this file on GitHub)
  before phase A starts.

What the T-EFI picker will show (so the owner knows what to pick): "macOS Installer" or "Ryzentosh-Test" (the target);
"Macintosh HD" unless hidden (**never**); two Recovery entries that look alike (**never**); the UEFI Shell or other tools
if configured; Limine/"EFI" for Linux; the USB stick. **Don't hold Shift while picking:** that boots Safe Mode
[V, OpenCore hotkey source per the review].

### 2.5 Firmware and T2 side effects [I]

The installer for a MacPro7,1 SMBIOS may stage a bridgeOS/firmware update. On this machine there is no T2, and
`BlacklistAppleUpdate` is on [V, config]. The daily installation went through the same installer type. Expected: nothing
happens. If the installer stops with a firmware error: stop, collect `/var/log/install.log` from disk6 (§7), no
workaround.

## 3. Boot selection: the daily installation stays the default

| Fact | Mark |
|---|---|
| `ShowPicker` true, `Timeout` 10, `AllowSetDefault` true, `PickerMode` Builtin, `ScanPolicy` 0, `HideAuxiliary` false | V (repo config, main) |
| `RequestBootVarRouting` true: OpenCore keeps its boot variables under its own GUID (`OCBtOrder`, `OCBt####`), which macOS sees as `8BE4DF61…:BootOrder`/`Boot####` | V config; the variable names from the OpenCore source per the review |
| **OpenCore's default is set:** `BootOrder` = `0080 0080`, and `Boot0080` = "Macintosh HD", a device path to partition 3 (the daily container) and the daily Preboot's `boot.efi`. Same value in four boot reports since 1 Dec | V (`nvram 8BE4DF61-93CA-11D2-AA0D-00E098032B8C:BootOrder` / `:Boot0080`, read-only, 2026-12-04; reviewer and Lead) |
| `DisableVariableWrite` true: macOS can't commit non-volatile NVRAM writes at run time | V config; behaviour I (§2.4) |

Plan:

1. **O2 (Orchestrator, read-only, before phase A and after O7):** read `BootOrder`/`Boot0080` as above and check that it
   still names "Macintosh HD" on partition 3. No owner action. (The earlier draft's Ctrl+Enter step is dropped: it's not
   needed, and it's the action that could move the default.)
2. The T-EFI has `AllowSetDefault` false, so nothing picked during the installation can become the default. macOS
   can't change it either (the installer's bless, "Startup Disk" in either installation) [I, `DisableVariableWrite`].
3. **Proposed separately (a normal Ryzentosh-EFI change, Orchestrator + owner):** `AllowSetDefault` false in the daily and
   USB trees too. Then the default can't move by accident at all. Until then: **never press Ctrl, `=` or `+` while picking
   "Ryzentosh-Test"**; undo is Ctrl+Enter on "Macintosh HD".
4. Normal operation after the installation (daily EFI back on internal): the picker shows both installations, and after 10 s
   it boots "Macintosh HD". The test installation starts only when the owner picks it. **No agent-set BootNext** (ADR-0006;
   it would need `RequestBootVarRouting` off, an owner decision).
5. Telling them apart in the picker: the entry names come from the volume names, "Macintosh HD" vs "Ryzentosh-Test".
   No custom icons or labels are added.

**Booting the test installation later (GPU tests).** Through the daily EFI it boots dark: VermilionBoot squats and there is
no daemon (§2.2). Two ways, for the Orchestrator to choose. Both are outside this plan's approval:

- **(i) Candidate window, as for the installation:** the GPU candidate EFI (no Vermilion kexts, plus our kext or property,
  `Timeout 0`, `AllowSetDefault` false, the daily entry hidden as in §2.3) is staged on internal, and the daily installation uses F8 → USB during the window. Known mechanism (efi-stage +
  lock). It conflicts with "internal = daily" for the length of the window.
- **(ii) Per-installation Kernel Flags:** the test installation's own `Preboot/<UUID>/Library/Preferences/SystemConfiguration/com.apple.Boot.plist`
  carries `-phxbringupoff` (and, for rung 1, our gate boot-arg). The daily installation's copy of this file exists and has
  `"Kernel Flags" => ""` [V, read-only `plutil`]. **Not verified:** that boot.efi, started by OpenCore, adds these flags to
  the kernel's boot-args when NVRAM `boot-args` is also set [I]. If it holds, the test installation boots through the
  unchanged daily EFI with no squat. Check it once with a harmless flag and the boot report's `boot_args`. **But** all
  three Vermilion kexts would still be loaded in the test installation (VermilionBoot disabled by the flag), which
  conflicts with Decision 6 and with §5's "no Vermilion stack". So (ii) needs the GPU Lead's and the owner's agreement
  before it is used.

## 4. Isolation: what is separate, what stays shared

| Thing | Separate? | Notes |
|---|---|---|
| System, Data, Preboot, Recovery, VM volumes | **separate** (own container) | V for the container; the volumes come from the installer [I] |
| Auxiliary KC, kext approvals (`/Library/Extensions`, `/Library/KernelCollections`, SystemPolicyConfiguration db), LaunchDaemons, WindowServer preferences, user accounts | **separate** (on disk6's Data and Preboot) | I (they live on the Data/Preboot volumes of the booted group) |
| `local.phxboot`, Vermilion's auxiliary kext, `/Library/GPUBundles` | **absent** from the test installation | nothing of Vermilion is installed there |
| **OpenCore tree and config.plist** on the internal ESP | **shared** | one config for every volume: kexts, `DeviceProperties`, `csr-active-config`, boot-args. Hence the T-EFI windows (§2.3, §3 (i)) or Kernel Flags (§3 (ii)) |
| **Firmware NVRAM** | **shared** | `phxfb-squat`, OpenCore's default, firmware boot entries. Non-volatile writes from macOS in either installation aren't committed (`DisableVariableWrite`) [V config, I behaviour, §2.4]. Pre-boot writes (Ctrl+Enter, Reset NVRAM) affect both. **Never Reset NVRAM** |
| **SIP / AMFI state** | **shared, unchanged** | `csr-active-config` 0x0A03 and AMFIPass come from the config [V] |
| **GPU** | **shared hardware** | a test that leaves the GPU in a bad state can carry over a **warm** restart into the next daily boot. Rule: after a failed GPU test, **power off fully** (hold the power button, wait 10 s) before booting the daily installation [I] |
| **The SSD** | **shared** | **The daily Data volume is mounted automatically, read-write, in the test installation and in the installer environment** (FileVault is off on both), and Spotlight and fseventsd write there [I]. Root in the test installation (SIP relaxed, `0x2` unrestricted filesystem) can also write disk1, the ESP and the Linux partition. Mitigations: at O7, the Orchestrator writes `<mount>/private/etc/fstab` (root:wheel 0644) on disk6's Data volume (offline, from the daily installation) with `UUID=<vol> none apfs rw,noauto` lines for every disk1 volume (volume UUIDs stay out of git), so later test boots don't mount them; the driver never writes storage (ADR-0001 rule); test scripts never mount other volumes. **Not covered:** the installer phases and the first boot (Setup Assistant). **This is a limit, not a wall** |
| Bluetooth pairing, Wi-Fi | shared hardware, separate keychains | pairing keys are per installation; pairing in the test installation may disturb the daily pairing [I]. Don't pair devices there; use the wired keyboard and mouse |
| BIOS settings, ESP files outside `EFI/OC*` | shared | never touched (Limine, Linux) |

**What a broken test can still do to the daily installation:** (1) leave the GPU hung until a full power-off; (2) as root
or as a kernel bug, write to other partitions (prevented only by discipline and code rules); (3) through a mistaken
Ctrl+Enter in the daily or USB picker, change the default entry (undo: §3.3; the T-EFI can't); (4) through a mistaken EFI staging, break boots of both (the USB
known-good with F8 stays the way back, as today). Without the fstab lines it **can** touch files on the daily Data volume
(Spotlight and fseventsd, or any process there). With them, and with no deliberate mount, it doesn't change the daily
installation's auxiliary KC, approvals, LaunchDaemons or WindowServer settings. It can't commit NVRAM writes from macOS.

## 5. Graphics in the test installation before our driver works

- **Not the Vermilion stack.** It needs the auxiliary kext, the `phxboot` daemon and VermilionBoot's squat. The daemon is
  excluded by the request, and Decision 6 keeps Vermilion out of non-Vermilion boots.
- **GOP framebuffer through IONDRV** is the target: the T-EFI has no squatter, and IONDRV is in the system KC
  [V, ADR-0001 facts]. **Never observed on this card under 25G241** [V, ADR-0001]. Vermilion's notes describe a registered
  firmware framebuffer before the squat existed [O]. This is rung 0b, and the installation is its first run.
- **Login and kext approval:**
  - With a picture (rung 0b holds): Setup Assistant on the screen. Local admin account, **no Apple ID**, no FileVault,
    no Location Services, no analytics, automatic updates **off** (macOS stays on 25G241). Kexts: with `0x200`
    (`CSR_ALLOW_UNAPPROVED_KEXTS`) in `csr-active-config`, the user-approval prompt for `/Library/Extensions` kexts is
    expected to be skipped [I]. Otherwise the approval happens in System Settings on this screen.
  - **Without a picture (fallback):** the installer phases need no input [I]. The owner can't tell "installing" from
    "Setup Assistant waiting" from "hung", so the end criterion is time: **90 minutes after the last pick with no return to
    the picker**, hold the power button. This can interrupt writes on disk6 and on the daily Data volume, which is mounted
read-write in these phases (§4); the next daily boot report is checked for APFS errors. Then boot the daily installation (F8 → USB) and check
    read-only: `/var/log/install.log` on disk6 (did it finish?) and whether the Setup-done marker
    (`/var/db/.AppleSetupDone`) is absent. If the install didn't finish: stop, evidence to the PR. Otherwise, from
    the daily installation, create the account offline on disk6's Data volume: a local admin user in the
    offline directory node, the Setup-done marker and auto-login (Orchestrator, writes **only** to disk6, owner-approved as
    part of this plan) [I: standard offline technique, exact commands written and reviewed before use]. Then login happens
    without a screen. Kext approval without a picture relies on `0x200` [I]. If that isn't enough, the GPU work stops at
    rung 0b with the evidence. **No** new SIP/AMFI change and no Vermilion stack as a way round it.
- **Evidence from the test installation:** install the control-plane boot reporter there (LaunchAgent, from
  `tools/launchd/install-boot-report.sh`, run in the test installation or placed offline from the daily one). It writes its
  report to disk6, and the daily installation reads it afterwards with a **read-only** mount
  (`diskutil mount readOnly <disk6 data volume>`). There is no SSH (efi-and-boot.md); the plan doesn't add one.

## 6. Rollback: removing it completely

**A. Back to normal after the installation (always):** the Orchestrator restores the daily tree on internal
(`tools/efi-stage --rollback --apply`, then re-hash), removes the `.contentVisibility` file from the daily Preboot (if the
owner chose the hiding), deletes the installer app or the "Ryzentosh-Installer" scratch volume, re-reads `Boot0080` (§3),
releases the lock, and the owner confirms one normal boot ("Macintosh HD" default, Vermilion picture).

**B. Remove the test installation (owner decides, OWNER):**

1. Boot the daily installation. Check that OpenCore's default is "Macintosh HD" (`Boot0080`, §3). Omarchy must be
   **shut down, not hibernated** (its swapfile hibernation would resume against a changed partition table).
2. `diskutil apfs list` → note the container on **disk0s5** (check by partition offset 616562688000, never by disk number).
3. `diskutil apfs deleteContainer <disk6-ref>` (Orchestrator, owner-approved, guard `RYZENTOSH_OWNER_APPROVED=1`). It
   removes all of disk6's volumes, and the partition becomes free space [V: `man diskutil`, `deleteContainer` without a
   name; checked with `diskutil list` afterwards]. Nothing of the test installation is on the ESP (its boot files were in
   disk6's Preboot) [I], and OpenCore's picker drops the entry by itself. The `/etc/fstab` from §4 goes with it (it lived on
   disk6).
4. Optional, give the space back to Linux: bridge task draft
   [`bridge-drafts/0007-grow-linux-after-test-removal.md`](bridge-drafts/0007-grow-linux-after-test-removal.md)
   (grow p2 to sector 1743806463, then `cryptsetup resize root`, then `btrfs filesystem resize max /`; all online
   grows). Not synced to the ESP.
5. Firmware NVRAM: nothing to undo. The default points at the daily installation.

## 7. Owner steps

| # | Step | Who | Time |
|---|---|---|---|
| O0 | ~~Reboot Omarchy after the resize~~: done, owner confirmed 2026-12-04 15:58 | owner | — |
| O1 | Approve this plan, including (a) route 2: Apple's `InstallAssistant.pkg` onto a new scratch volume "Ryzentosh-Installer" in disk6 (§2.1; today's case), (b) the T-EFI window, (c) **hiding the daily entry in the T-EFI picker, or accepting the risk in words** (§2.3), (d) the offline-account fallback, (e) the fstab lines on disk6 (§4) | owner | 10 min reading |
| O2 | Orchestrator reads `BootOrder`/`Boot0080` (still "Macintosh HD", §3). No owner action | Orch. | 1 min |
| — | Orchestrator: fetch the installer and check the build; Lead builds the T-EFI; Fable package review; dry run | agents | 30–60 min, no owner |
| O3 | After PR #18's lock is released. All Leads save; the owner has O5–O7 on their phone. Orchestrator: lock, stage T-EFI, re-hash, write the `.contentVisibility` file if chosen. Owner: confirm the BIOS order is internal first, then restart with **F8 → USB** so the daily runs from the known-good during the window. Orchestrator checks the `.contentVisibility` bytes before that restart | owner + Orch. | 10 min |
| O4 | Orchestrator re-checks disk1 free space (§1 threshold), then starts phase A (`startosinstall`) in the daily installation; it restarts by itself after the prepare phase | Orch. | 20–40 min [I] |
| O5 | At each restart (1–3 times [I]): pick "macOS Installer" or later "Ryzentosh-Test" in the T-EFI picker (it waits). Look at the highlighted entry, move to the target, then Enter. **Never "Macintosh HD", never Recovery, no Shift/Ctrl/`=`/`+` held.** Report what the screen shows after the picker (picture or dark: this is rung 0b's result). Dark: wait 90 min after the last pick with no picker return, then hold power (§5) | owner | 30–90 min total, mostly waiting |
| O6 | Setup Assistant (if there's a picture): local account, no Apple ID, no FileVault, updates off | owner | 10 min |
| O7 | Full power-off; boot F8 → USB (daily). Orchestrator: fstab lines on disk6 (§4), restore the daily tree on internal and clean up (§6.A), re-read `Boot0080`; one normal boot to confirm | owner + Orch. | 15 min |
| O7′ | Only if dark at O5/O6: approve the offline account creation, then one boot of "Ryzentosh-Test" (T-EFI window again) to check auto-login through the boot report | owner | 15 min + one window |

Total owner time: about 1.5 to 3 hours, mostly waiting at O4/O5. One session; it can stop after O4 or after any O5
restart, since a later pick of "macOS Installer" resumes the installation [I].

## 8. Stop rules

- The installer isn't 25G241: stop.
- A picker that doesn't show "macOS Installer" / "Ryzentosh-Test" after phase A: stop, boot F8 → USB, read
  `/var/log/install.log` on disk6 read-only.
- An installer error screen or a restart loop: power off, F8 → USB, collect the logs, no workaround.
- Anything that wants to write to disk1, the ESP outside `EFI/OC*`, NVRAM, or the Linux partition: stop. **The one
  approved exception** is the `.contentVisibility` file next to the daily `boot.efi` (if chosen), written at O3 and removed
  in §6.A.
- The installer package refuses the scratch volume as a target: stop.
- `startosinstall` refuses `--volume`: stop. Never `--eraseinstall`.
- disk1 has less than 40 GB free before a route-1 fetch: use route 2 (scratch volume on disk6), never fill disk1.
- "Macintosh HD" shows in the T-EFI picker although the hiding was chosen: move off it, pick the target, report it.
- Never Reset NVRAM, never Safe Mode (don't hold Shift while picking), never Recovery from the T-EFI.

## 9. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| No 25G241 installer available from Apple | no installation | §2.1 path 2; otherwise the owner decides (a different build would break the pin) |
| IONDRV gives no picture (rung 0b fails) | blind Setup Assistant | offline account (§5); still useful evidence for ADR-0001 |
| Wrong pick in the T-EFI picker ("Macintosh HD" is preselected) | daily boots without the squat: IONDRV, WindowServer stores settings, `phxboot` runs without VermilionBoot (Decision 6) | hide the entry in the T-EFI (owner choice, §2.3); otherwise "move first, then Enter"; if it happens: power off, F8 → USB, report it (Orchestrator reads the boot report and the daemon log) |
| Default moved by a held Ctrl/`=`/`+` | the test installation becomes the default for every EFI | `AllowSetDefault` false in the T-EFI; proposed for the daily and USB trees; undo with Ctrl+Enter on "Macintosh HD" |
| Test installation or installer writes to the daily Data volume (automount) | stray files or Spotlight indexes on the daily installation | fstab `noauto` from O7 on; installer phases and first boot not covered |
| `--rebootdelay` restart stops every agent | lost unsaved agent work | Leads save before O3 |
| Installer bless or firmware staging tries NVRAM | nothing (writes blocked) [I] | none needed; picks are manual |
| GPU state carried over a warm restart | dark daily boot | full power-off after a failed GPU test |
| Root or kernel code in the test installation writes other partitions | data loss outside disk6 | code rules, no mounts of other volumes from test scripts; Linux and daily backups as today |

## 10. What this plan doesn't decide

- How the test installation is booted for later GPU rungs ((i) candidate windows vs (ii) Kernel Flags): Orchestrator, after
  (ii) is checked once.
- How kexts get into the test installation's auxiliary KC (in that installation vs `kmutil` from outside): GPU Lead,
  Decision 1.
- Whether the test installation gets T3/agents itself. Proposed: no; the boot reporter is enough.

## 11. Review record

**Re-check, claude-fable-5-2 / high at cac4c3d: "ready after small fixes".** No blockers; B1 and B2 confirmed fixed (the
`.contentVisibility` + `InstanceIdentifier` mechanism checked in OpenCore's source). Five should-fix items applied after
it: byte check of the file and its exception in §8, cursor rule unconditional, route 2 as today's case with its
read-only `installer -volinfo` check and stop rule, the 90-minute rule's wording, the fstab path. Nits applied: dry-run
reference, file location note, the BIOS-order precondition, `parted` prompt in 0007.

**claude-fable-5-2 / high at fff26a4 (2026-12-04): "not yet".** Blocking, both fixed: (1) OpenCore's default *is* set
(`OCBtOrder` → `Boot0080` "Macintosh HD"); the draft had read the wrong variable. Re-read by the Lead
before the fix. O2 is now a read, and the "default lands on the test installation" risk became the `AllowSetDefault` one.
(2) `Timeout 0` doesn't keep the preselected daily entry from being booted, and `AllowSetDefault` could move the default
from the T-EFI: the T-EFI now has `AllowSetDefault` false, and hiding the daily entry there is an owner choice, with the
wording for the declined case. Should-fix, all applied: the automounted daily Data volume (fstab `noauto`, with the
uncovered phases named), `DisableVariableWrite` worded as non-volatile writes only, the `--usage` caveat and the
`--volume` stop rule, disk1 numbers and a space threshold, an end criterion for the dark case, window logistics (agents
save, base tree, after PR #18), Kernel Flags (ii) needing agreement, and four details in bridge draft 0007. Nits applied:
Omarchy reboot confirmed, `deleteContainer` [V], the third NULL path in the squatter, Shift = Safe Mode, the picker
entries, Omarchy shut down rather than hibernated. Confirmed by the reviewer: OpenCore refuses to chainload itself, so
F8 is the only way to the USB tree.

