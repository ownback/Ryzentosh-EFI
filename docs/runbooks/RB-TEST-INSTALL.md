# RB-TEST-INSTALL: a separate macOS 26.7.1 installation for GPU driver tests

Status: **plan, waiting for the owner's approval. Nothing is installed on Ryzentosh-Test, nothing is staged.**
Author: Ryzentosh-EFI Lead (claude-opus-5-5 / high), 2026-12-04. Request: owner 2026-12-04 "Yes plan the test install"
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
  live tree minus the three Vermilion kexts, plus `Timeout 0`. Without `VermilionBoot`, nothing squats the framebuffer
  category, so IONDRV can show the GOP picture [I]. That is exactly ADR-0001 rung 0b, so the installation also answers
  rung 0b. While the T-EFI is staged, the daily installation boots **only** with F8 → USB known-good.
- **Default:** the owner sets "Macintosh HD" as OpenCore's default once with Ctrl+Enter (`AllowSetDefault` is on).
  macOS can't change it afterwards (`DisableVariableWrite`). No BootNext.
- **If IONDRV shows no picture:** the installer phases still finish on their own. The account is then created offline from
  the daily installation (§5, fallback). No Vermilion stack goes onto the test installation.
- **Open before the start:** `softwareupdate --list-full-installers` lists **no installers** today [V]. Getting an
  Apple-signed 25G241 installer is step 1 and may need an owner decision (§2.1).

## 1. Where: Option L (done) vs the same container (fallback only)

### Facts [V]

| Fact | Source |
|---|---|
| disk0 1.0 TB GPT: s1 ESP 2.1 GB · s2 Linux 614.4 GB · **s5 APFS container disk6, 276.3 GB** · s3 APFS container disk1 (daily), 107.4 GB | `diskutil list physical`, 2026-12-04 after the resize |
| s5 starts at byte 616562688000 (= 588000 MiB, the new end of p2) and ends exactly where s3 starts (892828909568). Sectors 1204224000 to 1743806463 | `diskutil info disk0s5` |
| disk6: one empty volume "Ryzentosh-Test" (disk6s1, no role, 676 KB), 276.1 GB not allocated, FileVault off | `diskutil apfs list disk6` |
| disk1 (daily): 71.0 GB in use, 36.4 GB not allocated | `diskutil apfs list disk1` |
| s2 type GUID 4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709 (Linux root x86-64, Discoverable Partitions Spec); LUKS2 aes-xts, 16 MiB header → btrfs | `diskutil info disk0s2`; bridge 0002 outputs |
| Bridge 0002 Step B (owner yes, backup confirmed): `swapoff` → `btrfs filesystem resize -260G /` → `cryptsetup resize root --size 1196425216` → `parted resizepart 2 588000MiB` → `swapon` → scrub. p2 = 2049–588000 MiB, btrfs 569.5 GiB, about 460 GiB used (82 %). SMART clean, device stats 0, scrub clean, `resume_offset` unchanged, `limine.conf` untouched | control-plane `logs-local/bridge/0002-disk-resize/{log.txt,DONE,recheck-20261204.txt}` |
| **Omarchy hasn't been rebooted since the resize** | DONE file; the owner checks it (owner step O0) |

### Comparison

| | **Option L: own container (done)** | Same container, new volume group (fallback) |
|---|---|---|
| Space | 276.3 GB | 36.4 GB free, shared with the daily installation's growth |
| Fits 25G241 + KDK + tools (~35 GB, below) | yes, about 240 GB spare | only just; the daily installation could fill the container mid-install, and a full container hurts **both** installations |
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

The installer app (about 17 GB [I]) goes onto the daily Data volume (36.4 GB free), not onto the target.

## 2. How to install without a picture during the installer phases

### 2.1 The installer [V: none listed]

`softwareupdate --list-full-installers` printed the header and **no installers** (2026-12-04; no MDM, automatic updates
off). Why is open [I]: Apple's catalog may no longer offer 26.7.1 to this machine. Ways to get it, in order:

1. `softwareupdate --fetch-full-installer --full-installer-version 26.7.1` (Orchestrator, after the plan is approved;
   downloads about 17 GB to `/Applications`).
2. If Apple doesn't serve it: Apple's own `InstallAssistant.pkg` for 25G241 from Apple's CDN, checked with
   `pkgutil --check-signature` (Apple Software). Third-party installer mirrors: no. **OWNER** decides whether to use 2.
3. Check before use: the app's `Contents/SharedSupport` metadata names build **25G241**. Any other build: stop (macOS is
   pinned).

### 2.2 Why the daily EFI can't be used for the installation [V/O]

- The live config has `VermilionBoot` [V, `efi-state.yaml`], and NVRAM `phxfb-squat=1` is set [V, `nvram`].
- `PhxFBSquatter::probe` returns NULL only if `-phxbringupoff` is in the boot-args or `phxfb-squat` is absent. Otherwise it
  takes `IOFramebuffer` at score 30000, ahead of IONDRV (20000) [O: Vermilion source `phx_classes.cpp`, 2026-11-20; that the
  installed binary matches it is not checked].
- The kext is injected for **every** volume OpenCore boots: installer phases, Recovery, a second installation. In those boots
  there is no auxiliary KC with `PhxAMDFB` and no `phxboot` daemon. So the screen stays dark after the kernel takes over
  (ADR-0001 [O], consistent with the source).
- `boot-args` and `csr-active-config` are in `NVRAM/Add` and `NVRAM/Delete`, so they are global and set by the config at
  every boot [V, config]. A boot-arg in the config changes the daily boots too.

### 2.3 The test-install EFI (T-EFI)

Built by the Lead as a normal Ryzentosh-EFI candidate and staged by the Orchestrator with the lock (`tools/efi-stage`, dry
run first):

| Change vs the live tree | Why |
|---|---|
| Remove `VermilionBoot`, `VermilionTrust`, `VermilionAudio` from `Kernel/Add` and `Kexts/` | Decision 6: no Vermilion code in a boot that isn't Vermilion's. No squatter, so IONDRV can attach. VermilionTrust only allow-lists Vermilion's cdhashes, and VermilionAudio is inert without the daemon [V, KEXTS.md] |
| `Misc/Boot/Timeout` 10 → **0** (wait for a choice) | No automatic boot of whatever entry is the default while the T-EFI is staged (§3) |

Nothing else changes: same `SecureBootModel` (Disabled), same `csr-active-config` (0x0A03), same AMFIPass, same
boot-args, same `DisableVariableWrite`, `RequestBootVarRouting`, `ScanPolicy` 0. **No new SIP/AMFI change.**
`phxdebug=1` stays in the boot-args: without VermilionBoot nothing reads it [I].

**Rule while the T-EFI is staged:** the daily installation ("Macintosh HD") is **never** chosen in the T-EFI's picker. It
boots only with F8 → USB "BIOS" (known-good, Vermilion picture). Reason: Decision 6. IONDRV would take the card in the daily
installation, WindowServer would store settings for it, and `local.phxboot` would run without VermilionBoot. The T-EFI's
`Timeout 0` makes this a deliberate choice, never a timeout.

The internal ESP stays "BIOS boot #1". Every restart during the installation therefore lands on the T-EFI's picker, which is
drawn by OpenCore through GOP before any kernel runs, so it has a picture [I: same picker as every boot today].

### 2.4 Phases

| Phase | Runs in | Picture | Input needed |
|---|---|---|---|
| A. Prepare (`startosinstall`) | the running daily installation (booted from the USB known-good, see O3) | today's Vermilion desktop [V] | none (command line) |
| B. Installer phases (1–3 restarts) | macOS installer environment from disk6's Preboot, via the T-EFI | **IONDRV/GOP if rung 0b holds [I]**, otherwise dark | at each restart: pick **"macOS Installer"** / **"Ryzentosh-Test"** in the picker; otherwise none [I: the phases are unattended] |
| C. First boot, Setup Assistant | the new installation via the T-EFI | same as B | account creation (§5) |

Phase A command (Orchestrator, owner present, after approval):

```
sudo "/Applications/Install macOS Tahoe.app/Contents/Resources/startosinstall" \
  --volume /Volumes/Ryzentosh-Test --agreetolicense --nointeraction --rebootdelay 60
```

- `--volume` installs into the given volume. On a volume in its own container the installer creates the System/Data
  group and that container's own Preboot, Recovery and VM [I: standard Intel behaviour; the exact naming on 26.x is checked
  in the dry run below].
- The prepare phase tries to bless the target as the startup disk. `DisableVariableWrite` blocks every runtime NVRAM
  write from macOS, so that fails silently and OpenCore's default stays where it is [I]. That's why the owner picks the
  installer entry by hand, and why the T-EFI waits (`Timeout 0`).
- Before running it: `startosinstall --usage` on the downloaded app to confirm that `--volume` and `--rebootdelay` exist in
  this build [check, not yet done: no installer present].

### 2.5 Firmware and T2 side effects [I]

The installer for a MacPro7,1 SMBIOS may stage a bridgeOS/firmware update. On this machine there is no T2, and
`BlacklistAppleUpdate` is on [V, config]. The daily installation went through the same installer type. Expected: nothing
happens. If the installer stops with a firmware error: stop, collect `/var/log/install.log` from disk6 (§7), no
workaround.

## 3. Boot selection: the daily installation stays the default

| Fact | Mark |
|---|---|
| `ShowPicker` true, `Timeout` 10, `AllowSetDefault` true, `PickerMode` Builtin, `ScanPolicy` 0, `HideAuxiliary` false | V (repo config, main) |
| `RequestBootVarRouting` true: OpenCore keeps its default under its own GUID; `DisableVariableWrite` true: macOS can't write NVRAM at run time | V config; behaviour from the OpenCore docs [I] |
| OpenCore's default variable (`4D1FDA02-…:efi-boot-device`) **is not set today** | V (`nvram`: not found) |
| With no default set, OpenCore takes the first entry it lists. Once disk6 is bootable, whether that is the daily or the test installation depends on scan order. **Not predictable** | I |

Plan:

1. **O2 (owner, once, before phase A):** at the next normal boot through the daily EFI, select "Macintosh HD" in the picker
   and press **Ctrl+Enter**. OpenCore stores it as the default (a pre-boot write by OpenCore, not by macOS) [I: OpenCore
   docs for `AllowSetDefault`]. The test installation isn't bootable yet, so nothing else can be picked by mistake.
2. Afterwards nothing in macOS can change it: neither the installer's bless nor "Startup Disk" in either installation
   [I, `DisableVariableWrite`].
3. Normal operation after the installation (daily EFI back on internal): the picker shows both installations, and after 10 s
   it boots "Macintosh HD". The test installation starts only when the owner picks it. **No agent-set BootNext** (ADR-0006;
   it would need `RequestBootVarRouting` off, an owner decision).
4. Telling them apart in the picker: the entry names come from the volume names, "Macintosh HD" vs "Ryzentosh-Test".
   No custom icons or labels are added.
5. Caution, for the owner: **Ctrl+Enter on "Ryzentosh-Test" would make it the default.** Undo it by pressing Ctrl+Enter on
   "Macintosh HD".

**Booting the test installation later (GPU tests).** Through the daily EFI it boots dark: VermilionBoot squats and there is
no daemon (§2.2). Two ways, for the Orchestrator to choose. Both are outside this plan's approval:

- **(i) Candidate window, as for the installation:** the GPU candidate EFI (no Vermilion kexts, plus our kext or property,
  `Timeout 0`) is staged on internal, and the daily installation uses F8 → USB during the window. Known mechanism (efi-stage +
  lock). It conflicts with "internal = daily" for the length of the window.
- **(ii) Per-installation Kernel Flags:** the test installation's own `Preboot/<UUID>/Library/Preferences/SystemConfiguration/com.apple.Boot.plist`
  carries `-phxbringupoff` (and, for rung 1, our gate boot-arg). The daily installation's copy of this file exists and has
  `"Kernel Flags" => ""` [V, read-only `plutil`]. **Not verified:** that boot.efi, started by OpenCore, adds these flags to
  the kernel's boot-args when NVRAM `boot-args` is also set [I]. If it holds, the test installation boots through the
  unchanged daily EFI with no squat. Check it once with a harmless flag and the boot report's `boot_args`.

## 4. Isolation: what is separate, what stays shared

| Thing | Separate? | Notes |
|---|---|---|
| System, Data, Preboot, Recovery, VM volumes | **separate** (own container) | V for the container; the volumes come from the installer [I] |
| Auxiliary KC, kext approvals (`/Library/Extensions`, `/Library/KernelCollections`, SystemPolicyConfiguration db), LaunchDaemons, WindowServer preferences, user accounts | **separate** (on disk6's Data and Preboot) | I (they live on the Data/Preboot volumes of the booted group) |
| `local.phxboot`, Vermilion's auxiliary kext, `/Library/GPUBundles` | **absent** from the test installation | nothing of Vermilion is installed there |
| **OpenCore tree and config.plist** on the internal ESP | **shared** | one config for every volume: kexts, `DeviceProperties`, `csr-active-config`, boot-args. Hence the T-EFI windows (§2.3, §3 (i)) or Kernel Flags (§3 (ii)) |
| **Firmware NVRAM** | **shared** | `phxfb-squat`, OpenCore's default, firmware boot entries. macOS writes from either installation are blocked (`DisableVariableWrite`) [V config]. Pre-boot writes (Ctrl+Enter, Reset NVRAM) affect both. **Never Reset NVRAM** |
| **SIP / AMFI state** | **shared, unchanged** | `csr-active-config` 0x0A03 and AMFIPass come from the config [V] |
| **GPU** | **shared hardware** | a test that leaves the GPU in a bad state can carry over a **warm** restart into the next daily boot. Rule: after a failed GPU test, **power off fully** (hold the power button, wait 10 s) before booting the daily installation [I] |
| **The SSD** | **shared** | root in the test installation (SIP relaxed, `0x2` unrestricted filesystem) can mount and write disk1, the ESP and the Linux partition. Mitigations: the driver never writes storage (ADR-0001 rule); test scripts there never mount other volumes; no automount changes. **This is a limit, not a wall** |
| Bluetooth pairing, Wi-Fi | shared hardware, separate keychains | pairing keys are per installation; pairing in the test installation may disturb the daily pairing [I]. Don't pair devices there; use the wired keyboard and mouse |
| BIOS settings, ESP files outside `EFI/OC*` | shared | never touched (Limine, Linux) |

**What a broken test can still do to the daily installation:** (1) leave the GPU hung until a full power-off; (2) as root
or as a kernel bug, write to other partitions (prevented only by discipline and code rules); (3) through a mistaken
Ctrl+Enter, change the default entry (undo: §3.5); (4) through a mistaken EFI staging, break boots of both (the USB
known-good with F8 stays the way back, as today). It **can't** change the daily installation's auxiliary KC, approvals,
LaunchDaemons or WindowServer settings, and it can't write NVRAM from macOS.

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
  - **Without a picture (fallback):** the installer phases need no input [I]. After phase B, power off, boot the daily
    installation (F8 → USB), and from there create the account offline on disk6's Data volume: a local admin user in the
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
(`tools/efi-stage --rollback --apply`, then re-hash), releases the lock, and the owner confirms one normal boot ("Macintosh
HD" default, Vermilion picture).

**B. Remove the test installation (owner decides, OWNER):**

1. Boot the daily installation. Check that OpenCore's default is "Macintosh HD" (it boots after the timeout).
2. `diskutil apfs list` → note the container on **disk0s5** (check by partition offset 616562688000, never by disk number).
3. `diskutil apfs deleteContainer <disk6-ref>` (Orchestrator, owner-approved, guard `RYZENTOSH_OWNER_APPROVED=1`). It
   removes all of disk6's volumes, and the space between p2 and s3 becomes free [I: `deleteContainer` without a name leaves
   free space; checked with `diskutil list` afterwards]. Nothing of the test installation is on the ESP (its boot files
   were in disk6's Preboot) [I], and OpenCore's picker drops the entry by itself.
4. Optional, give the space back to Linux: bridge task draft
   [`bridge-drafts/0007-grow-linux-after-test-removal.md`](bridge-drafts/0007-grow-linux-after-test-removal.md)
   (grow p2 to sector 1743806463, then `cryptsetup resize root`, then `btrfs filesystem resize max /`; all online
   grows). Not synced to the ESP.
5. Firmware NVRAM: nothing to undo. The default points at the daily installation.

## 7. Owner steps

| # | Step | Who | Time |
|---|---|---|---|
| O0 | Reboot Omarchy once and confirm it unlocks, mounts and resumes as before (pending since the resize) | owner | 5 min |
| O1 | Approve this plan, including (a) the installer source (§2.1), (b) the T-EFI windows, (c) the offline-account fallback | owner | 10 min reading |
| O2 | At the next normal boot: "Macintosh HD" + **Ctrl+Enter** in the picker (§3) | owner | 1 min |
| — | Orchestrator: fetch the installer and check the build; Lead builds the T-EFI; Fable package review; dry run | agents | 30–60 min, no owner |
| O3 | Be at the machine. Orchestrator: lock, stage T-EFI, re-hash. Owner: restart with **F8 → USB** so the daily runs from the known-good during the window | owner + Orch. | 5 min |
| O4 | Orchestrator starts phase A (`startosinstall`) in the daily installation; the owner waits | Orch. | 20–40 min [I] |
| O5 | At each restart (1–3 times [I]): pick "macOS Installer" or later "Ryzentosh-Test" in the T-EFI picker (it waits). **Never "Macintosh HD"** there. Report what the screen shows after the picker (picture or dark: this is rung 0b's result) | owner | 30–60 min total, mostly waiting |
| O6 | Setup Assistant (if there's a picture): local account, no Apple ID, no FileVault, updates off | owner | 10 min |
| O7 | Full power-off; boot F8 → USB (daily). Orchestrator restores the daily tree on internal (§6.A); one normal boot to confirm | owner + Orch. | 10 min |
| O7′ | Only if dark at O5/O6: approve the offline account creation, then one boot of "Ryzentosh-Test" (T-EFI window again) to check auto-login through the boot report | owner | 15 min + one window |

Total owner time: about 1.5 to 2.5 hours, mostly waiting at O4/O5. One session; it can stop after O4 or after any O5
restart, since a later pick of "macOS Installer" resumes the installation [I].

## 8. Stop rules

- The installer isn't 25G241: stop.
- A picker that doesn't show "macOS Installer" / "Ryzentosh-Test" after phase A: stop, boot F8 → USB, read
  `/var/log/install.log` on disk6 read-only.
- An installer error screen or a restart loop: power off, F8 → USB, collect the logs, no workaround.
- Anything that wants to write to disk1, the ESP outside `EFI/OC*`, NVRAM, or the Linux partition: stop.
- Never Reset NVRAM, never Safe Mode, never Recovery from the T-EFI.

## 9. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| No 25G241 installer available from Apple | no installation | §2.1 path 2; otherwise the owner decides (a different build would break the pin) |
| IONDRV gives no picture (rung 0b fails) | blind Setup Assistant | offline account (§5); still useful evidence for ADR-0001 |
| Wrong pick in the T-EFI picker ("Macintosh HD") | daily boots without the squat: IONDRV, WindowServer stores settings, `phxboot` runs without VermilionBoot (Decision 6) | `Timeout 0`; owner briefing; if it happens: power off, F8 → USB, report it (Orchestrator reads the boot report and the daemon log) |
| OpenCore's default lands on the test installation | dark boot of the test installation through the daily EFI | O2 before phase A; undo with Ctrl+Enter |
| Installer bless or firmware staging tries NVRAM | nothing (writes blocked) [I] | none needed; picks are manual |
| GPU state carried over a warm restart | dark daily boot | full power-off after a failed GPU test |
| Root or kernel code in the test installation writes other partitions | data loss outside disk6 | code rules, no mounts of other volumes from test scripts; Linux and daily backups as today |
| Omarchy doesn't boot after the resize | Linux unusable | O0 first; the backup exists (bridge 0002) |

## 10. What this plan doesn't decide

- How the test installation is booted for later GPU rungs ((i) candidate windows vs (ii) Kernel Flags): Orchestrator, after
  (ii) is checked once.
- How kexts get into the test installation's auxiliary KC (in that installation vs `kmutil` from outside): GPU Lead,
  Decision 1.
- Whether the test installation gets T3/agents itself. Proposed: no; the boot reporter is enough.
