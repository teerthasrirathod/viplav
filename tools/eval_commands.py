"""Score Viplav on real recordings: did it hear the wake word, get the command right, and how fast?

Record each command as its own file with any phone or laptop recorder (WAV, M4A, MP3, OGG all
work). Put the files in one folder with an `expected.tsv` beside them, one line per file:

    file            action  arg              language
    teertha_01.m4a  open    chrome           te
    rishi_04.wav    volume  up               mr
    vinay_07.wav    type    नमस्ते दोस्तों      hi

`arg` is what should be opened, typed or searched; for keys write the key (`enter`, `copy`);
for volume/scroll write `up`, `down` or `mute`. `language` is the speaker's main language
(the "My language" setting), or `auto`.

    python tools/eval_commands.py recordings/ --model small
"""

import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from viplav.hands.apps import canonical  # noqa: E402
from viplav.hands.commands import KEYS, understand  # noqa: E402
from viplav.hands.ears import Transcriber  # noqa: E402
from viplav.hands.words import normalize  # noqa: E402


def matches(command, action: str, arg: str) -> bool:
    if command is None or command.action != action:
        return False
    if action == "key":
        return command.keys == KEYS.get(normalize(arg), (arg,))
    if action in ("open", "close"):
        return canonical(command.arg) == canonical(arg)
    if action in ("type", "search"):
        return normalize(command.arg) == normalize(arg)
    return command.arg == arg or not arg


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--model", default="small")
    p.add_argument("--compute-type", default="int8")
    args = p.parse_args()

    from faster_whisper import decode_audio

    rows = list(csv.DictReader((args.folder / "expected.tsv").open(encoding="utf-8"), delimiter="\t"))
    t0 = time.perf_counter()
    tr = Transcriber(args.model, args.compute_type)
    print(f"model {args.model} loaded in {time.perf_counter() - t0:.1f}s\n")

    woke = right = 0
    latencies = []
    for row in rows:
        tr.language = row.get("language") or "auto"
        audio = decode_audio(str(args.folder / row["file"]), sampling_rate=16000)
        t = time.perf_counter()
        text, lang = tr.transcribe(audio)
        latencies.append(time.perf_counter() - t)
        heard = understand(text)
        ok = matches(heard.command, row["action"], row.get("arg", ""))
        woke += heard.woke
        right += ok
        mark = "OK  " if ok else ("WAKE" if heard.woke else "MISS")
        print(f"{mark} {latencies[-1]:4.1f}s [{lang}] {row['file']}: heard “{text}” -> {heard.command}")

    n = len(rows) or 1
    print(f"\nwake word heard: {woke}/{len(rows)} ({100 * woke / n:.0f}%)")
    print(f"command right:   {right}/{len(rows)} ({100 * right / n:.0f}%)")
    if latencies:
        lat = sorted(latencies)
        print(f"time per command: median {statistics.median(lat):.1f}s, slowest {lat[-1]:.1f}s")


if __name__ == "__main__":
    main()
