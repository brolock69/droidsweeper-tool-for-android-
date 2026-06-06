"""
DroidSweeper - ADB Orchestration Engine
Handles all low-level communication with the Android Debug Bridge.
"""

import subprocess
import os
import json
import threading
from typing import List, Dict, Tuple, Optional


class ADBEngine:
    """Handles all low-level communication with the Android Debug Bridge."""

    def __init__(self, adb_path: str = "adb"):
        self.adb_path = adb_path
        self._lock = threading.Lock()

    def _run_cmd(self, args: List[str], timeout: int = 30) -> Tuple[bool, str]:
        """Executes an ADB command and returns (success, output)."""
        try:
            startupinfo = None
            if os.name == "nt":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            with self._lock:
                process = subprocess.Popen(
                    [self.adb_path] + args,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    startupinfo=startupinfo,
                )
                stdout, stderr = process.communicate(timeout=timeout)

            if process.returncode == 0:
                return True, stdout.strip()
            else:
                return False, stderr.strip() or stdout.strip()

        except FileNotFoundError:
            return False, "ADB executable not found. Please install Android Platform Tools."
        except subprocess.TimeoutExpired:
            process.kill()
            return False, f"Command timed out after {timeout}s."
        except Exception as exc:
            return False, str(exc)

    def check_connection(self) -> Tuple[bool, str]:
        """Returns (connected, device_serial_or_error_message)."""
        success, output = self._run_cmd(["devices", "-l"])
        if not success:
            return False, output

        lines = [l for l in output.split("\n")[1:] if l.strip()]
        for line in lines:
            parts = line.split()
            if len(parts) >= 2:
                serial = parts[0]
                state = parts[1]
                if state == "device":
                    return True, serial
                if state == "unauthorized":
                    return False, f"Device {serial} is UNAUTHORIZED — check your phone screen."
                if state == "offline":
                    return False, f"Device {serial} is OFFLINE — try unplugging and reconnecting."

        return False, "No devices detected. Enable USB Debugging in Developer Options."

    def get_device_info(self) -> Dict[str, str]:
        """Returns a dictionary of device properties."""
        props = {
            "model": "ro.product.model",
            "brand": "ro.product.brand",
            "android_version": "ro.build.version.release",
            "sdk": "ro.build.version.sdk",
            "build_id": "ro.build.id",
            "security_patch": "ro.build.version.security_patch",
            "serial": "ro.serialno",
            "cpu_abi": "ro.product.cpu.abi",
        }
        result = {}
        for key, prop in props.items():
            ok, val = self._run_cmd(["shell", "getprop", prop])
            result[key] = val.strip() if ok else "Unknown"
        return result

    def get_installed_packages(self, include_system: bool = True, include_3p: bool = True) -> List[str]:
        """Returns a list of installed package names, with optional filters."""
        args = ["shell", "pm", "list", "packages"]
        if include_system and not include_3p:
            args.append("-s")
        elif include_3p and not include_system:
            args.append("-3")

        success, output = self._run_cmd(args, timeout=60)
        if not success:
            return []

        packages = []
        for line in output.split("\n"):
            if line.startswith("package:"):
                packages.append(line.replace("package:", "").strip())
        return sorted(packages)

    def get_package_state(self, package_name: str) -> str:
        """Returns 'enabled', 'disabled', or 'not_installed'."""
        ok, out = self._run_cmd(["shell", "pm", "list", "packages", "-d", package_name])
        if ok and package_name in out:
            return "disabled"
        ok, out = self._run_cmd(["shell", "pm", "list", "packages", package_name])
        if ok and package_name in out:
            return "enabled"
        return "not_installed"

    def disable_package(self, package_name: str) -> Tuple[bool, str]:
        """Freezes an app without deleting data (reversible)."""
        success, out = self._run_cmd(
            ["shell", "pm", "disable-user", "--user", "0", package_name]
        )
        return success, out

    def enable_package(self, package_name: str) -> Tuple[bool, str]:
        """Re-enables a previously frozen app."""
        success, out = self._run_cmd(["shell", "pm", "enable", package_name])
        return success, out

    def uninstall_package(self, package_name: str, keep_data: bool = True) -> Tuple[bool, str]:
        """Uninstalls an app for user 0. Pass keep_data=False to wipe app data too."""
        cmd = ["shell", "pm", "uninstall"]
        if keep_data:
            cmd.append("-k")
        cmd += ["--user", "0", package_name]
        success, out = self._run_cmd(cmd)
        return success, out

    def reinstall_package(self, package_name: str) -> Tuple[bool, str]:
        """Restores a package that was uninstalled for user 0."""
        success, out = self._run_cmd(
            ["shell", "cmd", "package", "install-existing", "--user", "0", package_name]
        )
        return success, out

    def clear_app_data(self, package_name: str) -> Tuple[bool, str]:
        """Wipes all cache and data for an app."""
        success, out = self._run_cmd(["shell", "pm", "clear", package_name])
        return success, out

    def force_stop(self, package_name: str) -> Tuple[bool, str]:
        """Force-stops a running application."""
        success, out = self._run_cmd(["shell", "am", "force-stop", package_name])
        return success, out

    def revoke_permission(self, package_name: str, permission: str) -> Tuple[bool, str]:
        """Revokes a runtime permission from a package."""
        success, out = self._run_cmd(
            ["shell", "pm", "revoke", package_name, permission]
        )
        return success, out

    def grant_permission(self, package_name: str, permission: str) -> Tuple[bool, str]:
        """Grants a runtime permission to a package."""
        success, out = self._run_cmd(
            ["shell", "pm", "grant", package_name, permission]
        )
        return success, out

    def get_package_permissions(self, package_name: str) -> Dict[str, List[str]]:
        """
        Dumps and parses permissions for a package.
        Returns dict with keys 'requested', 'granted', 'denied'.
        """
        ok, output = self._run_cmd(["shell", "dumpsys", "package", package_name], timeout=15)
        if not ok:
            return {"requested": [], "granted": [], "denied": []}

        requested, granted, denied = [], [], []
        in_requested = False
        in_runtime = False

        for line in output.split("\n"):
            stripped = line.strip()

            if "requested permissions:" in stripped:
                in_requested = True
                in_runtime = False
                continue
            if "install permissions:" in stripped or "declared permissions:" in stripped:
                in_requested = False
                continue
            if "runtime permissions:" in stripped:
                in_runtime = True
                continue
            if in_requested and stripped and not ":" in stripped:
                requested.append(stripped)
            if in_runtime and "granted=true" in stripped:
                perm = stripped.split(":")[0].strip()
                granted.append(perm)
            if in_runtime and "granted=false" in stripped:
                perm = stripped.split(":")[0].strip()
                denied.append(perm)

        return {"requested": requested, "granted": granted, "denied": denied}

    def get_apk_path(self, package_name: str) -> Optional[str]:
        """Returns the on-device APK path for a package."""
        ok, out = self._run_cmd(["shell", "pm", "path", package_name])
        if ok and "package:" in out:
            return out.replace("package:", "").strip()
        return None

    def pull_apk(self, package_name: str, dest_dir: str) -> Tuple[bool, str]:
        """Pulls the APK from the device to a local directory."""
        apk_path = self.get_apk_path(package_name)
        if not apk_path:
            return False, "Could not resolve APK path."
        safe_name = package_name.replace(".", "_") + ".apk"
        dest = os.path.join(dest_dir, safe_name)
        success, out = self._run_cmd(["pull", apk_path, dest])
        return success, dest if success else out

    def run_shell(self, command: str) -> Tuple[bool, str]:
        """Executes an arbitrary ADB shell command."""
        return self._run_cmd(["shell"] + command.split())

    def get_battery_info(self) -> Dict[str, str]:
        """Returns battery stats from dumpsys."""
        ok, out = self._run_cmd(["shell", "dumpsys", "battery"])
        info = {}
        if ok:
            for line in out.split("\n"):
                if ":" in line:
                    k, _, v = line.partition(":")
                    info[k.strip()] = v.strip()
        return info

    def get_running_services(self) -> List[str]:
        """Returns names of currently active services."""
        ok, out = self._run_cmd(["shell", "dumpsys", "activity", "services", "-p"])
        services = []
        if ok:
            for line in out.split("\n"):
                if "ServiceRecord" in line and "{" in line:
                    try:
                        svc = line.split("{")[1].split(" ")[1]
                        services.append(svc)
                    except IndexError:
                        pass
        return services

    def take_screenshot(self, local_path: str) -> Tuple[bool, str]:
        """Captures a screenshot and pulls it to local_path."""
        remote = "/sdcard/droidsweeper_screen.png"
        ok, out = self._run_cmd(["shell", "screencap", "-p", remote])
        if not ok:
            return False, out
        return self._run_cmd(["pull", remote, local_path])

    def reboot_device(self, mode: str = "normal") -> Tuple[bool, str]:
        """Reboots the device. mode: 'normal', 'recovery', 'bootloader'."""
        cmd = ["reboot"]
        if mode != "normal":
            cmd.append(mode)
        return self._run_cmd(cmd)
