"""Record the Windows host's power state from inside WSL2, so run conditions are measured, not typed.

Under WSL2 the GPU's power limit is set by the Windows driver and the laptop's
firmware/OEM software, which Linux cannot see. This module asks Windows directly
(via `powershell.exe` through WSL interop) for:

- the power source (`PowerLineStatus`: AC or battery) and battery state;
- the Windows 11 power mode, i.e. the power *overlay*: both the stored AC/DC
  overlay GUIDs (registry) and the *effective* overlay reported by
  `PowerGetEffectiveOverlayScheme` (powrprof.dll);
- the active power plan GUID;
- static context, recorded once: maker and model, video controllers, NVIDIA and
  OEM services and devices (e.g. "NVIDIA Platform Controllers and Framework",
  which implements Dynamic Boost on many laptops).

It changes nothing. Every value the host does not return is null, and a host that
is not WSL gives `{"available": false}`, so a missing signal is never mistaken for
a measured one.

    capdrift-hoststate --once                    # print one snapshot
    capdrift-hoststate --out host.jsonl --interval-s 2 --duration-s 600
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

# Windows power-mode overlay GUIDs. Raw GUIDs are always recorded too; these names
# are for reading reports only and should be checked against the Settings app once.
OVERLAYS = {
    "961cc777-2547-4f9d-8174-7d86181b8a7a": "best_power_efficiency",
    "00000000-0000-0000-0000-000000000000": "balanced",
    "3af9b8d9-7c97-431d-ad78-34a8bfea439f": "better_performance",
    "ded574b5-45a0-4f42-8737-46345c09c238": "best_performance",
}

PS_LOOP = r"""
param([double]$Interval = 0, [int]$Count = 1)
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Windows.Forms
$sig = '[DllImport("powrprof.dll")] public static extern uint PowerGetEffectiveOverlayScheme(out Guid g);' +
       '[DllImport("powrprof.dll")] public static extern uint PowerGetActualOverlayScheme(out Guid g);'
try { Add-Type -MemberDefinition $sig -Name P -Namespace CapDrift } catch {}
function Dyn {
  $ps = [System.Windows.Forms.SystemInformation]::PowerStatus
  $r = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes'
  $eff = $null; $act = $null
  try { $g = [Guid]::Empty; if ([CapDrift.P]::PowerGetEffectiveOverlayScheme([ref]$g) -eq 0) { $eff = $g.ToString() } } catch {}
  try { $g = [Guid]::Empty; if ([CapDrift.P]::PowerGetActualOverlayScheme([ref]$g) -eq 0) { $act = $g.ToString() } } catch {}
  $scheme = ((powercfg /getactivescheme) -join ' ')
  [ordered]@{
    power_line_status = "$($ps.PowerLineStatus)"
    battery_charge_status = "$($ps.BatteryChargeStatus)"
    battery_percent = $ps.BatteryLifePercent
    overlay_ac = $r.ActiveOverlayAcPowerScheme
    overlay_dc = $r.ActiveOverlayDcPowerScheme
    overlay_effective = $eff
    overlay_actual = $act
    active_scheme = $scheme
  }
}
function Static {
  $cs = Get-CimInstance Win32_ComputerSystem
  $vc = @(Get-CimInstance Win32_VideoController | ForEach-Object { "$($_.Name) | driver $($_.DriverVersion)" })
  $pat = 'NVIDIA|Armoury|ASUS|Lenovo|Vantage|Legion|Alienware|Dell|MSI|OMEN|HP |Razer|Gigabyte|Aorus|Control Center|Gaming|Clevo|Thermal|Performance'
  $svc = @(Get-Service | Where-Object { $_.DisplayName -match $pat } | ForEach-Object { "$($_.DisplayName) [$($_.Status)]" })
  $dev = @(Get-PnpDevice | Where-Object { $_.FriendlyName -match 'NVIDIA|Platform Controllers|Dynamic Boost' } | ForEach-Object { "$($_.FriendlyName) [$($_.Status)]" })
  [ordered]@{ manufacturer = $cs.Manufacturer; model = $cs.Model; video_controllers = $vc; services = $svc; devices = $dev }
}
$i = 0
while ($true) {
  $o = Dyn
  if ($i -eq 0) { $o['static'] = Static }
  [Console]::Out.WriteLine(($o | ConvertTo-Json -Depth 4 -Compress))
  [Console]::Out.Flush()
  $i++
  if ($Count -gt 0 -and $i -ge $Count) { break }
  Start-Sleep -Milliseconds ([int]($Interval * 1000))
}
"""


def powershell() -> str | None:
    for c in (shutil.which("powershell.exe"),
              "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"):  # fmt: skip
        if c and Path(c).exists():
            return c
    return None


def _cmd(interval_s: float, count: int) -> list[str] | None:
    ps = powershell()
    if ps is None:
        return None
    script = PS_LOOP.replace("param([double]$Interval = 0, [int]$Count = 1)",
                             f"$Interval = {interval_s}; $Count = {count}")  # fmt: skip
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    return [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc]


def overlay_name(guid: str | None) -> str | None:
    if not guid:
        return None
    return OVERLAYS.get(guid.strip().lower(), f"unknown:{guid}")


def derive(raw: dict[str, Any]) -> dict[str, Any]:
    """Add `power_source` and `power_mode` (the overlay in force for that source)."""
    line = (raw.get("power_line_status") or "").lower()
    source = {"online": "ac", "offline": "battery"}.get(line)
    stored = raw.get("overlay_dc") if source == "battery" else raw.get("overlay_ac")
    guid = raw.get("overlay_effective") or stored
    out = dict(raw)
    pct = raw.get("battery_percent")
    if isinstance(pct, (int, float)) and 0 <= pct <= 1:  # .NET reports a fraction (0.55 = 55 %)
        out["battery_percent"] = round(100 * pct, 1)
    out["power_source"] = source
    out["power_mode"] = overlay_name(guid)
    out["power_mode_from"] = "effective" if raw.get("overlay_effective") else "registry"
    return out


def parse_line(line: str) -> dict[str, Any] | None:
    line = line.strip()
    if not line.startswith("{"):
        return None
    try:
        return derive(json.loads(line))
    except json.JSONDecodeError:
        return None


def snapshot(timeout_s: float = 60) -> dict[str, Any]:
    cmd = _cmd(0, 1)
    if cmd is None:
        return {"available": False, "reason": "powershell.exe not found (not WSL, or interop off)"}
    t = time.time()
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s, stdin=subprocess.DEVNULL)
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": repr(exc)}
    for line in out.stdout.splitlines():
        rec = parse_line(line)
        if rec is not None:
            return {"available": True, "t_wall": t, "query_s": round(time.time() - t, 2), **rec}
    return {"available": False, "reason": "no JSON from powershell", "stderr": out.stderr[-2000:]}


def normalise(x: str | None) -> str:
    return (x or "").strip().lower().replace("-", "_").replace(" ", "_")


def check_declared(conditions: dict[str, Any], observed: dict[str, Any]) -> list[str]:
    """Mismatches between the declared run conditions and the measured host state."""
    if not observed.get("available"):
        return []
    problems = []
    src, mode = normalise(conditions.get("power_source")), normalise(conditions.get("power_mode"))
    if src and observed.get("power_source") and src != observed["power_source"]:
        problems.append(f"power_source declared {src!r}, host reports {observed['power_source']!r}")
    if mode and observed.get("power_mode") and mode != observed["power_mode"]:
        problems.append(f"power_mode declared {mode!r}, host reports {observed['power_mode']!r}")
    return problems


class Poller:
    """Background host-state recorder: one PowerShell process, one JSON line per interval."""

    def __init__(self, out: Path, interval_s: float = 5.0):
        self.out, self.interval_s = out, interval_s
        self.proc: subprocess.Popen | None = None
        self.thread: threading.Thread | None = None
        self.n = 0

    def start(self) -> bool:
        cmd = _cmd(self.interval_s, 0)
        if cmd is None:
            return False
        self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.thread = threading.Thread(target=self._pump, daemon=True)
        self.thread.start()
        return True

    def _pump(self) -> None:
        assert self.proc is not None and self.proc.stdout is not None
        with open(self.out, "w", buffering=1) as f:
            for line in self.proc.stdout:
                rec = parse_line(line)
                if rec is not None:
                    f.write(json.dumps({"t_wall": time.time(), **rec}) + "\n")
                    self.n += 1

    def stop(self) -> int:
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.thread is not None:
            self.thread.join(5)
        return self.n


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--once", action="store_true", help="print one snapshot and exit")
    p.add_argument("--out", type=Path)
    p.add_argument("--interval-s", type=float, default=5.0)
    p.add_argument("--duration-s", type=float, default=None)
    a = p.parse_args(argv)
    if a.once or a.out is None:
        print(json.dumps(snapshot(), indent=2))
        return
    poller = Poller(a.out, a.interval_s)
    if not poller.start():
        raise SystemExit("powershell.exe not found: host state is only available under WSL")
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    stop.wait(a.duration_s)
    print(f"wrote {poller.stop()} host-state records to {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
