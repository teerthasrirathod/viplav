"""Find the apps installed on this computer and match a spoken name to one of them.

- Windows: the Start menu's own list (`Get-StartApps`), which includes Store apps such as
  WhatsApp, with the Start Menu shortcut folders as a fallback.
- macOS: `.app` bundles in the Applications folders.
- Linux: `.desktop` entries (system, user, Flatpak and Snap).

Spoken names can be in any script: "क्रोम", "క్రోమ్" and "chrome" all find Google Chrome.
"""

import configparser
import difflib
import json
import logging
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .words import normalize, romanize, skeleton

log = logging.getLogger("viplav.hands.apps")


@dataclass(frozen=True)
class App:
    name: str     # what people see, e.g. "Google Chrome"
    target: str   # how to start it: an AppID (Windows), a path (.app/.desktop/.lnk) or a command


# Spoken forms for common apps and sites, in the scripts Whisper writes them in.
ALIASES: dict[str, list[str]] = {
    "chrome": ["google chrome", "क्रोम", "गूगल क्रोम", "క్రోమ్", "గూగుల్ క్రోమ్", "krom"],
    "edge": ["microsoft edge", "एज", "ఎడ్జ్"],
    "firefox": ["फायरफॉक्स", "ఫైర్‌ఫాక్స్"],
    "whatsapp": ["व्हाट्सएप", "व्हाट्सऐप", "वॉट्सऐप", "వాట్సాప్", "వాట్సప్", "whats app"],
    "notepad": ["नोटपैड", "నోట్‌ప్యాడ్", "note pad"],
    "calculator": ["कैलकुलेटर", "कॅल्क्युलेटर", "కాలిక్యులేటర్", "calc"],
    "file explorer": ["explorer", "files", "my computer", "फाइल", "फाइल्स", "फ़ाइल एक्सप्लोरर", "ఫైల్స్", "finder"],
    "settings": ["सेटिंग", "सेटिंग्स", "సెట్టింగ్స్", "system settings", "system preferences"],
    "spotify": ["स्पॉटिफाई", "స్పాటిఫై"],
    "word": ["microsoft word", "वर्ड", "వర్డ్"],
    "excel": ["microsoft excel", "एक्सेल", "ఎక్సెల్"],
    "powerpoint": ["microsoft powerpoint", "पावरपॉइंट", "పవర్‌పాయింట్"],
    "vs code": ["visual studio code", "vscode", "code"],
    "terminal": ["command prompt", "cmd", "टर्मिनल", "టెర్మినల్"],
    "camera": ["कैमरा", "కెమెరా"],
    "youtube": ["यूट्यूब", "युट्यूब", "యూట్యూబ్", "you tube"],
    "gmail": ["जीमेल", "జీమెయిల్", "mail"],
    "google": ["गूगल", "గూగుల్"],
    "instagram": ["इंस्टाग्राम", "ఇన్‌స్టాగ్రామ్", "insta"],
    "facebook": ["फेसबुक", "ఫేస్‌బుక్"],
    "maps": ["google maps", "मैप्स", "मैप", "మ్యాప్స్"],
}

# Opened in the browser when no installed app matches.
SITES: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "maps": "https://maps.google.com",
}

# Windows programs that are always there but may not be listed under these names.
WINDOWS_BUILTINS = {
    "notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe",
    "file explorer": "explorer.exe", "settings": "ms-settings:", "terminal": "cmd.exe",
    "task manager": "taskmgr.exe", "control panel": "control.exe", "camera": "microsoft.windows.camera:",
}

_ALIAS_INDEX = {normalize(a): canon for canon, forms in ALIASES.items() for a in [canon, *forms]}


def canonical(spoken: str) -> str:
    """Map a spoken name to its usual English name when we know it ("क्रोम" -> "chrome")."""
    n = normalize(spoken)
    if n in _ALIAS_INDEX:
        return _ALIAS_INDEX[n]
    sk = skeleton(n)
    for alias, canon in _ALIAS_INDEX.items():
        if sk and skeleton(alias) == sk:
            return canon
    return romanize(n)


class AppIndex:
    def __init__(self, apps: list[App] | None = None, platform: str | None = None):
        self.platform = platform or sys.platform
        self.apps = apps if apps is not None else discover(self.platform)

    def find(self, spoken: str) -> App | None:
        """Best installed app for a spoken name, or None."""
        want = canonical(spoken)
        if not want:
            return None
        names = {normalize(a.name): a for a in self.apps}
        # Every way we know to write this app ("vs code" -> also "visual studio code").
        wants = [want, *(normalize(f) for f in ALIASES.get(want, []) if f.isascii())]
        for w in wants:
            if w in names:
                return names[w]
        # "chrome" -> "Google Chrome": the wanted word is a whole word of an app's name.
        for w in wants:
            whole = [a for n, a in names.items() if w in n.split() or n.startswith(w + " ") or n.endswith(" " + w)]
            if whole:
                return min(whole, key=lambda a: len(a.name))
        if self.platform == "win32" and want in WINDOWS_BUILTINS:
            return App(want.title(), WINDOWS_BUILTINS[want])
        if want in SITES:
            return None  # "gmail" is a website: never guess an app for it
        # Fuzzy, on the consonant outline, to survive Whisper's spelling. Short outlines are
        # too easy to confuse ("gml" vs "gl"), so only longer names are guessed.
        want_sk = skeleton(want)
        if len(want_sk) < 4:
            return None
        best, best_score = None, 0.0
        for n, a in names.items():
            score = max(difflib.SequenceMatcher(None, want_sk, skeleton(part)).ratio() for part in [n, *n.split()])
            if score > best_score:
                best, best_score = a, score
        return best if best_score >= 0.85 else None

    @staticmethod
    def site(spoken: str) -> str | None:
        want = canonical(spoken)
        if want in SITES:
            return SITES[want]
        # "amazon.in", "amazon dot in": a web address only if it ends like one.
        n = spoken.strip().lower().replace(" dot ", ".").replace(" ", "").rstrip(".")
        if re.fullmatch(r"(https?://)?[\w-]+(\.[\w-]+)*\.[a-z]{2,}(/\S*)?", n):
            return n if n.startswith("http") else "https://" + n
        return None


def discover(platform: str) -> list[App]:
    try:
        if platform == "win32":
            return _windows_apps()
        if platform == "darwin":
            return _mac_apps()
        return _linux_apps()
    except Exception as exc:  # a missing folder or tool must never stop Viplav
        log.warning("Could not list apps: %s", exc)
        return []


def _windows_apps() -> list[App]:
    apps: list[App] = []
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        data = json.loads(out) if out.strip() else []
        for item in data if isinstance(data, list) else [data]:
            if item.get("Name") and item.get("AppID"):
                apps.append(App(item["Name"], "shell:AppsFolder\\" + item["AppID"]))
    except Exception as exc:
        log.warning("Get-StartApps failed (%s); using Start Menu shortcuts", exc)
    if not apps:
        for root in (os.environ.get("PROGRAMDATA", ""), os.environ.get("APPDATA", "")):
            folder = Path(root) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            for p in folder.rglob("*.lnk") if root and folder.is_dir() else []:
                apps.append(App(p.stem, str(p)))
    return apps


def _mac_apps() -> list[App]:
    roots = [Path("/Applications"), Path("/System/Applications"), Path("/System/Applications/Utilities"),
             Path.home() / "Applications"]
    return [App(p.stem, str(p)) for r in roots if r.is_dir() for p in r.glob("*.app")]


def _linux_apps() -> list[App]:
    roots = [Path("/usr/share/applications"), Path("/usr/local/share/applications"),
             Path.home() / ".local/share/applications", Path("/var/lib/flatpak/exports/share/applications"),
             Path("/var/lib/snapd/desktop/applications")]
    apps: list[App] = []
    for root in roots:
        for p in root.glob("*.desktop") if root.is_dir() else []:
            entry = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                entry.read(p, encoding="utf-8")
                sec = entry["Desktop Entry"]
            except Exception:
                continue
            if sec.get("NoDisplay", "false").lower() == "true" or sec.get("Type", "Application") != "Application":
                continue
            if sec.get("Name"):
                apps.append(App(sec["Name"], str(p)))
    return apps
