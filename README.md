# Desktop Summer

Desktop Summer is a lightweight Python/PyQt5 desktop companion. Summer appears
as a frameless, transparent, always-on-top character, with real frame-based
animations, short speech bubbles, and a shortcut to open the real Muse chat.

## Install and run

Install the only required dependency:

```bash
pip install PyQt5
```

Run from this project folder:

```powershell
py desktop_avatar.py
```

On macOS, run:

```bash
python3 desktop_avatar.py
```

On Windows, `Start Summer.bat` launches the avatar with `pythonw` (or `pyw`)
without a console window. Closing the terminal or VS Code will not close an
avatar launched this way.

To start Summer automatically when you sign in to Windows, run `StartUp.bat`.
It creates a `Desktop Summer` shortcut in your Windows Startup folder. To
disable auto-start, remove that shortcut from the Startup folder.

## Controls

| Action | Result |
|---|---|
| Hover | Plays a wake-up/stretch animation, subject to a cooldown |
| Left-click | A release less than 5 pixels from the press plays a celebration and, after a short double-click check, opens Muse Quick chat |
| Double-click | Plays the magic animation instead of opening chat |
| Left-drag | Moves Summer; movement of 5 pixels or more is treated as dragging, not clicking |
| Mouse wheel over Summer | Resizes her while keeping the bottom-right corner anchored |
| Right-click | Opens the menu for chat, state, size, focus timer, Steady, always-on-top, and Quit |

Muse Quick chat uses **Ctrl+Alt+Space** on Windows and **Option+Space** on
macOS. Muse must be installed and running; the hotkey can be changed in Muse
settings. On macOS, allowing the app that runs Python to control the computer
may require Accessibility permission. The **Open muse.ai in Browser** menu
item is available as a fallback.

The right-click **State** menu offers Auto, Idle, Working, Magic, Music, and
Sleepy. Auto mode responds to mouse activity, time of day, Spotify playback,
and focus/break timers. Focus mode runs for 25 minutes, followed by a
5-minute break. The **Steady (no shake)** option is enabled by default.
Choose a size from the **Size** menu or scroll over Summer to adjust it.

## What's included

- `desktop_avatar.py` — the PyQt5 desktop companion.
- `animations/` — bundled WebP frame sequences for idle, hover, click,
  working, and magic.
- `avatar.png` and `avatar.svg` — alternate avatar assets.
- `requirements.txt` — PyQt5 dependency.
- `Start Summer.bat` — detached Windows launcher.
- `StartUp.bat` — adds the launcher to Windows startup.

The built-in animation sequences are 480×480 at 24 fps. Sleepy and dragging
reuse the idle and hover frames with different display treatments; Music
reuses the working frames with music notes. If the animation sequences are
unavailable, the app looks for `avatar.gif`, `avatar.png`, `avatar.webp`, then
`avatar.svg` beside the script. Drop your own asset there using one of those
names. A drawn placeholder is used if no supported image is available.

## Adjustments and limitations

Timing and sizing values, including the default avatar height, click threshold,
sleep timer, focus/break lengths, and animation frame rate, are named constants
near the top of `desktop_avatar.py`.

Spotify detection requires the Spotify desktop app: Windows checks its window
title, and macOS checks the Spotify player state. Detection is best-effort and
updates every five seconds. Muse must be running for its desktop hotkey to
open Quick chat. A still avatar image cannot provide character-specific
movement; real character animation requires animation frames.

## Prompt to paste into Muse

To ask Muse to build a companion from this specification, open the real Muse
chat, replace the bracketed examples with your own details, copy the complete
prompt below, paste it into Muse, and send it. Attach reference artwork or
animation clips in the Muse chat if you have them.

```text
Build me a complete, lightweight desktop avatar companion in Python (PyQt5)
that lives on my desktop like a real animated character. Build the actual
files, test them, and give me a downloadable zip — don't just explain.

MY CHARACTER
- Name: [e.g. Summer]
- Looks like: [describe the character, or attach a reference image / animated
  clips with transparent backgrounds. The avatar must look exactly like this
  character, in Japanese anime style. If I give you animated clips, use them
  as the animation source. If I only give a still image, tell me clearly what
  animation is and isn't possible instead of faking it.]
- Personality / lines: [e.g. cheerful, encouraging, short friendly speech
  bubbles in English]
- My OS: [Windows / Mac]
- Chat app to open on click: [e.g. Muse app Quick chat — Ctrl+Alt+Space on
  Windows, Option+Space on Mac. It must open the REAL chat, not a fake local
  chat window.]

CORE WINDOW
- Frameless, transparent background, always-on-top, no taskbar icon.
- Starts in the bottom-right corner of the screen.
- Draggable anywhere with the left mouse button.
- Click vs drag: only count it as a click if the mouse moved LESS THAN
  5 PIXELS between press and release, so dragging never triggers the click.
  Dragging shouldn't start until the 5px threshold is passed (no jitter).
- Double-click is a separate action and must NOT also trigger the single
  click (delay the single-click action ~280ms and cancel it on double-click).

ANIMATION — REAL MOVEMENT, HIGH QUALITY, NO SHAKING
- Real frame animation (frame sequences per state), not a still image being
  bobbed/rotated around. States: idle, hover, click, working, magic,
  music, sleepy, dragging.
- Extract frames at the source clips' NATIVE resolution and FULL frame rate,
  full color (transparent WebP quality ~90). Do NOT downscale frames, halve
  the fps, or quantize to 256 colors to save space — that made it blurry.
- Render at the display's device pixel ratio (pre-scale and cache frames at
  size × DPR) so it's crisp on Windows display scaling 125%/150% and HiDPI.
- Stabilize frames (align each frame's alpha centroid with a low-pass
  smoothed path) so the character doesn't wobble/shake.
- Steady mode ON by default: no bobbing, no tilting, calm half-speed
  idle/working loops, and dragging glides smoothly instead of snapping to
  every mouse poll. A right-click toggle can turn bouncy mode back on.
- Lightweight: cache pre-scaled frames, free other states' caches, one
  timer, negligible CPU.

SITUATIONAL STATES (auto-switching, plus a manual override menu)
- Idle: sway/blink loop; every ~1 min a random stretch or magic, sometimes a
  short encouraging speech bubble.
- Hover: wake-up/stretch animation (with a cooldown so it doesn't spam).
- Click: celebration animation + sparkles, opens my real chat app via its
  hotkey, then switches to Working for 10 minutes.
- Double-click: magic/special animation.
- Working: typing-at-laptop style animation.
- Music: detect Spotify playing (Windows: Spotify window title is
  "Artist - Song" while playing vs "Spotify Premium" when paused, checked
  every 5s; Mac: player state via AppleScript). Headphones/music-notes
  animation while music plays; back to normal when paused.
- Sleepy: no mouse movement for 3 minutes, or 23:00–07:00 — slow, dimmed,
  floating Zzz. Gets progressively slower/dimmer/more Zzz each hour past
  midnight, with an occasional gentle "sleep soon?" nag after 01:00.
  Moving the mouse wakes her with a stretch.
- Dragging: stretch pose while dragged (tilt only if Steady is off).
- Break reminder: after 50 min of continuous activity, celebration +
  stretch reminder.
- Focus timer: right-click menu, 25 min focus (working animation +
  countdown label under the avatar, focus beats music/sleepy), then
  celebration + 5 min break countdown, then back-to-work message.
  Start/stop from the menu.
- Time-of-day greetings on startup (morning stretch, late-night line).

RIGHT-CLICK MENU
- Open Chat / Open chat website in browser (fallback)
- State: Auto / Idle / Working / Magic / Music / Sleepy (manual override)
- Focus Timer: Start 25 min / Stop
- Size: Tiny 50% / Small 75% / Normal 100% / Big 125%
  (also mouse-wheel over the avatar resizes smoothly, corner anchored)
- Steady (no shake) toggle
- Always on Top toggle
- Quit

FALLBACKS & FILES
- If animation folders are missing, fall back to avatar.gif > avatar.png >
  avatar.webp > avatar.svg in the script folder (tell me where to drop my
  own file), then a built-in drawn placeholder.
- Deliver: desktop_avatar.py, animations/<state>/ frame folders,
  avatar.png, requirements.txt (PyQt5), README.md with install/run/controls.
- Exact install command: pip install PyQt5
- Run instructions for Windows (py desktop_avatar.py) and Mac
  (python3 desktop_avatar.py).
- Include "Start <Name>.bat" that launches detached with pythonw (no
  console) so closing VS Code / the terminal does NOT quit the avatar,
  plus "Add to Startup.bat" / "Remove from Startup.bat" for auto-start
  on Windows login.

QUALITY BAR
- Test before delivering: compile check + headless smoke tests proving
  click (<5px) opens chat, drag (>=5px) doesn't, double-click doesn't open
  chat, state transitions (away→sleepy, music on/off, focus→break),
  resize anchoring, and smooth drag.
- Be honest about limits (e.g. source clip resolution is the quality cap,
  music detection needs the Spotify desktop app, chat hotkey needs the
  chat app running). Never fake a feature with a local imitation.
- Keep all timings/sizes as named constants at the top of the script so I
  can tweak them.
```
