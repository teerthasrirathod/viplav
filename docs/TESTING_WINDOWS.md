# Testing Viplav on Windows — checklist

Work top to bottom. Each test has an ID: when something fails, send the ID, what the pill
said ("Heard: …"), and what happened. That is all the feedback a fix needs.

## 0. Set up (5 minutes, once)

1. Download **Viplav-windows.exe** from https://github.com/teerthasrirathod/viplav/releases/latest
2. Double-click it. Windows will say **"Windows protected your PC"** (it isn't code-signed yet):
   click **More info → Run anyway**. If Windows Defender quarantines it, that's a known false
   alarm for apps packed this way; tell me.
3. Allow the microphone if Windows asks (Settings → Privacy & security → Microphone → let
   desktop apps use it).
4. A dark pill appears near the bottom right: **blue "Getting ready…"** while it downloads the
   speech model the first time (a few hundred MB: wait), then **green "Listening — say
   'Viplav …'"**.
5. Click the pill → **My language** → pick your main language (the one you mix with English).
6. Open **Notepad** yourself once, so the typing tests have somewhere to type.

Speak normally, at arm's length from the laptop mic, then pause. Each command takes ~1–3 s.

## 1. The pill itself

| ID | Do | Expect |
|---|---|---|
| P1 | Drag the pill somewhere else, quit, start again | It comes back where you left it |
| P2 | Click the pill | Menu: Pause, Listen now, My language, Hide, Quit |
| P3 | Pause listening | Grey dot, "Paused"; nothing you say does anything |
| P4 | Resume | Green again |
| P5 | Hide, then double-click Viplav-windows.exe again | The same pill comes back (no second copy) |
| P6 | Pin it to the taskbar (right-click the running icon → Pin), quit, start from taskbar | Starts cleanly |

## 2. Wake word

| ID | Say | Expect |
|---|---|---|
| W1 | "open notepad" (no Viplav), after 10 s of silence | Nothing happens |
| W2 | "Viplav, open notepad" | Notepad opens; pill: "Opened Notepad" |
| W3 | Within 8 s: "open calculator" | Calculator opens (no "Viplav" needed right after a command) |
| W4 | Wait 15 s, then "open calculator" | Nothing (the follow-up window closed) |
| W5 | Click pill → Listen now, then "open calculator" | Opens without "Viplav" |
| W6 | Talk normally near the laptop for a minute (a call, a video) | Nothing happens |

## 3. Open apps and sites

Say "Viplav, …" then:

| ID | English | हिंदी | తెలుగు | मराठी | Expect |
|---|---|---|---|---|---|
| O1 | open notepad | नोटपैड खोलो | నోట్‌ప్యాడ్ ఓపెన్ చెయ్యి | नोटपॅड उघडा | Notepad |
| O2 | open calculator | कैलकुलेटर खोलो | కాలిక్యులేటర్ తెరువు | कॅल्क्युलेटर उघडा | Calculator |
| O3 | open chrome | क्रोम खोलो | క్రోమ్ ఓపెన్ చెయ్యి | क्रोम उघडा | Chrome (or Edge if no Chrome) |
| O4 | open file explorer | फाइल्स खोलो | ఫైల్స్ ఓపెన్ చెయ్యి | फाइल्स उघडा | File Explorer |
| O5 | open settings | सेटिंग्स खोलो | సెట్టింగ్స్ తెరువు | सेटिंग्स उघडा | Windows Settings |
| O6 | open whatsapp | व्हाट्सएप खोलो | వాట్సాప్ ఓపెన్ చెయ్యి | व्हाट्सएप उघडा | WhatsApp app, or web.whatsapp.com if not installed |
| O7 | open youtube | यूट्यूब खोलो | యూట్యూబ్ తెరువు | यूट्यूब उघडा | YouTube in the browser |
| O8 | open gmail | जीमेल खोलो | జీమెయిల్ ఓపెన్ చెయ్యి | जीमेल उघडा | Gmail in the browser |
| O9 | open amazon dot in | — | — | — | amazon.in in the browser |
| O10 | open (an app you have: Spotify, Word, VS Code…) | | | | That app |
| O11 | open photoshop (if you don't have it) | | | | Pill: "Couldn't find an app called …" and nothing else |

## 4. Type (open Notepad and click into it first)

| ID | Say | Expect in Notepad |
|---|---|---|
| T1 | Viplav, type hello world | hello world |
| T2 | विप्लव, नमस्ते दोस्तों लिखो | नमस्ते दोस्तों |
| T3 | విప్లవ్, నేను వస్తున్నాను టైప్ చెయ్యి | నేను వస్తున్నాను |
| T4 | विप्लव, मी येतोय लिहा | मी येतोय |
| T5 | Viplav, type मैं 5 मिनट में आ रहा हूँ | mixed sentence as said |
| T6 | Copy some text yourself, then T1 again, then press Ctrl+V yourself | Your copied text is still on the clipboard (Viplav puts it back) |

## 5. Keys and shortcuts (in Notepad / a browser)

| ID | Say "Viplav, …" | हिंदी / తెలుగు / मराठी | Expect |
|---|---|---|---|
| K1 | press enter | एंटर दबाओ / ఎంటర్ నొక్కు / एंटर दाबा | New line |
| K2 | select all | सब चुनो | All text selected |
| K3 | copy | कॉपी करो / కాపీ చెయ్యి | Copied |
| K4 | paste | पेस्ट करो / పేస్ట్ చెయ్యి | Pasted |
| K5 | undo | अनडू करो | Last change undone |
| K6 | save | सेव करो / సేవ్ చెయ్యి / सेव्ह करा | Save dialog (cancel it) |
| K7 | press backspace | बैकस्पेस दबाओ | One character deleted |
| K8 | (in Chrome) new tab | नया टैब / కొత్త ట్యాబ్ | New tab |
| K9 | (in Chrome) close tab | टैब बंद करो | Tab closes |
| K10 | (in Chrome) refresh | रिफ्रेश करो / రిఫ్రెష్ చెయ్యి | Page reloads |
| K11 | (in Chrome) go back | पीछे जाओ / వెనక్కి | Previous page |

## 6. Search, volume, scroll

| ID | Say "Viplav, …" | Expect |
|---|---|---|
| S1 | search weather in hyderabad | Google results in the browser |
| S2 | हैदराबाद का मौसम सर्च करो | Google results, Hindi query |
| S3 | హైదరాబాద్ వాతావరణం వెతుకు | Google results, Telugu query |
| S4 | पुण्याचे हवामान शोधा | Google results, Marathi query |
| V1 | volume up / आवाज़ बढ़ाओ / సౌండ్ పెంచు / आवाज वाढवा | Volume +10 (Windows volume popup shows) |
| V2 | volume down / आवाज़ कम करो / సౌండ్ తగ్గించు / आवाज कमी करा | Volume −10 |
| V3 | mute / म्यूट करो / మ్యూట్ చెయ్యి | Mute toggles |
| R1 | (on a long web page) scroll down / नीचे स्क्रॉल करो / కిందికి స్క్రోల్ చెయ్యి / खाली स्क्रॉल करा | One page down |
| R2 | scroll up / ऊपर स्क्रॉल करो / పైకి స్క్రోల్ చెయ్యి | One page up |

## 7. Windows

| ID | Say "Viplav, …" | Expect |
|---|---|---|
| X1 | minimize / मिनिमाइज़ करो / మినిమైజ్ చెయ్యి | Current window minimizes |
| X2 | maximize / full screen | Current window maximizes |
| X3 | switch window / विंडो बदलो / విండో మార్చు | Jumps to the previous window |
| X4 | show desktop / डेस्कटॉप दिखाओ | Desktop shows |
| X5 | take screenshot / स्क्रीनशॉट लो | Snipping bar appears |
| X6 | close (with Calculator in front) / बंद करो / క్లోజ్ చెయ్యి | Calculator closes |
| X7 | close notepad / नोटपैड बंद करो (with unsaved text) | Notepad asks to save (it must not just vanish) |
| X8 | lock screen / लॉक करो (last: you'll need your PIN) | Screen locks |

## 8. Stop listening

| ID | Say | Expect |
|---|---|---|
| Z1 | Viplav, stop listening / विप्लव, सो जाओ / విప్లవ్, నిద్రపో / विप्लव, झोप | Grey "Paused"; click → Resume to continue |

## 9. Speed and comfort (just tell me)

- Roughly how long from finishing a sentence to the action? (Feel: instant / 1–2 s / slow)
- Laptop model, RAM, and whether the fan spins up while Viplav runs.
- Which language worked best and worst for you.

## Sending results

Easiest: a list like `O3 ✗ heard "क्रोम खुलो" → nothing`, `T2 ✓`, `V1 ✓`.

If something crashes or a test does nothing at all, also send the log:
press **Win+R**, paste `%APPDATA%\Viplav`, press Enter, and send **viplav.log**.
