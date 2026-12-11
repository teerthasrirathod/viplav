# Working on VIPLAV

**Read `docs/HANDS.md` first: it is the source of truth for the product.** Stage 1 is
hands-free control of your devices by voice (`viplav/hands/`), in English, Hindi, Telugu and
Marathi, mixed freely. It listens and acts; it never talks back.

## Principle 1: the brain is not Claude

Nothing in `viplav/hands/` may call Claude or any other AI or speech service. Speech becomes
text with local Whisper; commands are understood by rules in `viplav/hands/commands.py`; the
whole loop works offline once the model is downloaded. No text-to-speech.

The older companion app (`viplav/app.py`, `brain.py`, `claude_code.py`, the speech engines,
`web/`) used Claude and talked back. It is kept only until we decide to remove it; don't
build on it, and don't import it from `viplav/hands/`.

## Principle 2: frugal, and ship fast

- No paid service without asking first. Free tiers only: local machine, GitHub's free Actions
  (the repo is public), free GPU notebooks for training.
- Must run well on the computers people actually have: CPU only, no GPU assumed. Measure the
  time per command when changing models or prompts.
- Cheap must not mean stuck: if something needs money (code-signing, Apple's developer
  account), say what it costs and the closest free alternative.

## Other principles

- **Languages are first-class**, each in its own script. When you add a command, add its
  phrases in all four languages and a test.
- **Be honest about what's tested.** Say what ran on a real device, what ran in a container,
  and what only ran against fakes. Real-voice accuracy and real Windows/macOS behaviour are
  the things most easily over-claimed.
- **Keep it simple:** plain Python, tkinter for the popup, no build step for the site.

## Commands

```bash
pip install -e ".[hands,dev]" && python -m pytest -q       # tests (no microphone, no screen)
viplav-hands --say "viplav chrome kholo"                    # check understanding by hand
python tools/eval_commands.py recordings/ --model small     # accuracy on real recordings
```
