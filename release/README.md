<!-- SPDX-License-Identifier: BSD-3-Clause -->
# Release 0.1.0-alpha: EFI packaging notes (for the Project Architect's release PR thread)

Plan: control plane `docs/LLMs/RELEASE-0.1.md`. Release work runs in a PR thread led by the Project Architect with developer, tester and reviewer agents; the owner approves, and the Root Orchestrator merges and publishes only after that approval. This page is the EFI side: what goes into the zip, what must stay out,
how the release config differs from the bench candidates, and how to build the manifest and checksums.

**RC status (2026-12-07):** every 0.1 bench step is kept (E-1 #29, NVMe #31, hygiene #33, CPU #34, USB #35,
SIP + Secure Boot #36, boot-args #32). The RC branch `release/0.1-rc` freezes the kext list; from it on, the repo's
`EFI/OC/config.plist` **is the release config**, and the bench boots it only through a generated overlay. **RC result
(#37):** the soak on the `rc` tree (staged `df00102e…`) ran **12 h 27 min** (T0 06:00:54Z, ended early by the owner at
18:28:26Z; planned 24 h), 29 samples, all clean. The release config booted (`reltest`, staged `5368108a…`), and Recovery
under Secure Boot was reached. The release notes must state the real soak length.

## 1. The release config is not the bench config
Every bench candidate was the **dev EFI** (PR #25) plus one change. The dev EFI carries an overlay that only makes sense
on the reference machine's dev installation (it hides the owner's daily macOS and autostarts the test container). The
zip must not ship that overlay. Release config (`EFI/OC/config.plist` on `release/0.1-rc`) = the final kept candidate
(#32, live `5e137708`), then:

| Key | Bench (dev EFI) | Release | Why |
|---|---|---|---|
| `Misc/Boot/InstanceIdentifier` | `RZTEST` | `""` | Only for the bench's `.contentVisibility` hiding |
| `Misc/Security/ScanPolicy` | `0x80103` (APFS on NVMe only) | `0` | A user must be able to boot a USB installer (HFS+) and other disks |
| `Misc/Security/AllowSetDefault` | `false` | `true` | Users set their default with Ctrl+Enter |
| `Misc/Boot/HideAuxiliary`, `Timeout` | `true`, `5` | `true`, `5` | Same (OpenCore's sample values) |
| `PlatformInfo/Generic` identity | injected at staging | placeholders, `SystemProductName` = `MacPro7,1` | The user runs `prepare-config.py` (section 3) |
| `Kernel/Patch` | AMD_Vanilla injected at staging | own patch only (AGDP) | AMD_Vanilla has no licence: `kernel-patches.json` + `prepare-config.py` |
| `Misc/Debug/AppleDebug`, `Target` | `true`, `67` (file log on the ESP) | `false`, `0` | No log files on users' ESPs; the bench keeps the evidence during the soak (Orchestrator 2026-12-07). `Misc/Debug/ApplePanic` stays `true` (validated key): it would save a panic log to the ESP, but with `DisableVariableWrite` there is no NVRAM panic log to save, so it writes nothing in practice |
| `NVRAM/Add/…/prev-lang:kbd` (and its `NVRAM/Delete` entry) | the owner's keyboard | removed from both | Personal setting; macOS asks at first boot. The bench's NVRAM keeps its old value, so the RC tree goes without it too |
| `NVRAM/Add/…/csr-active-config` | `00000000` through the RC (3c, #36); **after the RC `030a0000` + `Misc/Security/SecureBootModel` `Disabled`** (`overlay.py postrc`; Orchestrator 2026-12-07) | `00000000` (SIP on), `SecureBootModel` `Default` | The dev install keeps loading ad-hoc test kexts into the aux KC (GPU and later work); the RC itself must test the shipped SIP-on config |

The RC soak runs on the bench, so the RC **test** tree is the release config **plus** the `rc` overlay: rows 1–3 (otherwise
the bench would autostart the daily installation) and the debug file log. The zip gets the release config without them.
`release/overlay.py` generates the overlaid config and checks it mechanically:

    python3 -I release/overlay.py check release EFI/OC/config.plist                    # the zip's config holds the release values
    python3 -I release/overlay.py apply rc      EFI/OC/config.plist rc-config.plist
    python3 -I release/overlay.py check rc      EFI/OC/config.plist rc-config.plist   # PASS = exactly the 5 overlay keys
    python3 -I release/overlay.py apply reltest EFI/OC/config.plist reltest.plist     # release bytes, picker held open (Timeout 0)
    python3 -I release/overlay.py apply postrc  EFI/OC/config.plist dev-config.plist  # after the RC: + csr 0x0A03, SB Disabled

The RC runs with SIP on and Apple Secure Boot, like the zip; the `postrc` keys are not in the RC tree. The `reltest` tree
is the release config with only `Misc/Boot/Timeout` 0, so the shipped bytes boot at least once on the bench, with the
owner at the picker (soak plan below). Comparisons are type-strict (`true` ≠ `1`).

## 2. What may ship (licences)
**Source of truth for the release: control plane `docs/Releases/0.1.0-alpha/LICENSES.md` (ownback/Ryzentosh#12,
the Project Architect's release thread).** This table is the EFI side's record; where they differ, LICENSES.md wins.

| Item | Licence | Ship? | Note |
|---|---|---|---|
| OpenCore 1.0.8 (`OpenCore.efi`, `OpenRuntime.efi`, `OpenShell.efi`), config structure | BSD-3-Clause | yes | `LICENSES/BSD-3-Clause-OpenCorePkg.txt` |
| `HfsPlus.efi` (OcBinaryData) | **Apple proprietary** | **no** | Replaced by `OpenHfsPlus.efi` from the OpenCorePkg 1.0.8 zip in the hygiene candidate #33 (BSD, open, about 3× slower; staging driver, no security audit). The zip must carry its fsw copyright notices (Pfisterer 2006, Agner 2012, Yaroshchuk 2020, Somlo 2017; BSD), which OpenCorePkg's `LICENSE.txt` doesn't name. The HFS+ installer-volume test is an RC blocker |
| Lilu 1.7.2, VirtualSMC 1.3.8, RestrictEvents 1.1.6 | BSD-3-Clause (Lilu and VirtualSMC also contain Apple APSL-2.0 files) | yes | Upstream release zips, pinned in `EFI/BINARIES.sha256` |
| NVMeFix 1.1.3 | **GPL-2.0 in effect** (BSD banner, but `nvme_apst.cpp`, `nvme.h`, `nvme_quirks.cpp/.hpp` are `SPDX GPL-2.0` from the Linux NVMe driver; upstream `LICENSE.txt` appends the Linux notice) | yes, with notice + source archive | Release-manager 2026-12-07; pinned in `EFI/BINARIES.sha256` |
| MediaTek firmware embedded in both MtkWireless kexts (`mwx-mt7922_*`, `BT_RAM_CODE_MT7922_1_1_hdr.bin`; upstream `firmware/`) | `LICENCE.mediatek` (linux-firmware) allows binary redistribution, but excludes forms that put the files under the GPL; here they're embedded in GPL kexts | **no, in the zip (Orchestrator default; the owner may overrule at the publish OK)** | Ryzentosh#12: both MtkWireless kexts leave the zip, and a user-run `fetch-wireless.py` installs the pinned upstream 1.1.3 zip. The release config's `Kernel/Add` still lists both, so without that step OpenCore skips them and there is no Wi-Fi/BT. Not an RC-boot issue (the bench tree keeps them) |
| MtkWirelessWifi 1.1.3 | GPL-2.0-only | yes, with notice | Binary + `COPYING` + source link `https://github.com/Dino-VN/MtkWireless/tree/v1.1.3` (written offer not needed when the source link sits next to the binary) |
| MtkWirelessBT 1.1.3 | GPL-3.0-only (+ google-libsbc LICENSE/NOTICE inside the bundle) | yes, with notice | Same source link; keep the bundled libsbc files (FAT may rename them `FSCK0000.000`: package from the release zip, not from an ESP) |
| BlueToolFixup 2.7.2 (BrcmPatchRAM) | GPL-2.0 | yes, with notice | Source link `https://github.com/acidanthera/BrcmPatchRAM/tree/2.7.2`. **GPL-2.0 §3:** attach the source archives as release assets next to the zip ("same place"), not only links: BrcmPatchRAM `2.7.2` (aef376b) and NVMeFix `1.1.3`; MtkWireless `v1.1.3` (424f976) only if it ships after all |
| RyzentoshPlatform 0.1.0 (v0.1.0-rc1, kept #35) | BSD-3-Clause | yes | Pinned by zip sha256 `0a370fc7…`; the zip holds only `Contents/Info.plist`, so ship Ryzentosh-PLATFORM's `LICENSE` beside it |
| RyzentoshCPU 0.1.0 (v0.1.0-rc1, kept #34) | MIT; the binary carries BSD-3-Clause code from the Lilu and VirtualSMC SDK headers | yes, with notices | Pinned by zip sha256 `b050e5a3…`; ship its `LICENSE`, `NOTICE.md`, `PROVENANCE.md` and `third_party/{Lilu,VirtualSMC}-LICENSE.txt` |
| SSDT-CPUR / SSDT-EC-USBX (Ryzentosh-ACPI v0.1.0) | MIT | yes | Pin in the manifest: release `https://github.com/ownback/Ryzentosh-ACPI/releases/tag/v0.1.0` (tag @ 3a32487; `SHA256SUMS` asset sha256 `bcdf3f62f5f7307134ed7bf8fc2b1c90766847162a2e625796307001a5b53a24`). `SSDT-CPUR-B650EI.aml` `da5bf6ea53b8ecc23ec20f102d217ebd2f4a1c4e095ed01ff658f7268df92db4`, `SSDT-EC-USBX-B650EI.aml` `f651e3f745f2b6008ac57bbb565589b3828c6cc703c9eeed6d1c406c75897d96`: byte-identical to d079c0c's (ACPI Lead, cmp, 2026-12-07), so the provenance switch needs no boot and no v0.1.1. Licence text and source: the release's source archive (`src/`, `PROVENANCE.md`, `LICENSES/`) |
| **AMFIPass** 1.4.1 | **closed source, all rights reserved** | **no** | **Removed** (#33, kept), together with `ipc_control_port_options=0` |
| USBToolBox 1.2.0 | **no licence** | **no** | **Removed** (#35, kept) |
| UTBMap | MIT | no | **Removed** (#35, kept); the map is RyzentoshPlatform now |
| AppleMCEReporterDisabler | none stated (acidanthera, codeless) | no | **Removed** (#34, kept) |
| SMCProcessorAMD 1.0.1 | BSD-3-Clause | no | **Removed** (#34, kept) |
| AMD_Vanilla patches | none published | **no** | Pinned recipe only |
| RyzentoshSSE, Vermilion* | — | **no** | Removed (E-1) / never bundled |

## 3. The inject step the user runs (`prepare-config.py`)
`python3 prepare-config.py EFI/OC/config.plist --recipe kernel-patches.json --smbios my-smbios.json --download`
downloads `patches.plist` at the pinned commit, checks its SHA-256, sets the core count (`--cores N`, default 12 for the
7900X3D), puts the 25 upstream patches in front of the config's own, and fills the identity (refuses placeholders and
any model other than MacPro7,1). It keeps `config.plist.orig` and refuses to run twice.

**Tested 2026-12-07** on the bench (macOS 26.7.1 system `python3`) on the E-1 candidate config with a dummy identity:
`--download` result equals the local-copy result byte for byte; `Kernel/Patch` (26 entries) is identical to what
`tools/efi-stage` injects, and the whole config equals efi-stage's staged config once the identity is equalised;
ocvalidate: only E3. Negative tests: second run, missing identity, wrong model and a tampered `patches.plist` all refuse.

## 4. Manifest and checksums (release PR thread)
- Build the zip from a clean tree: the final candidate package plus the release config (section 1), never from an ESP.
- `manifest.json`: for every file under `EFI/`: path, sha256, size, source (upstream zip URL + its sha256, or our repo +
  tag), licence. `EFI/BINARIES.sha256` is the per-file truth for the binaries; the release adds `config.plist` and the
  licence files.
- `SHA256SUMS` over the zip and `manifest.json`; the release notes quote the zip sha256 and the efi-stage `sha_tree` of
  `EFI/OC` (method in the candidate PRs).
- Licence files in the zip: `LICENSE` (BSD-3-Clause, this repo), `LICENSES/` (OpenCorePkg BSD, MIT for the SSDTs, the
  GPL-2.0 and GPL-3.0 texts), `NOTICE.md` with the source links of section 2, **plus**: the OpenHfsPlus fsw notices
  (Pfisterer, Somlo, Yaroshchuk confirmed at OpenCorePkg 1.0.8; Agner still to verify in the source), Ryzentosh-PLATFORM's
  `LICENSE`, RyzentoshCPU's `LICENSE`, `NOTICE.md`, `PROVENANCE.md` and `third_party/{Lilu,VirtualSMC}-LICENSE.txt`, the
  NVMeFix's `LICENSE.txt` with the Linux notice. None of these are in the repo or the package yet.
- Source archives as release assets for the GPL-2.0 binaries (section 2).
- Before packaging: `python3 -I release/overlay.py check release EFI/OC/config.plist` must PASS (no overlay in the zip).
- Privacy check before upload: no serial, MLB, UUID, ROM/MAC, home path or personal name in any file of the zip
  (`PlatformInfo` must still hold placeholders; `prev-lang:kbd` absent from NVRAM Add and Delete; `NVRAM/LegacySchema` still lists the name, which is fine).

## 5. Bench order after the decisions of 2026-12-07 (Orchestrator; split per Fable)
USB → NVMe built-in (#31, debug args kept) → hygiene (#33: ResizeAppleGpuBars 0, AMFIPass out, OpenHfsPlus in,
`ipc_control_port_options`/`phxdebug` out) → RyzentoshCPU → **SIP + Secure Boot (3c, planned below)** → boot-args
(#32: `-v keepsyms=1 debug=0x100` out, last, so every earlier panic stays on screen) → RC.
**All kept** (2026-12-07): #31 e088b613, #33 b5ba07d2, #34 90a53a8b, #35 62bdd36c, #36 08dac14a, #32 5e137708.

### 3c plan (done: #36 kept 2026-12-07): SIP enabled and `SecureBootModel` Default
- **Change:** `NVRAM/Add/7C436110-…/csr-active-config` 030a0000 → **00000000**; `Misc/Security/SecureBootModel`
  Disabled → **Default** (= `j160` for MacPro7,1; medium security, no `ApECID`). Nothing else. `csr-active-config` is
  in `NVRAM/Delete`, so OpenCore's value applies at every boot.
- **What can break, and the check for it** (OpenCore `Docs/Configuration.tex`, SecureBootModel caveats):
  1. *Kernel extension linking differs under Apple Secure Boot* ("the list of cached kernel extensions may be different").
     Every injected kext must still load: `kmutil showloaded` set = the hygiene candidate's set (Lilu, VirtualSMC,
     NVMeFix, RestrictEvents, MtkWirelessWifi/BT, BlueToolFixup, RyzentoshPlatform, RyzentoshCPU, …). MtkWirelessWifi
     links against IO80211Family: Wi-Fi association is the key check, then BT (BlueToolFixup patches bluetoothd from
     user space, which SIP must allow).
  2. *Outdated `.im4m` manifests on Preboot* ("OCB: Apple Secure Boot prohibits this boot entry, enforcing!"). Check
     before staging (read-only): `boot.efi.j160.im4m` present in the dev install's Preboot volume, in the
     `<UUID>` folder's CoreServices directory. If missing, the boot fails before macOS: the OpenCore log shows the
     line; recovery is F8 → USB known-good, then the rollback.
  3. *No HFS+ install targets with Secure Boot*: document for users (APFS only), no test needed.
- **Exit checks:** `csrutil status` = enabled; `nvram 94B73556-2197-4702-82A8-3E1337DAFBFB:AppleSecureBootPolicy`
  reported (OpenCore sets it when the model is active; confirm the exact name on the hygiene boot first); the kext
  set above; Wi-Fi, BT, Ethernet, USB audio; no new crash reports; one kernel banner (sleep/wake: N/A, see below).
- **Abort:** the boot stops at the picker or in boot.efi (Secure Boot refusal), a panic, or a kext from the set missing.

### RC soak result (2026-12-07, Orchestrator; the numbers in #37)
- **Soak, `rc-a` staged `df00102e…`:** 06:00:54Z → 18:28:26Z = **12 h 27 min** (owner ended it early). 29 samples, all
  clean: `kern.boottime` constant (one boot), WindowServer pid constant, 0 reports, 0 panic files, Wi-Fi associated
  with 0 % gateway loss in every sample, BT on, `usbmap verify-live` ok, CPU p-checks 0 failed, boot-args/csr/policy/aux
  KC unchanged, the 9 kexts. The kernel-log filter's AWDL false positives were fixed at T+1:42.
- **Owner, during the soak:** Safari → Wallet → Music quick (E-1 UI pass), USB audio, display sleep, AirPlay to the Mac
  (audio + mirroring) all fine; AirDrop slow (WIRELESS#24); iPhone BT pairing without a profile (WIRELESS#12). Handoff
  and Ethernet not tried.
- **After the soak, release config (`reltest`):** `rc-rel-nowifi` (live `39e89156`): shutdown and cold boot fine,
  **Recovery reached under Secure Boot**, macOS boots with both MtkWireless kexts missing (skipped, no halt). Then
  `fetch-wireless.py --download` rebuilt `rc-rel` byte for byte (`ff7646b9`), staged `5368108a…` as predicted; boot
  18:41:30Z with 9 kexts, Wi-Fi up, SIP enabled, policy `%01`.
- **`postrc` (dev install), staged `425f0c29…`:** boot 18:47:48Z, csrutil Custom Configuration, csr `%03%0a%00%00`, policy
  `%00`, boot-args `pci=0x8000000`, 9 kexts, Wi-Fi and BT up, 0 panics, usbmap ok, CPU 0 failed.
- **Not tested:** USB-stick boot through `BOOTx64.efi` (no spare stick), the `efibootmgr` command, the HFS+ installer.

### RC soak plan (as planned; 24 h on the dev install)
**The clock:** the 24 h run on **one boot** of the `rc` tree. Everything that needs a reboot runs after T+24 h, never
inside the window. **Started: T0 = 2026-12-07 06:00:54Z**, `rc-a` staged `df00102e…` (`OC.prev` = #32 `5e137708…`). The
Orchestrator holds the EFI lock for the whole soak (#37): no dry runs until it is released. Order (Orchestrator
2026-12-07: the `reltest` boot moved from before T0 to after T+24 h, the owner was asleep at T0; Fable allowed either):
1. **T0 → T+24 h:** unattended checks below, plus the owner's no-reboot items (UI path, display, audio/BT/AirDrop,
   USB per-port moves) whenever convenient. Revert if needed: `efi-stage --rollback --apply` lands on #32 (`5e137708…`).
2. **After T+24 h, still on `rc`:** restart, a shutdown that really powers off, and a cold boot, each coming back clean
   (boot-state checks once more).
3. **`reltest`, owner at the screen:** stage `temp/rc-rel` (package `ff7646b9…`, staged `5368108a…`; release bytes with
   the picker held open; `OC.prev` becomes `rc`) and do the reboot items in the release config: desktop time (no file
   log in the way), boot screen, picker, Recovery under Secure Boot, and the HFS+ installer (it needs the release
   `ScanPolicy` 0). Pass for the HFS+ item: the installer reaches its UI (no install needed).
   - The `reltest` picker has no bench hiding (InstanceIdentifier '', ScanPolicy 0), so the daily install shows too and
     the owner picks the dev install by hand. `AllowSetDefault` is true there: no Ctrl+Enter. The desktop time starts
     at the pick, not at power-on.
4. **`postrc` for the dev install:** stage `temp/rc-postrc` (package `1f7578f0…` = `rc` + csr `030a0000` +
   SecureBootModel Disabled; its expected staged hash comes from a dry run once the lock is free).

**Unattended (the Orchestrator's soak script, over ssh; once at boot, then every 30–60 min for 24 h).** Before T0: automatic
macOS updates off (on 26 via the `com.apple.SoftwareUpdate` defaults; `softwareupdate --schedule off` doesn't work) (an update reboot would void the clock). A missed ssh sample is not a failure unless `kern.boottime`
changed; after any reboot read `log show` "Previous shutdown cause".
- Same boot throughout: `sysctl kern.boottime` constant and `last reboot` = one boot since staging. Since 3c a panic
  reboots and leaves no report (EFI#6), so an unexpected reboot **is** the panic signal.
- Boot state unchanged: `kern.bootargs` and `nvram boot-args` = `pci=0x8000000`; `csrutil status` enabled;
  `AppleSecureBootPolicy` `%01`; HardwareModel `j160ap`; aux KC sha256 `119bfd4b…`.
- `kmutil showloaded`: the expected 9 third-party kexts (Lilu, VirtualSMC, NVMeFix, RestrictEvents, MtkWirelessWifi/BT,
  BlueToolFixup, `com.ryzentosh.cpu`, `com.ryzentosh.cpu.mceblock`); nothing else, nothing missing. RyzentoshPlatform
  is codeless (personalities only), so kmutil doesn't list it; `usbmap.py verify-live` is its check.
- New files in `/Library/Logs/DiagnosticReports` and `~/Library/Logs/DiagnosticReports` (crashes, hangs, `.panic`;
  `shutdown_stall` at reboots is known and benign); WindowServer pid constant (no GUI crash loop).
- Wi-Fi: associated, gateway ping hold (loss and longest gap; WIRELESS#4 router-side outages are known), `MTKWiFi*`
  health counters in ioreg (resets, SER recoveries). BT controller on.
- USB: `python3 -I tools/usbmap.py verify-live` (Ryzentosh-PLATFORM rc1); the 5 known devices enumerate.
- CPU: Ryzentosh-CPU p-checks (99fb2dd, no load) 0 failed; `TCXc`/`PCPT` within the p-check ranges over time.
- NVMe: `nvme-check.py` P1–P4 and P5 (no NVMe error message beyond the baseline); P5 sleep part N/A.
- Sleep: `pmset -g assertions` still shows `.Display_boot` (expected; a change is a finding, not a failure).
- Kernel log: `log show` for panics' precursors (IONVMe, IOPCI, MtkWireless resets, hang lines with `process != "log"`).
- Trends: `kernel_task` memory, swap used, free disk, `sntp` offset to a time server (TSC drift); Ethernet link if a
  cable is in.
- One load window (about 30 min, once): all-core CPU load, NVMe read/write, a Wi-Fi bulk transfer; the CPU p-check P5
  and the NVMe/Wi-Fi checks right after it (the regular p-checks run without load).

**Exit (unattended part):** one boot for 24 h, no new crash/panic/hang report attributable to our kexts, the kext set and
boot state unchanged, Wi-Fi/BT/USB/CPU/NVMe checks passing at every sample.

**By a person at the screen** (things ssh can't see; moved here from E-1, Orchestrator 2026-12-07). Items marked
(reboot) belong to step 2 or 3, on the `reltest` tree where noted:
- [ ] (reboot, `reltest`) Time from power-on to a usable desktop; note any stall ≥ 60 s (E-1 abort rule; PLATFORM `--desktop-stall-seconds`).
- [ ] Safari cold launch, then System Settings → Wallet & Apple Pay, then Music: note any beachball or stall > 5 s
      (PLATFORM `--ui-ok` / `--ui-stall-seconds`). Known E-1 cost: the first PassKit call per boot waits about 21 s
      (passd's single 30 s libAppleSSE wait); the answer is `false`, as before E-1.
- [ ] (reboot) Picker: entries as expected (release config: the daily install shows too; don't press Ctrl+Enter); OpenCore 1.0.8 text.
- [ ] (reboot, `reltest`) Boot screen (#32): Apple logo and progress bar on the firmware framebuffer, no
      verbose text, no long black gap before the login window.
- [ ] (reboot, `reltest`) Recovery boot under Apple Secure Boot (#36): pick the Recovery entry (Space shows auxiliary entries); it reaches
      the Recovery UI; then back to the normal boot.
- [ ] (reboot, `reltest`) HFS+ installer volume (RC blocker for OpenHfsPlus, #33): a macOS USB installer appears in the
      picker and reaches its UI (needs the release `ScanPolicy` 0, which `reltest` has).
- [ ] Display stays fine over the soak (ResizeAppleGpuBars 0: BAR 0x10 256 MB); display sleep (screen off/on) works.
- [ ] Audio out (USB/analog), Bluetooth audio device, one AirDrop/Handoff attempt (known Wi-Fi limits: WIRELESS#1, #4).
- [ ] USB per-port moves (from #35: `verify-live` and enumeration passed over ssh, the stick moves need a person):
      Ryzentosh-PLATFORM `docs/LLMs/bench/USB-PCHECKS.md`, each row's `bench --usb3/--usb2 VID:PID@CTRL:PORT` with a
      USB 3 stick (must land on the row's SS node) and a USB 2 device. Watch the XH00 USB 2 companions (6↔1, 10↔5).

### Known limitation for the 0.1 notes: no system sleep
The GPU-neutral 0.1 boots on the firmware framebuffer (IONDRV) with no GPU driver. On every boot `pmset -g assertions`
lists **`System sleep preventers: .Display_boot`**, and `pmset sleepnow` (with an RTC wake) does nothing: **the system
never sleeps** (bench, E-1/NVMe/hygiene boots, 2026-12-07). The display can still turn off. Every 0.1 sleep/wake check
is therefore N/A, not FAIL; sleep comes with the GPU work (RyzentoshGPU). Release notes wording: "No system sleep in
0.1: without a GPU driver macOS keeps the system awake (the display still sleeps). Planned with the GPU driver."

## 6. Open decisions
- **Decided 2026-12-07 (Orchestrator):** `ResizeAppleGpuBars` 0 (#33); AMFIPass out and OpenHfsPlus in (#33); SIP
  enabled + `SecureBootModel` Default if the kext set allows (3c); `debug=0x100` goes (#32), with EFI#6 as a known
  limitation: under `DisableVariableWrite` OpenRuntime refuses non-volatile writes (`UefiRuntimeServices.c:673`), so
  a panic leaves no NVRAM log. The release notes must say how to collect one: under the shipped SIP-on config
  `debug` alone does nothing (csr 0 restricts kernel debugging, so a panic reboots), so a test boot needs `-v debug=0x100
  keepsyms=1` **and** a csr value with bit 0x1 or 0x8 (e.g. via a one-off config), or `DisableVariableWrite` false if the
  board tolerates it (open item below).
- **Decided 2026-12-07 (Orchestrator, RC split):** `Misc/Debug` ships `AppleDebug` false and `Target` 0 (the RC overlay
  keeps the file log for the soak). `Booter/Quirks/DisableVariableWrite` ships **true**, as validated on every kept
  candidate; the release notes say that panic logs don't persist in NVRAM (EFI#6).

### Known limitations for the 0.1 notes
- **Not tested on the bench:** booting from a USB stick through `BOOTx64.efi` (the bench boots `OpenCore.efi`
  directly; the binary is OpenCore 1.0.8's, hash-checked), the `efibootmgr` boot-entry command, and an HFS+ macOS
  installer volume in the picker (OpenHfsPlus, #33). The soak ran 12 h 27 min, not 24 h. Handoff (no iCloud) and
  Ethernet (no cable) were not tried.
- Wi-Fi/BT need the user-run `fetch-wireless.py` before the first boot (the MtkWireless kexts are not in the zip). Without
  it macOS boots and OpenCore skips both kexts silently (tested: `rc-rel-nowifi`); the script's result is byte-identical
  to the tested tree (ff7646b9).
- AirDrop works but slowly (WIRELESS#24); an iPhone pairs over BT but gets no profile (WIRELESS#12).
- No system sleep (see above).
- Panic logs don't persist (`DisableVariableWrite`) and, with SIP on, a panic reboots: no evidence without a debug boot.
- No Apple Pay / NFC / Secure Element (no Secure Enclave); the first PassKit call per boot waits about 21 s (E-1).
- Apple Secure Boot (Medium, j160): no HFS+ install targets (APFS only).
- `MaxKernel 25.99.99` on RyzentoshCPU and MtkWirelessWifi: macOS 26 (Darwin 25) only; a Darwin 26 macOS drops them.
- Wi-Fi limits: WIRELESS#1 (AWDL on DFS channels) and #4 (router-side outage after re-association).
- Board-specific: the ACPI patches are written against ASUS ROG STRIX B650E-I BIOS 4005 (their comments say so); another
  BIOS may move the patched DSDT code. NVMe `built-in` covers only the M.2 slot at `PciRoot(0x0)/Pci(0x1,0x2)`.
