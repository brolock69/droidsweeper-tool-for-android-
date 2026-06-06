# DroidSweeper

A desktop ADB bloatware manager for Android. Connect your device, scan for adware and carrier junk, then disable, uninstall, or restore packages — all without touching the command line.

---

## Features

**Package Management**
- Fetch and browse every installed package on the connected device
- Filter by name or risk level in real time
- Sort columns by clicking any header
- Multi-select packages for batch operations

**Bloatware Detection**
- Cross-references all installed packages against a database of 500+ known entries covering Samsung, Xiaomi, Oppo/Realme/OnePlus, Huawei, LG, Motorola, Sony, carrier bloat (T-Mobile, Verizon, AT&T), and generic adware/tracking libraries
- Detects duplicate-function apps (two browsers, two SMS apps, two stores, etc.)
- Risk scoring with five severity levels: Safe, Low, Medium, High, Critical

**Deep Scan**
- Dumps the full permission manifest of any selected package
- Flags suspicious permissions (background location, accessibility service binding, package installer, call log access, etc.)
- Marks whether each permission is granted or denied at runtime
- Revoke or grant individual runtime permissions from within the UI

**Actions**
- Disable (freeze) a package for user 0 — reversible, no data loss
- Uninstall a package for user 0 — reversible via restore
- Re-enable a frozen package
- Restore an uninstalled package
- Force-stop a running application
- Clear all app data and cache
- Pull the APK from the device to any local directory

**ADB Shell Tab**
- Built-in interactive ADB shell terminal
- Run arbitrary `adb shell` commands and see coloured output

**Device Stats Tab**
- Live battery dump (level, health, temperature, status, voltage)
- Device info (brand, model, Android version, SDK, security patch, CPU ABI)

**Reporting**
- Export a full audit report as JSON (machine-readable, suitable for diff/tracking)
- Export a formatted plain-text report for sharing or archiving

**Device Controls (menu)**
- Reboot to normal, recovery, or bootloader mode
- Capture a screenshot and save it locally

---

## Project Layout

```
DroidSweeper/
    main.py                 Entry point — run this to launch the app
    requirements.txt

    core/
        adb_engine.py       ADB subprocess wrapper — all device I/O lives here
        scanner.py          Heuristic scanner and report generator
        config.py           Settings persistence (~/.droidsweeper_config.json)

    data/
        bloatware_db.py     Package database: 500+ entries across 12 OEM/carrier categories

    ui/
        app.py              Tkinter application, all widgets and async workers
```

---

## Requirements

- Python 3.8 or newer
- `tkinter` — ships with Python on Windows and macOS; on Debian/Ubuntu: `sudo apt install python3-tk`
- Android Platform Tools (`adb`) — must be on your `PATH` or configured in settings

Optional:
- `customtkinter` — installs enhanced widget rendering; the app runs without it

---

## Installation

```bash
git clone https://github.com/your-username/DroidSweeper.git
cd DroidSweeper

# Optional: create a virtual environment
python -m venv .venv
source .venv/bin/activate      # macOS / Linux
.venv\Scripts\activate.bat     # Windows

pip install -r requirements.txt
python main.py
```

---

## Android Setup

1. On your Android device, open Settings and navigate to About Phone.
2. Tap Build Number seven times to unlock Developer Options.
3. Open Developer Options and enable USB Debugging.
4. Connect the device to your computer with a USB cable.
5. Accept the "Allow USB Debugging?" dialog that appears on the phone screen.
6. Run `adb devices` in a terminal to confirm the device shows as `device` (not `unauthorized`).

---

## Usage Guide

**Basic workflow:**

1. Launch the app. The title bar will show Online/Offline instantly.
2. Click "Fetch All Packages" to pull the full package list from the device.
3. Click "Analyze Bloatware / Adware" to cross-reference against the database.
4. Use the Risk filter dropdown to show only flagged entries.
5. Select one or more packages in the table.
6. Use the left sidebar to disable, uninstall, or deep scan the selection.

**Deep scan:**

Double-clicking any row (or clicking "Deep Scan Selected") switches to the Permissions tab and populates it with the full permission manifest for that package. Yellow rows indicate permissions flagged as suspicious.

**Batch operations:**

Hold Ctrl or Shift while clicking rows to select multiple packages. All sidebar action buttons operate on the entire selection.

**Safe vs destructive operations:**

| Action | Reversible | Data loss |
|---|---|---|
| Disable (freeze) | Yes, via Re-enable | No |
| Uninstall for user 0 | Yes, via Restore | No (data kept with -k flag) |
| Clear app data | No | Yes |
| Force stop | N/A | No |

---

## Extending the Database

The bloatware database lives in `data/bloatware_db.py`. Add new entries to any existing category dictionary or define a new category key:

```python
"My Custom Category": [
    "com.example.adware",
    "com.vendor.spyware",
],
```

The scanner picks up all categories automatically — no other changes required.

---

## Platform Notes

**Windows** — ADB console windows are suppressed automatically. If `adb` is not found, install [Android Platform Tools](https://developer.android.com/studio/releases/platform-tools) and add the folder to your `PATH`, or set the `adb_path` key in `~/.droidsweeper_config.json` to the full path of `adb.exe`.

**macOS** — Install Platform Tools via Homebrew (`brew install --cask android-platform-tools`) or download directly from Google. May require allowing the USB driver in System Preferences > Security.

**Linux** — Install via package manager (`sudo apt install adb`) or download from Google. You may need to add a udev rule for your device; refer to the [Android documentation](https://developer.android.com/studio/run/device).

---

## Disclaimer

Disabling or uninstalling system packages can cause unexpected behaviour, bootloops, or loss of functionality. Always research a package before acting on it. The authors accept no responsibility for any damage caused to your device. Keep a backup.

---

## License

MIT License. See `LICENSE` for details.
