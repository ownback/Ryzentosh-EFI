<!-- SPDX-License-Identifier: BSD-3-Clause -->

# AMD_Vanilla desk check: the PENRYN patch and the PAT patch on 25G241

Request: Root Orchestrator, 2026-12-07, from the prior-art survey (ownback/Ryzentosh#15). Release config: main `cacd04d`
(EFI 0.1.0-alpha). Patches: AMD_Vanilla `eaf52ef` `patches.plist`, as `kernel-patches.json` pins it (injected by efi-stage,
not committed: AMD_Vanilla has no licence, so no patch bytes are copied here).
Method: read-only. KDK 26.7.1 25G241 `kernel` (LC_UUID `1291d44a-c0cd-3ac7-a9e4-ca2749b33959` = the booted `kern.uuid`),
its symbol table, a masked byte search, `xcrun objdump` read on the bench (not reproduced here), live `sysctl`, and the
OpenCorePkg source (`repositories/OpenCorePkg`, master `ebea824`). No config change, no ESP write.
Author: Project Lead, claude-opus-5-5/high.

## 1. PENRYN (`_cpuid_set_cpufamily | Force CPUFAMILY_INTEL_PENRYN | 11.3+`, upstream index 14): applies

- **The claim** (liberator audit, via #15): its `Base` is `"_cpuid_set_info "` with a trailing space, so it can never
  match. **verified:** the trailing space is in upstream `patches.plist`, and the 25G241 kernel's symbol table has only
  `_cpuid_set_info` (no trailing space; `_cpuid_set_cpufamily` doesn't exist as a symbol on 25G241, it's inlined).
- **But OpenCore strips it. verified (source):** `OcXmlLib.c` `XmlParseContent` skips leading whitespace and drops
  trailing whitespace ("Ignore tailing whitespace", `IsAsciiSpace`) from every XML text node. So OpenCore's `Base` is
  `_cpuid_set_info`, and `PatcherGetSymbolAddressValue` (exact `AsciiStrCmp`) finds it. A loader that doesn't trim
  (a custom one, or Python `plistlib`) would see the space and fail. That is where the "never matches" finding is true.
- **The site. verified:** the masked Find occurs exactly once in the kernel, at `_cpuid_set_info+0x1248`. That's the
  vendor family test right after the GenuineIntel `strncmp`, whose panic branch patch 12 removes. Without the patch an
  AMD CPU (family 0x19, reported 25) takes the "not family 6" branch and `cpuid_cpufamily` stays 0 (unknown). The
  replacement loads `CPUFAMILY_INTEL_PENRYN` and jumps to the same store, keeping the original branch offset.
- **Live evidence. verified:** `hw.cpufamily` = 2028621756 = `0x78ea4fbc` = `CPUFAMILY_INTEL_PENRYN` on the current
  boot (postrc, staged 425f0c29; the same patches as the release config). Nothing else in our config sets it:
  `ProvideCurrentCpuInfo` patches TSC/FSB and MSR 0x35, and the Cpuid1Data path is unused.
- **The OpenCore file log doesn't help here:** our logs on the ESP are cut after about 100 lines and contain no
  kernel-patcher lines.
- **Recommendation:** no change. Our own tools read the plist with `plistlib`, so they keep the space. That's harmless
  today (efi-stage's duplicate check compares upstream with own patches only). A new loader or validator must trim
  strings like OpenCore, or flag this patch.

## 2. PAT (`_mtrr_update_action | Fix PAT | 15.0+`, upstream index 23, Algrey / Zormeister): enabled, applies, costs WC

- **Enabled. verified:** index 23 is `Enabled` true for kernels 24.0.0–25.99.99, which covers 25.6.0. Index 21 (the
  pre-15.0 shape) is out of range, and the Shaneee variants 22 and 24 are disabled. The masked Find matches **2** sites
  in the 25G241 kernel (Count 0 = all), both of XNU's PAT writes in `mtrr_update_action`.
- **What XNU does unpatched. verified (bytes) + public XNU:** it reads `IA32_PAT` (MSR 0x277), changes only PA6
  (`and edx, 0xFF00FFFF; or edx, 0x00010000`), and writes it back. So PA6 = 0x01 = **WC**, and the other seven entries
  stay as the firmware left them. XNU uses PA6 for `VM_WIMG_WCOMB` mappings (public `pmap` source; verify on 25G241).
- **What the patch writes:** the fixed value `IA32_PAT = 0x0007010600070106`, whatever the firmware had. Per entry:
  - PA0, PA4 = WB;
  - PA1, PA5 = **WC**;
  - PA2, PA6 = **UC-**;
  - PA3, PA7 = UC.
- **Correction to anathema's note §5:** that value isn't the power-on default. The default is `0x0007040600070406`
  (WB, **WT**, UC-, UC); 0x01 is WC, not WT.
- **Cost:**
  - Every write-combining mapping XNU makes through PA6 (framebuffer, later GPU BARs) becomes **UC-**. UC- turns
    into WC only where an MTRR says WC, and firmware usually marks MMIO UC, not WC (unverified on this board).
  - XNU's write-through mappings (PWT, PA1) silently become WC. That's rare, but it is a semantic change.
  - On the GPU-neutral 0.1, WindowServer renders in software into the GOP framebuffer. Every framebuffer store is then
    likely an uncached PCIe write. Probably a visible UI cost, not measured yet.
  - In the GPU phase, PA6 = UC- would hit BAR uploads too.
- **Why AMD_Vanilla has it:** its README gives no root cause. It says Algrey's patch "will work for all GPUs and doesn't
  affect audio but doesn't improve performance". Shaneee's variant (all entries WB) speeds up AMD GPUs but can stop
  NVIDIA from booting and break HDMI/DP audio. On TRX40 both are "not required; disabling them will result in GPU
  performance improvements". **inferred:** the patch exists because XNU keeps the firmware's other PAT entries and some
  AMD firmware programs a non-default PAT. A fixed full value avoids that, and the price is PA6.
- **Recommendation:** keep it in 0.1 (shipped, soaked, upstream default). For the GPU phase, one candidate at a time,
  under the lock:
  1. Read the firmware's PAT on this board from Linux (owner's Linux boot: `rdmsr 0x277`, msr-tools).
  2. If it is the default `0x0007040600070406`: candidate A disables index 23. XNU's own read-modify-write then gives
     `0x0001040600070406`, with PA6 = WC and nothing else changed.
  3. If it isn't the default: candidate B is an own patch writing that same fixed value, `0x0001040600070406`.
  4. Measure before and after with a framebuffer fill/blit test on the GOP framebuffer and the boot-to-desktop time.
  5. Watch HDMI/DP audio and stability. These are the failure modes AMD_Vanilla names.
