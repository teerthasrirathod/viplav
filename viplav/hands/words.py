"""Text helpers shared by the understanding and app-matching code.

Speech comes back from Whisper in whichever script the language uses (Devanagari for Hindi
and Marathi, Telugu script for Telugu, Latin for English and often for Hinglish). Commands
are matched after `normalize`, and app names are matched on a rough Latin `skeleton`, so
"Chrome", "क्रोम" and "క్రోమ్" can all reach the same app.
"""

import re
import unicodedata

_NUKTA = "़"
_INVISIBLE = dict.fromkeys(map(ord, "​‌‍﻿"))
# Punctuation Whisper writes, including the Devanagari danda.
_PUNCT = re.compile(r"[.,!?;:\"'“”‘’()\[\]{}…।॥—–\-]+")


def normalize(text: str) -> str:
    """Lowercase, drop punctuation, invisible joiners and nuktas, and collapse spaces."""
    text = unicodedata.normalize("NFC", text).translate(_INVISIBLE)
    text = unicodedata.normalize("NFD", text).replace(_NUKTA, "")
    text = unicodedata.normalize("NFC", text)
    text = _PUNCT.sub(" ", text.lower())
    return " ".join(text.split())


def tokens(text: str) -> list[str]:
    return normalize(text).split()


# --- Rough romanization, only for fuzzy matching (not for showing to people) ---------------

_DEVA_CONS = dict(zip(
    "कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ",
    "k kh g gh n ch chh j jh n t th d dh n t th d dh n p f b bh m y r l v sh sh s h l".split(),
))
_DEVA_VOWELS = dict(zip("अआइईउऊऋएऐओऔऑऍ", "a a i i u u ri e ai o au o e".split()))
_DEVA_SIGNS = dict(zip("ािीुूृेैोौॉॅ", "a i i u u ri e ai o au o e".split()))

_TELU_CONS = dict(zip(
    "కఖగఘఙచఛజఝఞటఠడఢణతథదధనపఫబభమయరఱలళవశషసహ",
    "k kh g gh n ch chh j jh n t th d dh n t th d dh n p f b bh m y r r l l v sh sh s h".split(),
))
_TELU_VOWELS = dict(zip("అఆఇఈఉఊఋఎఏఐఒఓఔ", "a a i i u u ri e e ai o o au".split()))
_TELU_SIGNS = dict(zip("ాిీుూృెేైొోౌ", "a i i u u ri e e ai o o au".split()))

_CONS = {**_DEVA_CONS, **_TELU_CONS}
_VOWELS = {**_DEVA_VOWELS, **_TELU_VOWELS}
_SIGNS = {**_DEVA_SIGNS, **_TELU_SIGNS}
_VIRAMA = {"्", "్"}
_NASAL = {"ं", "ँ", "ం", "ఁ"}
_VISARGA = {"ः", "ః"}


def romanize(text: str) -> str:
    """Devanagari/Telugu to plain Latin letters. Latin text passes through unchanged."""
    out: list[str] = []
    pending_a = False  # a consonant is waiting for its inherent vowel
    for ch in normalize(text):
        if ch in _CONS:
            if pending_a:
                out.append("a")
            out.append(_CONS[ch])
            pending_a = True
        elif ch in _SIGNS:
            out.append(_SIGNS[ch])
            pending_a = False
        elif ch in _VIRAMA:
            pending_a = False
        else:
            if pending_a and ch == " ":
                pending_a = False  # word-final inherent vowel is usually silent
            elif pending_a:
                out.append("a")
                pending_a = False
            if ch in _VOWELS:
                out.append(_VOWELS[ch])
            elif ch in _NASAL:
                out.append("n")
            elif ch in _VISARGA:
                out.append("h")
            else:
                out.append(ch)
    return "".join(out)


_SKELETON_SUBS = [("ph", "f"), ("ck", "k"), ("ch", "k"), ("c", "k"), ("q", "k"), ("w", "v"), ("z", "j"), ("x", "ks")]


def skeleton(text: str) -> str:
    """Consonant outline of a word, so spellings in different scripts line up.

    "whatsapp" and "व्हाट्सएप" both become "vhtsp".
    """
    s = re.sub(r"[^a-z]", "", romanize(text))
    for a, b in _SKELETON_SUBS:
        s = s.replace(a, b)
    if not s:
        return ""
    head, rest = s[0], re.sub(r"[aeiouy]", "", s[1:])
    s = head + rest
    return re.sub(r"(.)\1+", r"\1", s)
