"""Carry out a Command on this computer: open, close, type, keys, volume, scroll, windows.

`Executor.run` turns a Command into calls on a Backend and returns a short line for the
popup ("Opened Google Chrome"). `DesktopBackend` does it for real on Windows, macOS and
Linux (X11); `RecordingBackend` only records the calls, for tests.

Nothing here is irreversible: closing asks the app to close normally, so it can still ask
to save your work.
"""

import logging
import os
import re
import shutil
import subprocess
import sys
import time
import webbrowser
from urllib.parse import quote_plus

from .apps import App, AppIndex
from .commands import Command

log = logging.getLogger("viplav.hands.actions")


class Backend:
    platform = sys.platform

    def hotkey(self, *keys: str) -> None: ...
    def type_text(self, text: str) -> None: ...
    def launch(self, app: App) -> None: ...
    def open_url(self, url: str) -> None: ...
    def close_app(self, name: str) -> bool: ...
    def volume(self, direction: str) -> None: ...


class RecordingBackend(Backend):
    def __init__(self, platform: str = "win32"):
        self.platform = platform
        self.calls: list[tuple] = []

    def hotkey(self, *keys):
        self.calls.append(("hotkey", *keys))

    def type_text(self, text):
        self.calls.append(("type", text))

    def launch(self, app):
        self.calls.append(("launch", app.name))

    def open_url(self, url):
        self.calls.append(("url", url))

    def close_app(self, name):
        self.calls.append(("close_app", name))
        return True

    def volume(self, direction):
        self.calls.append(("volume", direction))


# Window shortcuts per platform. "super" is the Windows/Linux logo key.
WINDOW_KEYS = {
    "win32": {"minimize": ("win", "down"), "maximize": ("win", "up"), "switch": ("alt", "tab"),
              "desktop": ("win", "d"), "screenshot": ("win", "shift", "s"), "lock": ("win", "l"),
              "close": ("alt", "f4")},
    "darwin": {"minimize": ("command", "m"), "maximize": ("ctrl", "command", "f"), "switch": ("command", "tab"),
               "desktop": ("fn", "f11"), "screenshot": ("command", "shift", "3"), "lock": ("ctrl", "command", "q"),
               "close": ("command", "w")},
    "linux": {"minimize": ("winleft", "h"), "maximize": ("winleft", "up"), "switch": ("alt", "tab"),
              "desktop": ("winleft", "d"), "screenshot": ("printscreen",), "lock": ("winleft", "l"),
              "close": ("alt", "f4")},
}


def _plat(platform: str) -> str:
    return platform if platform in ("win32", "darwin") else "linux"


class Executor:
    def __init__(self, backend: Backend, apps: AppIndex):
        self.backend = backend
        self.apps = apps
        self.plat = _plat(backend.platform)

    def _keys(self, keys: tuple[str, ...]) -> tuple[str, ...]:
        mod = "command" if self.plat == "darwin" else "ctrl"
        out = tuple(mod if k == "mod" else k for k in keys)
        if self.plat == "darwin" and out == ("alt", "left"):
            out = ("command", "[")  # "back" in macOS browsers and Finder
        if self.plat == "win32":
            out = tuple("win" if k == "winleft" else k for k in out)
        return out

    def run(self, cmd: Command) -> str:
        b, a = self.backend, cmd.action
        if a == "open":
            app = self.apps.find(cmd.arg)
            if app:
                b.launch(app)
                return f"Opened {app.name}"
            url = self.apps.site(cmd.arg)
            if url:
                b.open_url(url)
                return f"Opened {url}"
            return f"Couldn't find an app called “{cmd.arg}”"
        if a == "close":
            if cmd.arg:
                app = self.apps.find(cmd.arg)
                name = app.name if app else cmd.arg
                return f"Closed {name}" if b.close_app(name) else f"Couldn't close “{cmd.arg}”"
            b.hotkey(*WINDOW_KEYS[self.plat]["close"])
            return "Closed the window"
        if a == "type":
            b.type_text(cmd.arg)
            return f"Typed “{cmd.arg}”"
        if a == "search":
            b.open_url("https://www.google.com/search?q=" + quote_plus(cmd.arg))
            return f"Searched “{cmd.arg}”"
        if a == "key":
            keys = self._keys(cmd.keys)
            b.hotkey(*keys)
            return "Pressed " + "+".join(keys)
        if a == "volume":
            b.volume(cmd.arg)
            return {"up": "Volume up", "down": "Volume down", "mute": "Mute on/off"}[cmd.arg]
        if a == "scroll":
            b.hotkey("pageup" if cmd.arg == "up" else "pagedown")
            return f"Scrolled {cmd.arg}"
        if a in WINDOW_KEYS[self.plat]:
            b.hotkey(*self._keys(WINDOW_KEYS[self.plat][a]))
            return {"minimize": "Minimized", "maximize": "Maximized", "switch": "Switched window",
                    "desktop": "Showing the desktop", "screenshot": "Took a screenshot", "lock": "Locked"}[a]
        return f"Don't know how to {a} yet"


_SAFE_NAME = re.compile(r"[^\w .+&-]", re.UNICODE)


class DesktopBackend(Backend):
    """The real thing. pyautogui for keys; each OS's own launcher for apps."""

    def __init__(self):
        import pyautogui  # imported here so tests and `--say` run without a screen

        pyautogui.FAILSAFE = False
        pyautogui.PAUSE = 0.02
        self.gui = pyautogui
        self.plat = _plat(sys.platform)

    def hotkey(self, *keys):
        self.gui.hotkey(*keys) if len(keys) > 1 else self.gui.press(keys[0])

    def type_text(self, text):
        """Paste through the clipboard: the only way that types Hindi, Telugu and Marathi everywhere."""
        import pyperclip

        try:
            before = pyperclip.paste()
        except Exception:
            before = None
        pyperclip.copy(text)
        time.sleep(0.05)
        self.hotkey("command" if self.plat == "darwin" else "ctrl", "v")
        time.sleep(0.3)
        if before is not None:
            pyperclip.copy(before)

    def launch(self, app):
        t = app.target
        if self.plat == "win32":
            if t.startswith("shell:AppsFolder"):
                subprocess.Popen(["explorer.exe", t])
            else:
                os.startfile(t)  # noqa: S606 - a shortcut, a program or an ms-settings: link
        elif self.plat == "darwin":
            subprocess.Popen(["open", t])
        else:
            desktop_id = os.path.basename(t)
            if shutil.which("gtk-launch"):
                subprocess.Popen(["gtk-launch", desktop_id])
            elif shutil.which("gio"):
                subprocess.Popen(["gio", "launch", t])
            else:
                raise RuntimeError("Install gtk-launch or gio to open apps")

    def open_url(self, url):
        webbrowser.open(url)

    def close_app(self, name):
        name = _SAFE_NAME.sub("", name).strip()
        if not name:
            return False
        if self.plat == "win32":
            # Ask the app's windows to close, as clicking X would. No force-kill.
            script = ("$n='%s'; $p = Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and "
                      "($_.MainWindowTitle -like \"*$n*\" -or $_.ProcessName -like \"*$($n -replace ' ','')*\") }; "
                      "if ($p) { $p | ForEach-Object { [void]$_.CloseMainWindow() }; exit 0 } else { exit 1 }") % name.replace("'", "")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True,
                               timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return r.returncode == 0
        if self.plat == "darwin":
            r = subprocess.run(["osascript", "-e", f'quit app "{name}"'], capture_output=True, timeout=15)
            return r.returncode == 0
        if shutil.which("wmctrl"):
            return subprocess.run(["wmctrl", "-c", name], capture_output=True, timeout=15).returncode == 0
        return False

    def volume(self, direction):
        if self.plat == "win32":
            key = {"up": "volumeup", "down": "volumedown", "mute": "volumemute"}[direction]
            self.gui.press(key, presses=1 if direction == "mute" else 5)
        elif self.plat == "darwin":
            script = {
                "up": "set volume output volume ((output volume of (get volume settings)) + 10)",
                "down": "set volume output volume ((output volume of (get volume settings)) - 10)",
                "mute": "set volume output muted (not (output muted of (get volume settings)))",
            }[direction]
            subprocess.run(["osascript", "-e", script], capture_output=True, timeout=10)
        else:
            args = {"up": ["set-sink-volume", "@DEFAULT_SINK@", "+10%"],
                    "down": ["set-sink-volume", "@DEFAULT_SINK@", "-10%"],
                    "mute": ["set-sink-mute", "@DEFAULT_SINK@", "toggle"]}[direction]
            subprocess.run(["pactl", *args], capture_output=True, timeout=10)
