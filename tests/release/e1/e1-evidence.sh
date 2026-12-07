#!/bin/sh
# SPDX-License-Identifier: BSD-3-Clause
# E-1 evidence (RyzentoshSSE removed; ownback/Ryzentosh-PLATFORM#4 test plan). Run on the bench as the logged-in user,
# over ssh, once the desktop is up (auto-login). Read-only for the system: it writes only below $OUT (a fresh mode-0700
# directory under ~/Library/Logs/ryzentosh-e1, so nobody else can plant files in the probe build), launches Safari,
# the System Settings Wallet pane and Music (as the test plan asks), runs a small PassKit timing probe built into $OUT,
# and at the end terminates only the apps it started. Side effects outside $OUT: LaunchServices registers E1Probe.app
# and the launched apps write their usual state. No sudo, no ESP, no NVRAM.
# Usage (about 4 minutes; detach it so an ssh drop doesn't cut it short):
#   nohup sh e1-evidence.sh <label> > /dev/null 2>&1 &     label e.g. "baseline" or "e1"
#   cat ~/Library/Logs/ryzentosh-e1/last-<label>            the output directory; finished when its steps.txt ends in "done"
set -u
LABEL="${1:-e1}"
case "$LABEL" in *[!A-Za-z0-9_-]*|'') echo "label: letters, digits, _ and - only" >&2; exit 2;; esac
BASE="$HOME/Library/Logs/ryzentosh-e1"
umask 077
mkdir -p "$BASE" && chmod 700 "$BASE" || exit 1
OUT=$(mktemp -d "$BASE/${LABEL}-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX") && cd "$OUT" || exit 1
echo "$OUT" > "$BASE/last-$LABEL"
STEP=steps.txt
mark() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%S.000Z)" "$1" >> "$STEP"; }

# --- boot and candidate identity -------------------------------------------------------------------------------------
{ sysctl -n kern.boottime; sysctl -n kern.bootargs; uptime; sw_vers -buildVersion; id -u; } > boot.txt 2>&1
kmutil showloaded --list-only 2>/dev/null | grep -F 'org.ryzentosh.' > kexts-ryzentosh.txt
kmutil showloaded --list-only > kexts-all.txt 2>&1
ioreg -l -w0 -r -c AppleSSE > ioreg-applesse-class.txt 2>&1
ioreg -l -w0 -r -n AppleSSE > ioreg-applesse-name.txt 2>&1
stat -f '%m %N' /Library/Logs/DiagnosticReports/* "$HOME"/Library/Logs/DiagnosticReports/* > diagnostics-before.txt 2>/dev/null
/usr/bin/log show --last boot --style compact --predicate 'process == "kernel" AND eventMessage CONTAINS "Darwin Kernel Version"' > banner.txt 2> banner.err
/usr/bin/log show --last boot --style compact --predicate 'process == "WindowServer"' | sed -nE 's/.* WindowServer\[([0-9]+):.*/\1/p' | sort -un > ws-pids.txt

# --- the PassKit timing probe (test plan step 3), built here as a background app so it runs in the GUI session --------
mkdir -p E1Probe.app/Contents/MacOS
cat > E1Probe.app/Contents/Info.plist <<'PL'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>E1Probe</string>
<key>CFBundleIdentifier</key><string>org.ryzentosh.e1probe</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleName</key><string>E1Probe</string>
<key>LSUIElement</key><true/>
</dict></plist>
PL
cat > probe.swift <<'SW'
import PassKit
import Foundation
let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "/dev/stdout"
let s = Date()
try? "started\n".write(toFile: out + ".started", atomically: true, encoding: .utf8)
let ok = PKPaymentAuthorizationController.canMakePayments()
let line = "\(ok) \(String(format: "%.3f", Date().timeIntervalSince(s)))\n"
try? line.write(toFile: out, atomically: true, encoding: .utf8)
SW
if swiftc -O -module-cache-path "$OUT/mc" probe.swift -o E1Probe.app/Contents/MacOS/E1Probe > probe-build.txt 2>&1; then
  codesign -s - --force E1Probe.app >> probe-build.txt 2>&1
  echo built >> probe-build.txt
fi
runprobe() {  # $1 = result file; waits up to 90 s; a probe still blocked then leaves $1.timeout (it may finish later)
  rm -f "$1" "$1.started" "$1.timeout"
  mark "probe $1 open"
  open -n -g "$OUT/E1Probe.app" --args "$OUT/$1" >> probe-open.txt 2>&1
  i=0; while [ ! -s "$1" ] && [ $i -lt 90 ]; do sleep 1; i=$((i+1)); done
  [ -s "$1" ] || echo "no answer after 90 s" > "$1.timeout"
  mark "probe $1 done"
}

# --- test plan steps 2-5 ---------------------------------------------------------------------------------------------
launchctl print "gui/$(id -u)/com.apple.passd" > passd-before.txt 2>&1
launchctl print system/com.apple.nfcd > nfcd-before.txt 2>&1
launchctl print system/com.apple.seld > seld-before.txt 2>&1
launchctl print "gui/$(id -u)/com.apple.seserviced" > seserviced-before.txt 2>&1
for p in Safari Music "System Settings"; do pgrep -x "$p" > /dev/null && echo "$p"; done > apps-running-before.txt
mark "safari open";   open -g -a Safari; sleep 10
if grep -q '^built' probe-build.txt; then runprobe probe-cold.txt; sleep 5; runprobe probe-warm.txt; else echo no-probe > probe-cold.txt; echo no-probe > probe-warm.txt; fi
mark "settings open"; open -g "x-apple.systempreferences:com.apple.WalletSettingsExtension" >> open-settings.txt 2>&1; sleep 10
mark "music open";    open -g -a Music; sleep 10
mark "idle 120 s";    sleep 120
mark "read logs"

# --- logs and state after the steps ----------------------------------------------------------------------------------
# process != "log": /usr/bin/log logs its own arguments (com.apple.log "log run noninteractively … args: …"), so an
# unfiltered query matches itself and shows up as a retry in a process called "log" (seen on the bench 2026-12-07).
/usr/bin/log show --last boot --style json --predicate 'process != "log" AND eventMessage CONTAINS "AppleSSE service not found"' > sse-retries.json 2> sse-retries.err
/usr/bin/log show --last boot --style json --predicate 'senderImagePath ENDSWITH "libAppleSSE.dylib"' > libapplesse.json 2> libapplesse.err
/usr/bin/log show --last boot --style json --predicate 'process == "launchd" AND eventMessage CONTAINS "Successfully spawned" AND (eventMessage CONTAINS "passd" OR eventMessage CONTAINS "nfcd" OR eventMessage CONTAINS "seld" OR eventMessage CONTAINS "seserviced" OR eventMessage CONTAINS "com.apple.Dock")' > spawns.json 2> spawns.err
/usr/bin/log show --last boot --style json --predicate 'process == "nfcd" AND eventMessage CONTAINS "Nfcd started"' > nfcd-started.json 2> nfcd-started.err
/usr/bin/log show --last boot --style compact --predicate '(process == "WindowServer" OR process == "runningboardd" OR process == "spindump") AND (eventMessage CONTAINS[c] "not responding" OR eventMessage CONTAINS[c] "unresponsive" OR eventMessage CONTAINS[c] "hang detected" OR eventMessage CONTAINS[c] " is hung")' > hangs.txt 2> hangs.err
launchctl print "gui/$(id -u)/com.apple.passd" > passd-after.txt 2>&1
launchctl print system/com.apple.nfcd > nfcd-after.txt 2>&1
launchctl print system/com.apple.seld > seld-after.txt 2>&1
launchctl print "gui/$(id -u)/com.apple.seserviced" > seserviced-after.txt 2>&1
launchctl print system/com.apple.seserviced > seserviced-system-after.txt 2>&1
stat -f '%m %N' /Library/Logs/DiagnosticReports/* "$HOME"/Library/Logs/DiagnosticReports/* > diagnostics-after.txt 2>/dev/null
for p in Safari Music "System Settings"; do grep -qx "$p" apps-running-before.txt || pkill -TERM -x "$p" 2>/dev/null; done
mark "done"
echo "$OUT"
