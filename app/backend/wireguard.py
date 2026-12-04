"""WireGuard backend: profile discovery, status, connect/disconnect."""
from __future__ import annotations

import json
import logging
import re
import subprocess
import time
from pathlib import Path

from app.backend import privilege
from app.config import settings
from app.utils.logging_setup import safe_log

DEFAULT_WG_DIR = "/etc/wireguard"
HANDSHAKE_TIMEOUT = 180
VALID_PROFILE_RE = re.compile(r"^[a-zA-Z0-9_-]+$")
ALLOWED_ACTIONS = ("up", "down")
OP_TIMEOUT = 30


# ---------------------------------------------------------------- discovery
def list_profiles_privileged() -> dict:
    try:
        proc = privilege.run_helper(timeout=OP_TIMEOUT)
    except Exception as e:
        return {"ok": False, "error": "spawn_failed", "detail": str(e)}

    if proc.returncode != 0:
        return {"ok": False, "error": "helper_failed", "detail": (proc.stderr or proc.stdout).strip()}

    try:
        parsed = json.loads(proc.stdout.strip())
        if parsed.get("ok") is True and isinstance(parsed.get("profiles"), list):
            return {"ok": True, "profiles": parsed["profiles"]}
        return {"ok": False, "error": "bad_output", "detail": proc.stdout.strip()}
    except Exception as e:
        return {"ok": False, "error": "parse_failed", "detail": str(e)}


# ---------------------------------------------------------------- status
def list_active_interfaces() -> list[str]:
    """Returns a list of all currently active WireGuard interfaces."""
    try:
        # Use 'wg show interfaces' directly. This usually works without root.
        proc = subprocess.run(
            [settings.WG_PATH, "show", "interfaces"],
            capture_output=True, text=True, timeout=5, check=False
        )
        if proc.returncode == 0:
            return proc.stdout.strip().split()
    except Exception:
        pass
    return []

def get_status() -> dict:
    """Read-only kernel status."""
    result = {"state": "disconnected", "interface": None, "detail": ""}
    
    try:
        # First, get all active interfaces
        active = list_active_interfaces()
        
        # If none, try 'ip link show' just in case 'wg' is hiding them
        if not active:
            ip_proc = subprocess.run(["/usr/sbin/ip", "link", "show"], capture_output=True, text=True, timeout=5)
            for line in ip_proc.stdout.splitlines():
                if "wireguard" in line.lower():
                    parts = line.split(":")
                    if len(parts) >= 2:
                        active.append(parts[1].strip())

        if not active:
            return result

        # We have at least one active interface. Pick the first one.
        wg_iface = active[0]
        result["interface"] = wg_iface
        result["state"] = "connected"

        # Try handshake (might fail without sudo, but that's okay)
        hs = subprocess.run(
            [settings.WG_PATH, "show", wg_iface, "latest-handshakes"],
            capture_output=True, text=True, timeout=5, check=False
        )
        
        if hs.returncode == 0:
            now = time.time()
            for line in hs.stdout.strip().splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    try:
                        if 0 < int(parts[1]) and (now - int(parts[1])) < HANDSHAKE_TIMEOUT:
                            result["state"] = "connected"
                            result["detail"] = ""
                            break
                    except ValueError:
                        pass
        else:
            result["detail"] = "Connected (unprivileged status)"
            
    except Exception as e:
        result["state"] = "error"
        result["detail"] = str(e)
        
    return result


# ---------------------------------------------------------------- connect/disconnect
def _run_privileged_wg(action: str, profile: str) -> dict:
    if action not in ALLOWED_ACTIONS:
        return {"success": False, "message": "Invalid action."}
    if not VALID_PROFILE_RE.match(profile):
        return {"success": False, "message": "Invalid profile name."}
    
    try:
        proc = privilege.run_privileged([settings.WG_QUICK_PATH, action, profile], timeout=OP_TIMEOUT)
    except Exception as e:
        return {"success": False, "message": str(e)}

    if proc.returncode == 0:
        return {"success": True, "message": "Success"}
    
    detail = (proc.stderr or proc.stdout or "").strip() or "Unknown error"
    return {"success": False, "message": detail}

def connect(profile: str) -> dict:
    """Connects to a VPN profile. Disconnects ALL other interfaces first."""
    # 1. Aggressively tear down ALL existing WireGuard interfaces
    active = list_active_interfaces()
    for iface in active:
        # Force it down via wg-quick
        privilege.run_privileged([settings.WG_QUICK_PATH, "down", iface], timeout=10)
        # Also do a hard delete via ip link just to be sure
        privilege.run_privileged(["/usr/sbin/ip", "link", "delete", "dev", iface], timeout=5)

    # Wait a moment for the kernel to settle
    time.sleep(0.5)

    # 2. Bring up the new profile
    return _run_privileged_wg("up", profile)

def disconnect(profile: str) -> dict:
    """Disconnects a specific interface, but tries to clean up all if possible."""
    # If the profile is already active, bring it down
    res = _run_privileged_wg("down", profile)
    
    # As a safety net, if any interfaces remain active, tear them down too
    remaining = list_active_interfaces()
    for iface in remaining:
        privilege.run_privileged([settings.WG_QUICK_PATH, "down", iface], timeout=10)
        privilege.run_privileged(["/usr/sbin/ip", "link", "delete", "dev", iface], timeout=5)
        
    return res

def wait_for_state(expected_state: str, expected_interface: str | None,
                   timeout: float = 4.0, interval: float = 0.25) -> dict:
    deadline = time.monotonic() + timeout
    last = {"state": "unknown", "interface": None, "detail": ""}
    while time.monotonic() < deadline:
        last = get_status()
        if last["state"] == expected_state:
            if expected_state == "connected" and expected_interface:
                if last.get("interface") == expected_interface:
                    return last
            elif expected_state == "disconnected":
                return last
        time.sleep(interval)
    return last
