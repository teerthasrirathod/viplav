"""Hands-free core: understanding, app matching, actions and listening. No microphone, no screen."""

import numpy as np
import pytest

from viplav.hands.actions import Executor, RecordingBackend
from viplav.hands.apps import App, AppIndex, canonical
from viplav.hands.commands import Command, understand
from viplav.hands.ears import FRAME, Segmenter
from viplav.hands.main import Controller
from viplav.hands.settings import Settings
from viplav.hands.words import normalize, skeleton


def cmd(text, wake=True):
    return understand(text, require_wake=wake).command


# --- wake word ---------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["Viplav, open Chrome", "viplav open chrome.", "Biplav open chrome",
                                  "विप्लव क्रोम खोलो", "విప్లవ్ క్రోమ్ ఓపెన్ చెయ్యి", "Vip lav open chrome"])
def test_wake_word_in_any_script(text):
    heard = understand(text)
    assert heard.woke and heard.command and heard.command.action == "open"


def test_no_wake_word_means_ignore():
    heard = understand("open chrome")
    assert not heard.woke and heard.command is None


def test_wake_word_alone_does_nothing():
    assert understand("Viplav").command is None


# --- the four languages, both word orders, mixed --------------------------------------------------

@pytest.mark.parametrize("text,arg", [
    ("viplav open chrome", "chrome"),                 # English
    ("viplav chrome kholo", "chrome"),                # Hinglish in Latin letters
    ("विप्लव क्रोम खोलो", "क्रोम"),                       # Hindi
    ("विप्लव क्रोम खोल दो", "क्रोम"),
    ("विप्लव व्हाट्सएप उघडा", "व्हाट्सएप"),              # Marathi
    ("విప్లవ్ క్రోమ్ ఓపెన్ చెయ్యి", "క్రోమ్"),               # Telugu
    ("విప్లవ్ యూట్యూబ్ తెరువు", "యూట్యూబ్"),
    ("viplav please open the calculator", "calculator"),
])
def test_open(text, arg):
    assert cmd(text) == Command("open", arg)


@pytest.mark.parametrize("text,arg", [
    ("viplav type hello, how are you?", "hello, how are you?"),
    ("विप्लव नमस्ते दोस्तों लिखो", "नमस्ते दोस्तों"),
    ("విప్లవ్ నేను వస్తున్నాను టైప్ చెయ్యి", "నేను వస్తున్నాను"),
    ("viplav टाइप करो मैं आ रहा हूँ", "मैं आ रहा हूँ"),
])
def test_type_keeps_the_words_and_script(text, arg):
    assert cmd(text) == Command("type", arg)


def test_type_does_not_steal_other_verbs():
    # "open" inside dictated text is just text.
    assert cmd("viplav type open the door") == Command("type", "open the door")


@pytest.mark.parametrize("text,arg", [
    ("viplav search weather in hyderabad", "weather in hyderabad"),
    ("viplav हैदराबाद का मौसम सर्च करो", "हैदराबाद का मौसम"),
    ("viplav హైదరాబాద్ వాతావరణం వెతుకు", "హైదరాబాద్ వాతావరణం"),
])
def test_search(text, arg):
    assert cmd(text) == Command("search", arg)


@pytest.mark.parametrize("text,expected", [
    ("viplav volume up", Command("volume", "up")),
    ("viplav आवाज़ बढ़ाओ", Command("volume", "up")),
    ("viplav volume कम करो", Command("volume", "down")),
    ("viplav సౌండ్ తగ్గించు", Command("volume", "down")),
    ("viplav आवाज वाढवा", Command("volume", "up")),
    ("viplav mute", Command("volume", "mute")),
    ("viplav scroll down", Command("scroll", "down")),
    ("viplav नीचे स्क्रॉल करो", Command("scroll", "down")),
    ("viplav పైకి స్క్రోల్ చెయ్యి", Command("scroll", "up")),
])
def test_volume_and_scroll(text, expected):
    assert cmd(text) == expected


@pytest.mark.parametrize("text,keys", [
    ("viplav press enter", ("enter",)),
    ("viplav एंटर दबाओ", ("enter",)),
    ("viplav ఎంటర్ నొక్కు", ("enter",)),
    ("viplav copy", ("mod", "c")),
    ("viplav सेव करो", ("mod", "s")),
    ("viplav new tab", ("mod", "t")),
    ("viplav close tab", ("mod", "w")),
    ("viplav टैब बंद करो", ("mod", "w")),
    ("viplav पीछे जाओ", ("alt", "left")),
])
def test_keys(text, keys):
    assert cmd(text) == Command("key", keys=keys)


@pytest.mark.parametrize("text,expected", [
    ("viplav close", Command("close", "")),
    ("viplav close chrome", Command("close", "chrome")),
    ("viplav क्रोम बंद करो", Command("close", "क्रोम")),
    ("viplav minimize", Command("minimize")),
    ("viplav switch window", Command("switch")),
    ("viplav take screenshot", Command("screenshot")),
    ("viplav show desktop", Command("desktop")),
])
def test_windows(text, expected):
    assert cmd(text) == expected


@pytest.mark.parametrize("text", ["viplav stop listening", "viplav सो जाओ", "viplav నిద్రపో", "viplav झोप"])
def test_pause(text):
    assert cmd(text) == Command("pause")


def test_names_lose_whispers_full_stop_but_dictation_keeps_it():
    assert cmd("Viplav, open Chrome.") == Command("open", "Chrome")
    assert cmd("Viplav, type Hello World.") == Command("type", "Hello World.")


@pytest.mark.parametrize("spoken,url", [("amazon.in", "https://amazon.in"), ("amazon dot in", "https://amazon.in"),
                                        ("photoshop.", None), ("photoshop", None), ("youtube", "https://www.youtube.com")])
def test_site(spoken, url):
    assert AppIndex.site(spoken) == url


def test_unknown_sentence():
    assert cmd("viplav what a lovely day") is None


# --- matching app names across scripts -------------------------------------------------------------

def test_skeleton_lines_up_scripts():
    assert skeleton("whatsapp") == skeleton("व्हाट्सएप") == "vhtsp"
    assert normalize("आवाज़!") == "आवाज"


def test_canonical():
    assert canonical("क्रोम") == "chrome"
    assert canonical("క్రోమ్") == "chrome"
    assert canonical("Whats App") == "whatsapp"


APPS = [App("Google Chrome", "chrome"), App("WhatsApp", "wa"), App("Notepad", "np"),
        App("Calculator", "calc"), App("Microsoft Word", "word"), App("Visual Studio Code", "code")]


@pytest.mark.parametrize("spoken,name", [
    ("chrome", "Google Chrome"), ("क्रोम", "Google Chrome"), ("క్రోమ్", "Google Chrome"),
    ("व्हाट्सएप", "WhatsApp"), ("వాట్సాప్", "WhatsApp"), ("notepad", "Notepad"),
    ("कैलकुलेटर", "Calculator"), ("word", "Microsoft Word"), ("vs code", "Visual Studio Code"),
])
def test_find_app(spoken, name):
    assert AppIndex(APPS, "win32").find(spoken).name == name


def test_a_website_name_never_guesses_an_app():
    # "gmail" once fuzzily matched "Google Chrome".
    assert AppIndex(APPS, "win32").find("జీమెయిల్") is None
    assert run(Command("open", "జీమెయిల్"))[1] == [("url", "https://mail.google.com")]


def test_unknown_app_is_none():
    assert AppIndex(APPS, "win32").find("photoshop") is None


# --- actions -------------------------------------------------------------------------------------

def run(command, platform="win32", apps=APPS):
    b = RecordingBackend(platform)
    msg = Executor(b, AppIndex(apps, platform)).run(command)
    return msg, b.calls


def test_open_app_then_site_then_fail():
    assert run(Command("open", "क्रोम")) == ("Opened Google Chrome", [("launch", "Google Chrome")])
    assert run(Command("open", "यूट्यूब"))[1] == [("url", "https://www.youtube.com")]
    msg, calls = run(Command("open", "photoshop"))
    assert calls == [] and "Couldn't find" in msg


def test_shortcuts_follow_the_platform():
    assert run(Command("key", keys=("mod", "c")), "win32")[1] == [("hotkey", "ctrl", "c")]
    assert run(Command("key", keys=("mod", "c")), "darwin")[1] == [("hotkey", "command", "c")]
    assert run(Command("minimize"), "win32")[1] == [("hotkey", "win", "down")]
    assert run(Command("minimize"), "darwin")[1] == [("hotkey", "command", "m")]
    assert run(Command("close"), "linux")[1] == [("hotkey", "alt", "f4")]


def test_type_search_volume_close():
    assert run(Command("type", "नमस्ते"))[1] == [("type", "नमस्ते")]
    assert run(Command("search", "मौसम हैदराबाद"))[1] == [("url", "https://www.google.com/search?q=%E0%A4%AE%E0%A5%8C%E0%A4%B8%E0%A4%AE+%E0%A4%B9%E0%A5%88%E0%A4%A6%E0%A4%B0%E0%A4%BE%E0%A4%AC%E0%A4%BE%E0%A4%A6")]
    assert run(Command("volume", "up"))[1] == [("volume", "up")]
    assert run(Command("close", "क्रोम"))[1] == [("close_app", "Google Chrome")]


# --- the controller: wake word, follow-ups, pause -------------------------------------------------

class Clock:
    t = 100.0

    def __call__(self):
        return self.t


def make_controller():
    clock, reports, backend = Clock(), [], RecordingBackend("win32")
    c = Controller(Settings(), Executor(backend, AppIndex(APPS, "win32")), lambda *a: reports.append(a), clock)
    return c, clock, reports, backend


def test_controller_ignores_room_talk_then_acts_and_allows_follow_up():
    c, clock, reports, backend = make_controller()
    assert c.hear("open chrome") is None and backend.calls == [] and reports == []
    assert c.hear("Viplav, open chrome") == "Opened Google Chrome"
    clock.t += 3
    assert c.hear("नोटपैड खोलो") == "Opened Notepad"          # follow-up: no wake word needed
    clock.t += 30
    assert c.hear("open calculator") is None                  # window has closed


def test_controller_listen_now_and_pause():
    c, clock, reports, backend = make_controller()
    paused = []
    c.on_pause = lambda: paused.append(True)
    c.listen_now()
    assert c.hear("press enter") == "Pressed enter"
    assert c.hear("viplav so jao") == "Paused" and paused == [True]


def test_controller_says_when_it_did_not_understand():
    c, _, reports, backend = make_controller()
    c.hear("viplav what a lovely day")
    assert backend.calls == [] and reports[-1][1] == "Didn't catch a command"


# --- listening ------------------------------------------------------------------------------------

def frames(level: float, seconds: float):
    n = int(seconds * 16000 / FRAME)
    rng = np.random.default_rng(0)
    return [(rng.standard_normal(FRAME) * level * 32768).astype(np.int16) for _ in range(n)]


def test_segmenter_returns_one_sentence_after_a_pause():
    seg = Segmenter()
    out = [seg.feed(f) for f in frames(0.001, 1.0) + frames(0.1, 1.2) + frames(0.001, 1.0)]
    got = [o for o in out if o is not None]
    assert len(got) == 1
    assert 1.2 <= len(got[0]) / 16000 <= 2.2  # the speech, a little lead-in and the pause


def test_segmenter_ignores_clicks_and_quiet():
    seg = Segmenter()
    out = [seg.feed(f) for f in frames(0.001, 1.0) + frames(0.1, 0.08) + frames(0.001, 1.0)]
    assert all(o is None for o in out)


def test_settings_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr("viplav.hands.settings.data_dir", lambda: tmp_path)
    s = Settings.load()
    assert s.model == "small" and s.require_wake
    s.popup_x, s.model = 10, "base"
    s.save()
    again = Settings.load()
    assert again.popup_x == 10 and again.model == "base"
