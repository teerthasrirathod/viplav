# Viplav hands-free — Stage 1

The source of truth for what we are building now. If anything else in this repo disagrees
(the older companion app in `viplav/app.py`, the README's first half), this file wins.

## What it is

Hands-free control of your own devices. You talk; it does it. That's all.

- **It never talks back.** No speech synthesis: it is heavy to run and rarely needed. Feedback
  is a small pill on the screen that shows what it heard and what it did.
- **It is always listening** and starts instantly.
- **Everything runs on the device.** The brain is not Claude, or any AI service: commands are
  understood by plain rules (`viplav/hands/commands.py`) and speech is turned into text by
  Whisper running locally. The model downloads once on first start; after that, no internet
  is needed (except for things you ask for, like a web search).
- **Languages:** English, Hindi, Telugu and Marathi, and any mix of them in one sentence: the
  languages the founders speak. The same mixing design carries into Stage 2.
- **Devices, in order:** Windows → macOS and Linux → Android → iOS. Each must work smoothly
  before Stage 2.
- **Getting it:** one web page (`site/index.html`), "Run any of your devices hands-free with
  Viplav", a download button per platform, one click and it runs.

**Stage 2** (not now): Lambadi/Gor Boli and Kumaoni. They have no written script and no
datasets yet, so that is research. The `web/record.html` page and `tools/export_dataset.py`
are kept for collecting recordings.

Frugal and disruptive: work around limits, ship fast, prove it on real devices, then raise
money and grow. Never claim more than has been tested.

## Using it

Say **"Viplav"** and then the command. After one command, the next needs no "Viplav" for
8 seconds. Click the pill for: Pause/Resume, Listen now (no wake word), My language, Hide, Quit.

| What | English | हिंदी | తెలుగు | मराठी |
|---|---|---|---|---|
| Open an app or site | open chrome | क्रोम खोलो | క్రోమ్ ఓపెన్ చెయ్యి / తెరువు | क्रोम उघडा |
| Close | close / close chrome | क्रोम बंद करो | క్లోజ్ చెయ్యి | बंद करा |
| Type (dictate) | type hello | नमस्ते लिखो | నమస్తే టైప్ చెయ్యి | नमस्कार लिहा |
| Search the web | search weather | मौसम सर्च करो | వాతావరణం వెతుకు | हवामान शोधा |
| Volume | volume up / down, mute | आवाज़ बढ़ाओ / कम करो | సౌండ్ పెంచు / తగ్గించు | आवाज वाढवा / कमी करा |
| Scroll | scroll down | नीचे स्क्रॉल करो | కిందికి స్క్రోల్ | खाली स्क्रॉल करा |
| Keys | press enter, copy, save, new tab, undo | एंटर दबाओ, कॉपी, सेव करो | ఎంటర్ నొక్కు | एंटर दाबा |
| Windows | minimize, maximize, switch window, show desktop, screenshot, lock | | | |
| Stop listening | stop listening / sleep | सो जाओ | నిద్రపో | झोप |

Nothing it does is irreversible: closing asks the app to close normally, so unsaved work still
prompts. Sending messages, payments and deleting files are deliberately not commands yet.

**My language** matters: telling Viplav the language you mostly mix with English makes it
faster (~1.2 s vs 2–6 s per command on a 4-core CPU with the `small` model) and stops Whisper
writing Hindi or Telugu as English-sounding nonsense, which it does on short mixed sentences.

## Settings

`settings.json` in `%APPDATA%\Viplav` (Windows), `~/Library/Application Support/Viplav` (macOS)
or `~/.config/viplav` (Linux). `model`: `base` for weak laptops, `small` (default),
`large-v3-turbo` for strong ones (4–20 s per command on a CPU in our test: too slow for most).
The log is `viplav.log` in the same folder.

## What is tested, and what is not

Tested here (Linux container, no microphone):
- Understanding: 80 unit tests over the four languages, both word orders, mixed sentences,
  app names in three scripts, actions per platform, wake word, follow-ups, pause.
- The real local Whisper pipeline runs end to end (model download, transcription, rules).
- The popup draws, shows Devanagari, opens its menu; key presses work on Linux X11.
- The packaged Linux app (PyInstaller, one 37 MB file) starts, loads the model, shows the
  popup, reports the missing microphone, and a second launch hands over to the first.

**Not tested yet:**
- **Accuracy on real voices.** A robot voice (espeak) was too poor to judge, even in English.
  Record real commands and score them (below). This is the most important open question.
- **Windows and macOS on real machines.** The builds run on GitHub's free runners; the app
  itself has only run on Linux. Opening apps (`Get-StartApps`, `open -a`), closing by name,
  volume and the microphone permission prompt need a person to try them.
- Linux Wayland desktops: synthetic key presses need X11.

Testing on Windows: work through [TESTING_WINDOWS.md](TESTING_WINDOWS.md).

## Score it on real voices

Each founder records ~20 commands in their own mix (any recorder; WAV/M4A/MP3 all work),
one file per command, plus an `expected.tsv`:

```
file            action  arg       language
teertha_01.m4a  open    chrome    te
rishi_04.wav    volume  up        mr
vinay_07.wav    type    नमस्ते     hi
```

```bash
pip install -e ".[hands]"
python tools/eval_commands.py recordings/ --model small
```

It prints, per file, what Whisper heard and what Viplav would do, then the wake-word rate,
the command accuracy and the time per command.

## Run from source

```bash
pip install -e ".[hands]"
viplav-hands                                  # the app
viplav-hands --say "viplav chrome kholo"      # what would it do? (does nothing)
viplav-hands --say "viplav chrome kholo" --do # do it, no microphone
viplav-hands --list-apps                      # apps it can open here
```

Linux also needs `libportaudio2` and `python3-tk`.

## Build the downloads

`.github/workflows/build.yml`, on GitHub's free runners: Actions → "build apps" → Run
workflow gives `Viplav-windows.exe`, `Viplav-mac.zip` and `Viplav-linux` as artifacts.
Pushing a tag such as `v0.1.0` also attaches them to a GitHub Release, which is where the
download page's buttons point.

Costs we are not paying yet: Windows code-signing (removes the SmartScreen warning) and the
Apple Developer Program, $99/year (removes the Gatekeeper warning; needed for notarization).

## Known limits and next steps

1. **Real-voice accuracy** (above), then tune `PROMPTS`, the word lists and the model choice.
2. **Wake word cost:** every sentence said near the computer goes through Whisper to check
   for "Viplav". Next: a tiny custom "Viplav" wake-word model (openWakeWord can be trained free
   on Colab), so Whisper only runs after the name.
3. Start with the computer (a login item / Startup shortcut), as an option in the pill.
4. Android, then iOS. On iOS, Apple does not let other apps listen in the background all the
   time (only Siri can), so iOS will be the closest Apple allows, not identical.
