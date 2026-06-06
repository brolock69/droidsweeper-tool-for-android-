"""
DroidSweeper - Heuristic Scanner & Report Generator
Analyzes packages against known bloatware databases, suspicious permissions,
and behavioral heuristics to surface potential risks.
"""

import json
import os
import datetime
from typing import List, Dict, Tuple, Optional
from core.adb_engine import ADBEngine
from data.bloatware_db import (
    BLOATWARE_DATABASE,
    SAFE_TO_DISABLE,
    DANGEROUS_SYSTEM_PREFIXES,
    SUSPICIOUS_PERMISSIONS,
)


class ScanResult:
    """Represents the result of scanning a single package."""

    def __init__(self, package_name: str):
        self.package_name = package_name
        self.category: Optional[str] = None
        self.risk_score: int = 0
        self.risk_label: str = "Safe"
        self.suspicious_permissions: List[str] = []
        self.is_system_critical: bool = False
        self.safe_to_disable: bool = False
        self.notes: List[str] = []

    def to_dict(self) -> dict:
        return {
            "package": self.package_name,
            "category": self.category,
            "risk_score": self.risk_score,
            "risk_label": self.risk_label,
            "suspicious_permissions": self.suspicious_permissions,
            "is_system_critical": self.is_system_critical,
            "safe_to_disable": self.safe_to_disable,
            "notes": self.notes,
        }


class HeuristicScanner:
    """Analyzes packages for malicious intent or excessive permissions."""

    def __init__(self, adb_engine: ADBEngine):
        self.adb = adb_engine
        self._flat_db: Dict[str, str] = {}
        for category, packages in BLOATWARE_DATABASE.items():
            for pkg in packages:
                self._flat_db[pkg] = category

    def scan_package_list(self, packages: List[str]) -> Dict[str, ScanResult]:
        """
        Cross-references installed packages against the bloatware database.
        Returns a dict of package_name -> ScanResult for flagged packages.
        """
        results: Dict[str, ScanResult] = {}
        for pkg in packages:
            result = ScanResult(pkg)

            if pkg in self._flat_db:
                result.category = self._flat_db[pkg]
                result.risk_score += 40
                result.notes.append(f"Matched bloatware database: {result.category}")

            if pkg in SAFE_TO_DISABLE:
                result.safe_to_disable = True

            for prefix in DANGEROUS_SYSTEM_PREFIXES:
                if pkg.startswith(prefix):
                    result.is_system_critical = True
                    result.notes.append("Core system component — disabling may cause instability.")
                    break

            if result.risk_score > 0:
                result.risk_label = self._score_to_label(result.risk_score)
                results[pkg] = result

        return results

    def deep_scan_package(self, package_name: str) -> ScanResult:
        """
        Performs a full permission dump and scores a single package in detail.
        Slower — intended for on-demand use on a selected app.
        """
        result = ScanResult(package_name)

        if package_name in self._flat_db:
            result.category = self._flat_db[package_name]
            result.risk_score += 40
            result.notes.append(f"Known bloatware: {result.category}")

        perm_data = self.adb.get_package_permissions(package_name)
        all_perms = perm_data.get("requested", []) + perm_data.get("granted", [])

        for perm in SUSPICIOUS_PERMISSIONS:
            short = perm.split(".")[-1]
            if any(short in p for p in all_perms):
                result.suspicious_permissions.append(perm)
                result.risk_score += 10
                result.notes.append(f"Suspicious permission: {short}")

        if package_name in SAFE_TO_DISABLE:
            result.safe_to_disable = True

        for prefix in DANGEROUS_SYSTEM_PREFIXES:
            if package_name.startswith(prefix):
                result.is_system_critical = True
                result.notes.append("Core system component.")
                result.risk_score = max(0, result.risk_score - 20)
                break

        result.risk_label = self._score_to_label(result.risk_score)
        return result

    @staticmethod
    def _score_to_label(score: int) -> str:
        if score >= 80:
            return "Critical"
        if score >= 60:
            return "High"
        if score >= 40:
            return "Medium"
        if score >= 20:
            return "Low"
        return "Safe"

    def find_duplicates(self, packages: List[str]) -> Dict[str, List[str]]:
        """
        Detects duplicate-functionality apps (e.g., two browsers, two SMS apps).
        Returns a dict of category -> list of package names.
        """
        categories = {
            "Browser": ["browser", "chrome", "firefox", "opera", "brave", "sbrowser", "heytap.browser"],
            "SMS/Messaging": ["messaging", "messages", "sms", "mms", "heymessage"],
            "Email": ["email", "gmail", "outlook", "yahoo.mail"],
            "Launcher": ["launcher", "home.screen", "trebuchet", "lawnchair"],
            "Keyboard": ["keyboard", "inputmethod", "gboard", "swiftkey"],
            "Gallery": ["gallery", "photos", "miui.gallery"],
            "Music Player": ["music", "player", "miui.player", "spotify"],
            "Video Player": ["video", "miui.video", "youtube"],
            "App Store": ["market", "appstore", "appgallery", "mipicks", "heytap.market", "coloros.market"],
        }
        duplicates: Dict[str, List[str]] = {}
        for cat_label, keywords in categories.items():
            matches = []
            for pkg in packages:
                if any(kw in pkg.lower() for kw in keywords):
                    matches.append(pkg)
            if len(matches) > 1:
                duplicates[cat_label] = matches
        return duplicates


class ReportGenerator:
    """Generates audit reports in multiple formats."""

    def __init__(self, adb_engine: ADBEngine, scanner: HeuristicScanner):
        self.adb = adb_engine
        self.scanner = scanner

    def generate_json_report(
        self,
        packages: List[str],
        scan_results: Dict[str, ScanResult],
        device_info: Optional[Dict[str, str]] = None,
    ) -> dict:
        """Builds a complete JSON-serializable audit report."""
        timestamp = datetime.datetime.utcnow().isoformat() + "Z"
        flagged = [r.to_dict() for r in scan_results.values()]

        summary = {
            "total_packages": len(packages),
            "flagged_packages": len(flagged),
            "by_risk": {
                "Critical": sum(1 for r in scan_results.values() if r.risk_label == "Critical"),
                "High": sum(1 for r in scan_results.values() if r.risk_label == "High"),
                "Medium": sum(1 for r in scan_results.values() if r.risk_label == "Medium"),
                "Low": sum(1 for r in scan_results.values() if r.risk_label == "Low"),
            },
        }

        return {
            "generated_at": timestamp,
            "tool": "DroidSweeper",
            "device": device_info or {},
            "summary": summary,
            "flagged": flagged,
        }

    def save_report(self, report: dict, path: str) -> bool:
        """Writes a JSON report to disk."""
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
            return True
        except OSError:
            return False

    def format_text_report(self, report: dict) -> str:
        """Formats a JSON report as a plain-text summary."""
        lines = [
            "DroidSweeper Audit Report",
            "=" * 50,
            f"Generated: {report.get('generated_at', 'N/A')}",
            "",
        ]
        dev = report.get("device", {})
        if dev:
            lines += [
                "Device",
                "-" * 20,
                f"  Model    : {dev.get('brand', '?')} {dev.get('model', '?')}",
                f"  Android  : {dev.get('android_version', '?')}",
                f"  SDK      : {dev.get('sdk', '?')}",
                f"  Patch    : {dev.get('security_patch', '?')}",
                "",
            ]
        s = report.get("summary", {})
        lines += [
            "Summary",
            "-" * 20,
            f"  Total packages : {s.get('total_packages', 0)}",
            f"  Flagged        : {s.get('flagged_packages', 0)}",
        ]
        by_risk = s.get("by_risk", {})
        for label, count in by_risk.items():
            if count:
                lines.append(f"  {label:<12}: {count}")
        lines += ["", "Flagged Packages", "-" * 20]
        for item in report.get("flagged", []):
            lines.append(
                f"  [{item['risk_label']:<8}] {item['package']}"
                + (f" ({item['category']})" if item.get("category") else "")
            )
            for note in item.get("notes", []):
                lines.append(f"            ^ {note}")
        return "\n".join(lines)
