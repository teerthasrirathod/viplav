"""Start Viplav hands-free.

    viplav-hands                 # the app: popup + always listening
    viplav-hands --say "viplav chrome kholo"            # what would it do? (does nothing)
    viplav-hands --say "viplav chrome kholo" --do       # do it, without the microphone
    viplav-hands --list-apps     # the apps it can open on this computer
"""

import argparse
import logging
import socket
import sys
import threading
import time
from collections.abc import Callable

from .actions import Executor
from .apps import AppIndex
from .commands import understand
from .settings import Settings, data_dir

log = logging.getLogger("viplav.hands")

INSTANCE_PORT = 47651  # localhost only: lets a second launch wake the first one up


class Controller:
    """Turns each heard sentence into at most one action. No audio, no UI: easy to test."""

    def __init__(self, settings: Settings, executor: Executor, report: Callable[..., None], clock=time.monotonic):
        self.settings, self.executor, self.report, self.clock = settings, executor, report, clock
        self.awake_until = 0.0
        self.on_pause: Callable[[], None] = lambda: None

    def listen_now(self) -> None:
        self.awake_until = self.clock() + max(self.settings.follow_up_seconds, 6)
        self.report("listening", "Listening — no wake word needed", "")

    def hear(self, text: str, lang: str = "") -> str | None:
        awake = self.clock() < self.awake_until
        heard = understand(text, require_wake=self.settings.require_wake and not awake)
        if not heard.woke:
            return None  # ordinary talk in the room: ignore it, show nothing
        if heard.command is None:
            self.report("listening", "Didn't catch a command", f"Heard: “{heard.text or text}”")
            return None
        if heard.command.action == "pause":
            self.awake_until = 0.0
            self.on_pause()
            return "Paused"
        self.report("working", "Doing it…", f"Heard: “{heard.text}”")
        try:
            done = self.executor.run(heard.command)
        except Exception as exc:
            log.exception("Action failed")
            done = f"Couldn't do that: {exc}"
        self.awake_until = self.clock() + self.settings.follow_up_seconds
        self.report("listening", done, f"Heard: “{heard.text}”")
        return done


def _single_instance(on_show: Callable[[], None]) -> bool:
    """True if we are the first copy. A second copy asks the first to show itself and exits."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        srv.bind(("127.0.0.1", INSTANCE_PORT))
    except OSError:
        try:
            with socket.create_connection(("127.0.0.1", INSTANCE_PORT), timeout=2) as c:
                c.sendall(b"show")
        except OSError:
            pass
        return False
    srv.listen(1)

    def serve():
        while True:
            conn, _ = srv.accept()
            with conn:
                if conn.recv(16) == b"show":
                    on_show()

    threading.Thread(target=serve, daemon=True, name="viplav-instance").start()
    return True


def _out(line: str) -> None:
    """Print when there is a console; the packaged Windows app has none, so use the log."""
    if sys.stdout is not None:
        print(line)
    log.info(line)


def _say(text: str, do: bool) -> None:
    from .actions import DesktopBackend, RecordingBackend

    heard = understand(text, require_wake=True)
    _out(f"wake word: {heard.woke} | command: {heard.command}")
    if heard.command:
        backend = DesktopBackend() if do else RecordingBackend(sys.platform)
        result = Executor(backend, AppIndex()).run(heard.command)
        _out(f"result: {result}" + ("" if do else f" | would call: {backend.calls}"))


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="viplav-hands", description="Hands-free control of this computer by voice.")
    p.add_argument("--say", help="understand this sentence instead of listening")
    p.add_argument("--do", action="store_true", help="with --say: actually do it")
    p.add_argument("--list-apps", action="store_true")
    args = p.parse_args(argv)

    data_dir().mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [logging.FileHandler(data_dir() / "viplav.log", encoding="utf-8")]
    if sys.stderr is not None:  # the packaged Windows app has no console at all
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", handlers=handlers)

    if args.list_apps:
        for a in sorted(AppIndex().apps, key=lambda a: a.name.lower()):
            _out(f"app: {a.name}")
        return
    if args.say:
        _say(args.say, args.do)
        return
    run_app()


def run_app() -> None:
    from .actions import DesktopBackend
    from .ears import Ears, Transcriber
    from .popup import Popup

    settings = Settings.load()
    holder: dict = {}

    def show():
        if "popup" in holder:
            holder["popup"].show()

    if not _single_instance(show):
        return  # the running copy will show itself

    ears_box: dict = {}

    def pause():
        if "ears" in ears_box:
            ears_box["ears"].listening.clear()
        popup.set_paused(True)
        popup.post("paused", "Paused — click to resume", "The microphone is off")

    def resume():
        if "ears" in ears_box:
            ears_box["ears"].listening.set()
        popup.set_paused(False)
        popup.post("listening", "Listening — say “Viplav …”", "")

    def quit_app():
        if "ears" in ears_box:
            ears_box["ears"].stopped.set()
            ears_box["ears"].listening.set()

    controller_box: dict = {}
    popup = Popup(settings, on_pause=pause, on_resume=resume,
                  on_listen_now=lambda: controller_box["c"].listen_now() if "c" in controller_box else None,
                  on_quit=quit_app, on_language=lambda code: setattr(ears_box["ears"].transcriber, "language", code)
                  if "ears" in ears_box else None)
    holder["popup"] = popup

    def start():
        try:
            popup.post("loading", "Getting ready…", "First start downloads the speech model once (a few hundred MB).")
            apps = AppIndex()
            executor = Executor(DesktopBackend(), apps)
            controller = Controller(settings, executor, popup.post)
            controller.on_pause = pause  # only flips flags and queues a popup update: safe from any thread
            controller_box["c"] = controller
            transcriber = Transcriber(settings.model, settings.compute_type,
                                      download_root=str(data_dir() / "models"), languages=tuple(settings.languages),
                                      language=settings.main_language)
            ears = Ears(transcriber, controller.hear, on_error=lambda m: popup.post("error", "Can't hear you", m),
                        device=settings.mic_device)
            ears_box["ears"] = ears
            ears.start()
            popup.post("listening", "Listening — say “Viplav …”", f"{len(apps.apps)} apps found")
        except Exception as exc:
            log.exception("Start-up failed")
            popup.post("error", "Couldn't start", str(exc))

    threading.Thread(target=start, daemon=True, name="viplav-start").start()
    popup.run()


if __name__ == "__main__":
    main()
