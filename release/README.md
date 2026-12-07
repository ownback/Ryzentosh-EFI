<!-- SPDX-License-Identifier: BSD-3-Clause -->
# Release 0.1.0-alpha: EFI packaging notes (for the release-manager)

Plan: control plane `docs/LLMs/RELEASE-0.1.md`. This page is the EFI side: what goes into the zip, what must stay out,
how the release config differs from the bench candidates, and how to build the manifest and checksums. It is a
**skeleton**: the bench steps (E-1, USB, NVMe + boot-args, RyzentoshCPU) decide the final kext list; the RC freezes it.

## 1. The release config is not the bench config
Every bench candidate is the **dev EFI** (PR #25) plus one change. The dev EFI carries an overlay that only makes sense
on the reference machine's dev installation (it hides the owner's daily macOS and autostarts the test container). The
zip must not ship that overlay. Release config = final passed candidate, then:

| Key | Bench (dev EFI) | Release | Why |
|---|---|---|---|
| `Misc/Boot/InstanceIdentifier` | `RZTEST` | `""` | Only for the bench's `.contentVisibility` hiding |
| `Misc/Security/ScanPolicy` | `0x80103` (APFS on NVMe only) | `0` | A user must be able to boot a USB installer (HFS+) and other disks |
| `Misc/Security/AllowSetDefault` | `false` | `true` | Users set their default with Ctrl+Enter |
| `Misc/Boot/HideAuxiliary`, `Timeout` | `true`, `5` | `true`, `5` | Same (OpenCore's sample values) |
| `PlatformInfo/Generic` identity | injected at staging | placeholders, `SystemProductName` = `MacPro7,1` | The user runs `prepare-config.py` (section 3) |
| `Kernel/Patch` | AMD_Vanilla injected at staging | own patch only (AGDP) | AMD_Vanilla has no licence: `kernel-patches.json` + `prepare-config.py` |
| `NVRAM/Add/…/prev-lang:kbd` | the owner's keyboard | remove (macOS asks at first boot) | Personal setting |

The RC soak runs on the bench, so the RC **test** tree is the release config **plus** the overlay rows 1–3 (otherwise
the bench would autostart the daily installation). The zip gets the release config without them. Both are generated,
never hand-edited apart: the release-manager checks that they differ in exactly those keys (plistlib walk).

## 2. What may ship (licences)
| Item | Licence | Ship? | Note |
|---|---|---|---|
| OpenCore 1.0.8 (`OpenCore.efi`, `OpenRuntime.efi`, `OpenShell.efi`), config structure | BSD-3-Clause | yes | `LICENSES/BSD-3-Clause-OpenCorePkg.txt` |
| `HfsPlus.efi` (OcBinaryData) | **Apple proprietary** | **no** | Replace with `OpenHfsPlus.efi` from the OpenCorePkg 1.0.8 zip (BSD, open, about 3× slower). Boot-relevant: needs a candidate boot (fold into step 4 or the RC) |
| Lilu 1.7.2, VirtualSMC 1.3.8, NVMeFix 1.1.3, RestrictEvents 1.1.6 | BSD-3-Clause | yes | Upstream release zips, pinned in `EFI/BINARIES.sha256` |
| MtkWirelessWifi 1.1.3 | GPL-2.0-only | yes, with notice | Binary + `COPYING` + source link `https://github.com/Dino-VN/MtkWireless/tree/v1.1.3` (written offer not needed when the source link sits next to the binary) |
| MtkWirelessBT 1.1.3 | GPL-3.0-only (+ google-libsbc LICENSE/NOTICE inside the bundle) | yes, with notice | Same source link; keep the bundled libsbc files (FAT may rename them `FSCK0000.000`: package from the release zip, not from an ESP) |
| BlueToolFixup 2.7.2 (BrcmPatchRAM) | GPL-2.0 | yes, with notice | Source link `https://github.com/acidanthera/BrcmPatchRAM/tree/2.7.2` |
| RyzentoshPlatform, RyzentoshCPU (if their steps pass) | BSD-3-Clause | yes | Our releases, pinned by zip sha256 |
| SSDT-CPUR / SSDT-EC-USBX (Ryzentosh-ACPI v0.1.0) | MIT | yes | Pin in the manifest: release `https://github.com/ownback/Ryzentosh-ACPI/releases/tag/v0.1.0` (tag @ 3a32487; `SHA256SUMS` asset sha256 `bcdf3f62f5f7307134ed7bf8fc2b1c90766847162a2e625796307001a5b53a24`). `SSDT-CPUR-B650EI.aml` `da5bf6ea53b8ecc23ec20f102d217ebd2f4a1c4e095ed01ff658f7268df92db4`, `SSDT-EC-USBX-B650EI.aml` `f651e3f745f2b6008ac57bbb565589b3828c6cc703c9eeed6d1c406c75897d96`: byte-identical to d079c0c's (ACPI Lead, cmp, 2026-12-07), so the provenance switch needs no boot and no v0.1.1. Licence text and source: the release's source archive (`src/`, `PROVENANCE.md`, `LICENSES/`) |
| **AMFIPass** 1.4.1 | **closed source, all rights reserved** | **no** | Must leave before the zip: it was only for Vermilion's accelerator; remove together with `ipc_control_port_options=0` (KEXTS.md). Needs a candidate boot (step 4) |
| USBToolBox 1.2.0 | **no licence** | **no** | Leaves in the USB step. If that step fails, there is no shippable USB map: 0.1 then needs a decision |
| UTBMap | MIT | (leaves in the USB step) | |
| AppleMCEReporterDisabler | none stated (acidanthera, codeless) | only if the CPU step slips | Ask the owner before shipping a file with no stated licence |
| SMCProcessorAMD 1.0.1 | BSD-3-Clause | only if the CPU step slips | |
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

## 4. Manifest and checksums (release-manager)
- Build the zip from a clean tree: the final candidate package plus the release config (section 1), never from an ESP.
- `manifest.json`: for every file under `EFI/`: path, sha256, size, source (upstream zip URL + its sha256, or our repo +
  tag), licence. `EFI/BINARIES.sha256` is the per-file truth for the binaries; the release adds `config.plist` and the
  licence files.
- `SHA256SUMS` over the zip and `manifest.json`; the release notes quote the zip sha256 and the efi-stage `sha_tree` of
  `EFI/OC` (method in the candidate PRs).
- Licence files in the zip: `LICENSE` (BSD-3-Clause, this repo), `LICENSES/` (OpenCorePkg BSD, MIT for the SSDTs, the
  GPL-2.0 and GPL-3.0 texts), `NOTICE.md` with the source links of section 2.
- Privacy check before upload: no serial, MLB, UUID, ROM/MAC, home path or personal name in any file of the zip
  (`PlatformInfo` must still hold placeholders; `prev-lang:kbd` gone).

## 5. Open decisions (not taken here)
- `Booter/Quirks/ResizeAppleGpuBars` (E3): today `10` (1 GB, set for the GPU work; ocvalidate's "unstable with sleep-wake").
  OpenCore documents `0` as the only supported value and `-1` as off. For a GPU-neutral release `0` is the documented
  choice; it changes the dGPU BAR the firmware framebuffer lives in, so it needs a candidate boot (display + sleep/wake).
- SIP (`csr-active-config` 030a0000) and `SecureBootModel` Disabled were set for the Vermilion/AMFIPass stack. Whether
  0.1 ships with SIP enabled is an owner decision (rule: no SIP/AMFI change without one).
- `debug=0x100` removal loses the on-screen panic (EFI#6: panic-log persistence under `DisableVariableWrite` is
  unproven). The release notes must say how to collect a panic.
