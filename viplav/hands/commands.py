"""Understand a spoken sentence as one command. Plain rules: no AI service, instant, offline.

Word order is handled both ways: English puts the verb first ("open chrome"); Hindi, Marathi
and Telugu put it last ("chrome खोलो", "క్రోమ్ ఓపెన్ చెయ్యి"). Mixed sentences work because
every word is checked against every language's list.

To add a phrase, add it to the lists below (in any script) and add a test.
"""

import re
from dataclasses import dataclass

from .words import normalize, skeleton, tokens

# --- Vocabulary (written naturally; normalized at import) -------------------------------------

WAKE_WORDS = ["viplav", "viplab", "biplav", "विप्लव", "विप्लव्", "విప్లవ్", "విప్లవ"]

# Light verbs and politeness words that carry no meaning for a command.
FILLERS = {
    "please", "the", "a", "an", "app", "application", "my", "now", "for", "me", "on",
    "कृपया", "जरा", "ज़रा", "को", "करो", "कर", "करिए", "कीजिए", "दो", "दीजिए", "करा", "करो ना", "ना",
    "से", "में", "मध्ये", "ला", "हे", "चा", "ची",
    "చెయ్యి", "చేయి", "చేయండి", "చెయ్యండి", "చెయ్", "ని", "ను", "ఒకసారి", "దయచేసి",
    "karo", "kar", "kardo", "do", "zara", "jara", "cheyyi", "cheyi",
}

PAUSE = [
    "stop listening", "go to sleep", "sleep", "pause",
    "सुनना बंद करो", "सो जाओ", "रुक जाओ",
    "ऐकणे थांबव", "झोप",
    "వినడం ఆపు", "నిద్రపో", "ఆగు",
    "so jao", "suno mat", "ruk jao",
]

VOLUME_WORDS = {"volume", "sound", "आवाज", "आवाज़", "वॉल्यूम", "वॉल्यूम", "साउंड", "వాల్యూమ్", "సౌండ్", "awaaz", "awaz", "aawaz"}
SCROLL_WORDS = {"scroll", "स्क्रॉल", "స్క్రోల్", "page", "पेज", "పేజీ"}
UP_WORDS = {"up", "increase", "louder", "raise", "बढ़ाओ", "बढ़ा", "बढ़ाइए", "ज्यादा", "ज़्यादा", "ऊपर", "उपर",
            "वाढव", "वाढवा", "जास्त", "वर", "పెంచు", "పెంచండి", "పైకి", "ఎక్కువ", "badhao", "badha", "upar", "zyada"}
DOWN_WORDS = {"down", "decrease", "lower", "reduce", "quieter", "कम", "घटाओ", "नीचे", "खाली", "कमी",
              "తగ్గించు", "తగ్గించండి", "కిందికి", "కిందకి", "తక్కువ", "kam", "neeche", "niche", "ghatao"}
MUTE_WORDS = {"mute", "unmute", "silent", "म्यूट", "चुप", "మ్యూట్", "chup"}

# Verbs, per action. A command uses the first matching action in this order.
VERBS: dict[str, list[str]] = {
    "type": ["type", "write", "dictate", "likho", "likh do", "टाइप", "लिखो", "लिख दो", "लिखिए", "लिहा", "लिही", "लिहून",
             "టైప్", "రాయి", "రాయండి", "వ్రాయి"],
    "search": ["search", "search for", "google", "look up", "सर्च", "खोजो", "ढूंढो", "ढूँढो", "खोजिए", "शोधा", "शोध",
               "వెతుకు", "వెతకండి", "సెర్చ్", "dhundo", "khojo"],
    "open": ["open", "launch", "start", "run", "kholo", "khol do", "chalu karo", "ओपन", "खोलो", "खोल दो", "खोल",
             "खोलिए", "चालू", "शुरू", "उघड", "उघडा", "सुरू", "ఓపెన్", "తెరువు", "తెరవు", "తెరవండి", "ప్రారంభించు", "ughad"],
    "close": ["close", "quit", "exit", "band karo", "band kar do", "बंद", "बंद करो", "बंद कर दो", "बंद करा",
              "క్లోజ్", "మూసివేయి", "మూసేయి", "మూసివేయండి", "close cheyyi"],
    "minimize": ["minimize", "minimise", "hide window", "मिनिमाइज", "मिनिमाइज़", "छोटा", "మినిమైజ్"],
    "maximize": ["maximize", "maximise", "full screen", "fullscreen", "मैक्सिमाइज", "बड़ा", "मोठा", "మ్యాక్సిమైజ్", "ఫుల్ స్క్రీన్"],
    "switch": ["switch window", "next window", "alt tab", "change window", "विंडो बदलो", "दूसरी विंडो", "విండో మార్చు"],
    "desktop": ["show desktop", "go to desktop", "डेस्कटॉप दिखाओ", "डेस्कटॉप", "డెస్క్‌టాప్"],
    "screenshot": ["screenshot", "screen shot", "take screenshot", "स्क्रीनशॉट", "స్క్రీన్‌షాట్", "స్క్రీన్ షాట్"],
    "lock": ["lock screen", "lock computer", "lock", "लॉक", "లాక్"],
}

PRESS_VERBS = {"press", "hit", "दबाओ", "दबा", "दबाइए", "दाबा", "दाब", "నొక్కు", "నొక్కండి", "dabao", "daba",
               "go", "जाओ", "जा", "jao", "जा", "वेळ", "వెళ్ళు", "వెళ్లు"}  # "go" for "पीछे जाओ", "go back"

# Keys and shortcuts. "mod" means Ctrl on Windows/Linux and Cmd on macOS.
KEYS: dict[str, tuple[str, ...]] = {
    "enter": ("enter",), "एंटर": ("enter",), "ఎంటర్": ("enter",),
    "escape": ("esc",), "esc": ("esc",), "एस्केप": ("esc",),
    "backspace": ("backspace",), "बैकस्पेस": ("backspace",), "బ్యాక్‌స్పేస్": ("backspace",),
    "tab": ("tab",), "टैब": ("tab",), "ట్యాబ్": ("tab",),
    "space": ("space",), "स्पेस": ("space",), "స్పేస్": ("space",),
    "delete": ("delete",), "डिलीट": ("delete",), "డిలీట్": ("delete",),
    "copy": ("mod", "c"), "कॉपी": ("mod", "c"), "కాపీ": ("mod", "c"),
    "paste": ("mod", "v"), "पेस्ट": ("mod", "v"), "పేస్ట్": ("mod", "v"),
    "cut": ("mod", "x"), "कट": ("mod", "x"),
    "undo": ("mod", "z"), "अनडू": ("mod", "z"), "అన్‌డూ": ("mod", "z"),
    "redo": ("mod", "y"),
    "save": ("mod", "s"), "सेव": ("mod", "s"), "सेव्ह": ("mod", "s"), "సేవ్": ("mod", "s"),
    "select all": ("mod", "a"), "सब चुनो": ("mod", "a"),
    "new tab": ("mod", "t"), "नया टैब": ("mod", "t"), "కొత్త ట్యాబ్": ("mod", "t"),
    "close tab": ("mod", "w"), "टैब बंद": ("mod", "w"),
    "refresh": ("f5",), "reload": ("f5",), "रिफ्रेश": ("f5",), "రిఫ్రెష్": ("f5",),
    "go back": ("alt", "left"), "back": ("alt", "left"), "पीछे": ("alt", "left"), "వెనక్కి": ("alt", "left"),
    "page down": ("pagedown",), "page up": ("pageup",),
}


def _norm_list(items) -> list[tuple[str, ...]]:
    out = {tuple(normalize(i).split()) for i in items}
    return sorted((p for p in out if p), key=len, reverse=True)  # longest phrase wins


_PAUSE = _norm_list(PAUSE)
_FILLERS = {normalize(f) for f in FILLERS if " " not in f}
_VERBS = {action: _norm_list(words) for action, words in VERBS.items()}
_PRESS = {normalize(w) for w in PRESS_VERBS}
_KEYS = {tuple(normalize(k).split()): v for k, v in KEYS.items()}
_KEY_PHRASES = sorted(_KEYS, key=len, reverse=True)
_VOLUME = {normalize(w) for w in VOLUME_WORDS}
_SCROLL = {normalize(w) for w in SCROLL_WORDS}
_UP = {normalize(w) for w in UP_WORDS}
_DOWN = {normalize(w) for w in DOWN_WORDS}
_MUTE = {normalize(w) for w in MUTE_WORDS}
_WAKE = {normalize(w) for w in WAKE_WORDS}
_WAKE_SKELETONS = {skeleton(w) for w in WAKE_WORDS} | {"bplv", "vplb", "bplb"}


@dataclass(frozen=True)
class Command:
    action: str  # open, close, type, search, key, volume, scroll, minimize, maximize, switch, desktop, screenshot, lock, pause
    arg: str = ""
    keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class Heard:
    """What one sentence meant."""

    woke: bool                 # it started with the wake word (or the wake word wasn't needed)
    command: Command | None    # None: nothing we know how to do
    text: str                  # the sentence without the wake word


def is_wake(word: str) -> bool:
    n = normalize(word)
    if not n:
        return False
    sk = skeleton(n)
    # Whisper hears the name as Viplav, Biplav, Viplam, Miplav…: same outline with v/b/m swapped.
    return n in _WAKE or sk in _WAKE_SKELETONS or re.fullmatch(r"[vbm]pl[vbm]", sk) is not None


def _find(phrases: list[tuple[str, ...]], toks: list[str]) -> list[tuple[int, int]]:
    """Every (start, end) where one of the phrases occurs in toks."""
    hits = []
    for p in phrases:
        n = len(p)
        for i in range(len(toks) - n + 1):
            if tuple(toks[i:i + n]) == p:
                hits.append((i, i + n))
    return hits


def _rest(raw: list[str], toks: list[str], start: int, end: int, keep_fillers: bool = False) -> str:
    """The words around the verb: what to open, type or search."""
    if start == 0:
        idx = range(end, len(toks))            # verb first: "open chrome", "type hello"
    elif end == len(toks) or all(t in _FILLERS for t in toks[end:]):
        idx = range(0, start)                  # verb last: "chrome खोलो", "hello लिखो"
    else:
        idx = [*range(0, start), *range(end, len(toks))]
    if keep_fillers:  # dictation: keep the words exactly, punctuation included
        words = [raw[i] for i in idx]
    else:  # a name or a search: no fillers, no trailing full stops
        words = [raw[i].strip(".,!?;:।\"'“”") for i in idx if toks[i] not in _FILLERS]
    if keep_fillers:
        # Drop light verbs right next to the verb ("टाइप करो hello" -> "hello").
        while words and normalize(words[0]) in _FILLERS and start == 0:
            words.pop(0)
    return " ".join(words).strip()


def understand(text: str, *, require_wake: bool = True) -> Heard:
    raw = [w for w in text.split() if normalize(w)]
    toks = [normalize(w) for w in raw]

    woke = not require_wake
    for n in (1, 2):  # "Viplav," or "Vip lav"
        if len(raw) >= n and is_wake("".join(raw[:n])):
            woke, raw, toks = True, raw[n:], toks[n:]
            break
    rest_text = " ".join(raw)
    if not woke or not toks:
        return Heard(woke, None, rest_text)
    return Heard(True, _command(raw, toks), rest_text)


def _command(raw: list[str], toks: list[str]) -> Command | None:
    if _find(_PAUSE, toks):
        return Command("pause")

    words = set(toks)
    if words & _MUTE:
        return Command("volume", "mute")
    if words & _VOLUME:
        if words & _UP:
            return Command("volume", "up")
        if words & _DOWN:
            return Command("volume", "down")
    if words & _SCROLL or ({"नीचे", "ऊपर", "upar", "neeche"} & words and len(toks) <= 3):
        if words & _UP:
            return Command("scroll", "up")
        if words & _DOWN:
            return Command("scroll", "down")

    # Verb actions. Prefer a verb at the very start (English order), then the one nearest the end.
    found = []
    for action, phrases in _VERBS.items():
        for start, end in _find(phrases, toks):
            found.append((action, start, end))
    if found:
        first = [f for f in found if f[1] == 0]
        action, start, end = max(first, key=lambda f: f[2]) if first else max(found, key=lambda f: (f[2], f[2] - f[1]))
        if action == "type":
            arg = _rest(raw, toks, start, end, keep_fillers=True)
            return Command("type", arg) if arg else None
        if action in ("open", "search"):
            arg = _rest(raw, toks, start, end)
            return Command(action, arg) if arg else None
        if action == "close":
            # A key phrase like "close tab" is a shortcut, not closing an app called "tab".
            key = _key_in(toks)
            if key and key[0] != "esc":
                return Command("key", keys=key)
            return Command("close", _rest(raw, toks, start, end))
        return Command(action)

    key = _key_in(toks)
    if key:
        return Command("key", keys=key)
    return None


def _key_in(toks: list[str]) -> tuple[str, ...] | None:
    hits = _find(_KEY_PHRASES, toks)
    if not hits:
        return None
    others = [t for i, t in enumerate(toks) if not any(s <= i < e for s, e in hits)]
    # Only a key sentence if the remaining words are a press verb or fillers ("enter दबाओ").
    if all(t in _PRESS or t in _FILLERS for t in others):
        start, end = max(hits, key=lambda h: h[1] - h[0])
        return _KEYS[tuple(toks[start:end])]
    return None
