#!/usr/bin/env python3
"""
Desktop Summer — frameless, transparent, always-on-top desktop avatar
who really moves: real frame animation of Summer (idle / hover / click).

Run:
    pip install PyQt5
    python desktop_avatar.py          # Windows: py desktop_avatar.py

Controls:
    Hover her .................... she stretches / wakes up
    Click her (< 5 px movement) .. celebration + opens THIS Muse chat via the
                                   Muse app's Quick chat hotkey (Windows
                                   Ctrl+Alt+Space, Mac Option+Space; Muse app
                                   must be running, tray is fine), then she
                                   switches to working mode beside you
    Double-click her ............. magic-orb animation
    Drag her (>= 5 px movement) .. move her; she stretches and tilts as you drag
    Right-click .................. Open Muse Chat / Open muse.ai / State
                                   (Auto, Idle, Working, Magic, Sleepy) /
                                   Always on Top toggle / Quit

Automatic states (Auto mode):
    idle ...... normal sway/blink loop; every ~1 min a random stretch or magic
    working ... after you open chat with her (10 min), typing at her laptop
    sleepy .... you haven't moved the mouse for 3 min, or it's 23:00-07:00:
                slow, dimmed, floating Zzz. Move the mouse / hover to wake her
    break ..... after 50 min of continuous activity she celebrates and
                reminds you to stretch (then the timer restarts)
    music ..... Spotify playing (detected from its window title on Windows,
                player state on Mac): headphones on, bobbing to the beat
                with floating music notes
    sleepier .. past midnight she gets progressively slower/dimmer with
                more Zzz, and starts nagging you to sleep
    focus ..... right-click > Focus Timer > Start 25 min: she works with a
                countdown under her, then celebrates and times a 5 min break

Animation files (bundled, 24 fps transparent WebP sequences at the
clips' native 480x480, rendered at your display's pixel ratio so she
stays crisp on scaled/HiDPI screens):
    animations/idle/    looping idle (sway, hair, blink)
    animations/hover/   played once on hover (stretch)
    animations/click/   played once on click (cape + star celebration)
Replace those PNGs with your own frames to change her. If the animations/
folder is missing, avatar.gif > avatar.png > avatar.webp > avatar.svg in
this folder is used instead, with a gentle bob.
"""

import math
import random
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import Qt, QTimer, QPoint, QRectF
from PyQt5.QtGui import (QPixmap, QMovie, QPainter, QColor, QPen, QBrush,
                         QFont, QCursor)
from PyQt5.QtWidgets import QApplication, QWidget, QLabel, QMenu, QAction

try:
    from PyQt5.QtSvg import QSvgRenderer
except ImportError:
    QSvgRenderer = None

BASE_DIR = Path(__file__).resolve().parent
AVATAR_HEIGHT = 300          # default size; right-click > Size or scroll on her
WIDGET_W, WIDGET_H = 340, 380
CLICK_MAX_MOVE_PX = 5        # press->release under this = click; over = drag
ANIM_FPS = 24   # full frame rate of the source clips
MUSE_URL = "https://muse.ai"
SLEEPY_AFTER_SEC = 180       # no mouse movement -> sleepy
WORKING_AFTER_CHAT_SEC = 600 # working mode after opening chat
BREAK_AFTER_SEC = 50 * 60    # continuous activity -> stretch reminder
LOOPING_STATES = {"idle", "working", "sleepy", "dragging", "music"}
FOCUS_MINUTES = 25
BREAK_MINUTES = 5
MUSIC_CHECK_SEC = 5


def open_muse_chat():
    """Open the real Muse chat via the Muse app's Quick chat hotkey."""
    if sys.platform.startswith("win"):
        # Ctrl+Alt+Space = Muse Windows app Quick chat (changeable in
        # Muse Settings > General; edit the VK codes here if you changed it).
        import ctypes
        VK_CONTROL, VK_MENU, VK_SPACE, KEYUP = 0x11, 0x12, 0x20, 0x0002
        for vk in (VK_CONTROL, VK_MENU, VK_SPACE):
            ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        for vk in (VK_SPACE, VK_MENU, VK_CONTROL):
            ctypes.windll.user32.keybd_event(vk, 0, KEYUP, 0)
    elif sys.platform == "darwin":
        # Option+Space = Muse Mac app Quick chat. Needs Accessibility
        # permission for Terminal/Python in macOS Settings > Privacy.
        subprocess.run(
            ["osascript", "-e",
             'tell application "System Events" to key code 49 using option down'],
            check=False)
    else:
        webbrowser.open(MUSE_URL)


def _spotify_title_playing(title):
    """Spotify's window title is 'Artist - Song' while playing, and
    'Spotify Premium' / 'Spotify Free' / 'Spotify' when paused."""
    return bool(title) and " - " in title and not title.startswith("Spotify")


def detect_music_playing():
    """Best-effort, no extra dependencies. Windows: Spotify window title.
    Mac: Spotify/Music app player state. Anything else: False."""
    try:
        if sys.platform.startswith("win"):
            import ctypes
            from ctypes import wintypes
            titles = []
            callback_type = ctypes.WINFUNCTYPE(
                wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def collect(hwnd, _lparam):
                length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if length:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
                    titles.append(buf.value)
                return True

            ctypes.windll.user32.EnumWindows(callback_type(collect), 0)
            return any(_spotify_title_playing(t) for t in titles)
        if sys.platform == "darwin":
            out = subprocess.run(
                ["osascript", "-e",
                 'tell application "Spotify" to return player state as string'],
                capture_output=True, text=True, timeout=3)
            return out.stdout.strip() == "playing"
    except Exception:
        return False
    return False


def sleepiness(hour):
    """0 = awake ... 4 = deep night. Later = sleepier."""
    if hour == 23:
        return 1
    if hour == 0:
        return 2
    if hour == 1:
        return 3
    if 2 <= hour < 7:
        return 4
    return 0


class FrameAnimation:
    """Lazy-loaded PNG frame sequence for one state (idle/hover/click)."""

    def __init__(self, folder):
        folder = Path(folder)
        self.paths = sorted(folder.glob("*.webp")) or sorted(folder.glob("*.png"))
        self._cache = {}          # (index, px) -> pre-scaled QPixmap
        self._cache_px = None

    @property
    def available(self):
        return bool(self.paths)

    def clear_cache(self):
        self._cache.clear()
        self._cache_px = None

    def frame(self, index, size_px, dpr=1.0):
        """Frame pre-scaled to exactly the pixels on screen (size x DPR),
        cached — crisp on HiDPI/scaled displays, no per-frame rescaling."""
        px = max(1, int(round(size_px * dpr)))
        if px != self._cache_px:
            self.clear_cache()
            self._cache_px = px
        index %= len(self.paths)
        if index not in self._cache:
            pixmap = QPixmap(str(self.paths[index])).scaled(
                px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pixmap.setDevicePixelRatio(dpr)
            self._cache[index] = pixmap
        return self._cache[index]

    def __len__(self):
        return len(self.paths)


class DesktopAvatar(QWidget):
    def __init__(self):
        super().__init__()
        self.always_on_top = True
        self._press_pos = None
        self._drag_offset = None
        self._dragging = False
        self._pending_chat = QTimer(self, singleShot=True,
                                    timeout=self._open_chat_now)
        self._double_clicked_at = -10.0
        self.scale = 1.0
        self.steady = True      # no bobbing/tilting/shaking
        self._drag_target = None
        self._t = 0.0
        self._sparkles = []

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setMouseTracking(True)
        self.resize(WIDGET_W, WIDGET_H)
        self.setWindowTitle("Desktop Summer")

        # speech bubble (startup greeting)
        self.bubble = QLabel(self)
        self.bubble.setWordWrap(True)
        self.bubble.setAlignment(Qt.AlignCenter)
        self.bubble.setFont(QFont("Segoe UI", 10))
        self.bubble.setStyleSheet(
            "background:rgba(255,255,255,235);color:#222;"
            "border:2px solid #222;border-radius:14px;padding:6px 10px;")
        self.bubble.setGeometry(40, 4, WIDGET_W - 80, 52)
        self.bubble.hide()
        self._bubble_timer = QTimer(self, timeout=self.bubble.hide)

        # --- real frame animation states
        self.anims = {name: FrameAnimation(BASE_DIR / "animations" / name)
                      for name in ("idle", "hover", "click", "working", "magic")}
        # sleepy/dragging reuse idle/hover frames with different treatment
        self.anims["sleepy"] = self.anims["idle"]
        self.anims["dragging"] = self.anims["hover"]
        self.anims["music"] = self.anims["working"]  # headphones on!
        self._music_playing = False
        self._next_music_check = 0.0
        self._notes = []
        self._focus_phase = None     # None | "focus" | "break"
        self._focus_ends = 0.0
        self._last_sleep_nag = 0.0
        self.manual_state = None     # None = Auto; else forced state name
        self._working_until = 0.0
        self._last_cursor_pos = QCursor.pos()
        self._last_cursor_move = 0.0
        self._active_since = 0.0
        self._next_random = 55.0
        self._drag_tilt = 0.0
        self._last_drag_x = None
        self.has_frames = self.anims["idle"].available
        self.state = "idle"
        self.frame_index = 0
        self._idle_dir = 1
        self._last_hover = -10.0

        # --- fallback still/GIF avatar if animations/ is missing
        self.movie = self.pixmap = self.svg = None
        if not self.has_frames:
            gif, png, webp, svg = (BASE_DIR / n for n in
                                   ("avatar.gif", "avatar.png",
                                    "avatar.webp", "avatar.svg"))
            if gif.exists():
                self.movie = QMovie(str(gif))
                self.movie.frameChanged.connect(self.update)
                self.movie.start()
            elif png.exists() or webp.exists():
                raw = QPixmap(str(png if png.exists() else webp))
                if not raw.isNull():
                    self.pixmap = raw.scaledToHeight(260, Qt.SmoothTransformation)
            if self.pixmap is None and self.movie is None and svg.exists() and QSvgRenderer:
                renderer = QSvgRenderer(str(svg))
                if renderer.isValid():
                    self.svg = renderer

        self.timer_label = QLabel(self)
        self.timer_label.setAlignment(Qt.AlignCenter)
        self.timer_label.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self.timer_label.setStyleSheet(
            "background:rgba(34,34,34,200);color:white;"
            "border-radius:10px;padding:2px 10px;")
        self.timer_label.setGeometry(WIDGET_W // 2 - 55, WIDGET_H - 34, 110, 26)
        self.timer_label.hide()

        self._anim = QTimer(self, timeout=self._tick)
        self._anim.start(int(1000 / ANIM_FPS))

        self._move_bottom_right()
        hour = datetime.now().hour
        greeting = ("Morning Nathan! ☀️" if 7 <= hour < 12 else
                    "Hi Nathan! Click me to chat 🥁" if hour < 23 else
                    "Still up, Nathan? 🌙")
        self.say(greeting, 3500)
        if 7 <= hour < 10:
            self.play("hover")       # morning stretch

    # ------------------------------------------------------------------ setup
    @property
    def avatar_size(self):
        return int(AVATAR_HEIGHT * self.scale)

    def set_scale(self, scale):
        """Resize her (0.4x-1.5x), keeping her bottom-right corner anchored."""
        scale = max(0.4, min(1.5, scale))
        old_w, old_h = self.width(), self.height()
        self.scale = scale
        new_w, new_h = int(WIDGET_W * scale), int(WIDGET_H * scale)
        self.resize(new_w, new_h)
        self.move(self.x() + old_w - new_w, self.y() + old_h - new_h)
        self.bubble.setGeometry(int(40 * scale), 4,
                                new_w - int(80 * scale), 52)
        self.timer_label.setGeometry(new_w // 2 - 55, new_h - 34, 110, 26)
        for anim in self.anims.values():
            anim.clear_cache()
        self.update()

    def wheelEvent(self, event):
        # scroll up = bigger, scroll down = smaller
        step = 0.05 if event.angleDelta().y() > 0 else -0.05
        self.set_scale(self.scale + step)

    def _move_bottom_right(self):
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 16,
                  screen.bottom() - self.height() - 16)

    def say(self, text, ms=3000):
        self.bubble.setText(text)
        self.bubble.show()
        self.bubble.raise_()
        self._bubble_timer.start(ms)

    # -------------------------------------------------------------- animation
    def play(self, state, force=False):
        # manual State menu wins over automatic changes; direct interactions
        # (hover/click/double-click/drag) pass force=True and always play
        if self.manual_state and not force:
            return
        if self.anims[state].available:
            for name, anim in self.anims.items():
                if name not in (state, "idle", "sleepy"):
                    anim.clear_cache()
            self.state = state
            self.frame_index = 0
            self._idle_dir = 1

    def _tick(self):
        self._t += 1 / ANIM_FPS
        if self._dragging and self._drag_target is not None and self.steady:
            # glide instead of snapping to every mouse poll = no drag shake
            dx = self._drag_target.x() - self.x()
            dy = self._drag_target.y() - self.y()
            if abs(dx) + abs(dy) <= 2:
                self.move(self._drag_target)
            else:
                self.move(self.x() + round(dx * 0.45),
                          self.y() + round(dy * 0.45))
        self._update_situation()
        if self.state == "sleepy":
            slow = 2 + sleepiness(datetime.now().hour)  # later = slower
            if int(self._t * ANIM_FPS) % slow:
                self.update()   # slow motion, but Zzz still float
                return
        if self.steady and self.state in ("idle", "sleepy", "working", "music") \
                and int(self._t * ANIM_FPS) % 2:
            self.update()   # calm half-speed loop, no frantic shaking
            return
        if self.has_frames:
            anim = self.anims[self.state]
            if self.state in LOOPING_STATES:
                # ping-pong loop so the idle never jumps
                self.frame_index += self._idle_dir
                if self.frame_index >= len(anim) - 1 or self.frame_index <= 0:
                    self._idle_dir *= -1
                    self.frame_index = max(0, min(len(anim) - 1, self.frame_index))
            else:
                self.frame_index += 1
                if self.frame_index >= len(anim):   # reaction finished
                    self.state = self.manual_state or "idle"
                    self.frame_index = 0
                    self._idle_dir = 1
        for s in self._sparkles:
            s["x"] += s["vx"]; s["y"] += s["vy"]; s["vy"] -= 0.05; s["life"] -= 1 / ANIM_FPS
        self._sparkles = [s for s in self._sparkles if s["life"] > 0]
        self.update()

    def _update_situation(self):
        """Pick her state from the situation (Auto mode only)."""
        cursor = QCursor.pos()
        if cursor != self._last_cursor_pos:
            self._last_cursor_pos = cursor
            self._last_cursor_move = self._t
            if self.state == "sleepy" and not self.manual_state:
                self.play("hover")              # wake-up stretch
                self.say("Oh! You're back 👋", 2500)
        # music check (throttled; window enumeration isn't free)
        if self._t >= self._next_music_check:
            self._next_music_check = self._t + MUSIC_CHECK_SEC
            self._music_playing = detect_music_playing()
        self._update_focus_timer()
        if self.manual_state or self._dragging:
            return
        if self.state not in ("idle", "working", "sleepy", "music"):
            return                              # let reactions finish
        hour = datetime.now().hour
        night = sleepiness(hour) > 0
        away = self._t - self._last_cursor_move > SLEEPY_AFTER_SEC
        if self._focus_phase == "focus":
            if self.state != "working":
                self.play("working")
        elif self._music_playing and not away:
            if self.state != "music":
                self.play("music")
                self.say("Ooh, good song! 🥁🎵", 2500)
        elif away or night:
            if self.state != "sleepy":
                self.play("sleepy")
            if sleepiness(hour) >= 3 and self._t - self._last_sleep_nag > 900:
                self._last_sleep_nag = self._t
                self.say("Nathan... it's really late. Sleep soon? 🌙", 5000)
        elif self._t < self._working_until:
            if self.state != "working":
                self.play("working")
        elif self.state != "idle":
            self.play("idle")
        # random idle variety
        if self.state == "idle" and self._t > self._next_random:
            self._next_random = self._t + random.uniform(50, 90)
            self.play(random.choice(["hover", "magic"]))
            if random.random() < 0.4:
                self.say(random.choice(
                    ["You got this, Nathan! 🥁", "One more song? Or one more commit?",
                     "Drink some water, okay?", "I'm right here with you."]), 3000)
        # stretch break after long continuous activity
        if away:
            self._active_since = self._t
        elif self._t - self._active_since > BREAK_AFTER_SEC:
            self._active_since = self._t
            self.play("click", force=True)
            self.sparkle_burst(16)
            self.say("Stretch break, Nathan! Stand up a sec 🥁", 6000)

    def start_focus(self, minutes=FOCUS_MINUTES):
        self._focus_phase = "focus"
        self._focus_ends = self._t + minutes * 60
        self.play("working", force=True)
        self.say(f"Focus time! {minutes} min, we got this 🥁", 3500)

    def stop_focus(self):
        self._focus_phase = None
        self.timer_label.hide()
        self.play(self.manual_state or "idle", force=True)
        self.say("Focus timer stopped.", 2000)

    def _update_focus_timer(self):
        if not self._focus_phase:
            return
        remaining = self._focus_ends - self._t
        if remaining <= 0:
            if self._focus_phase == "focus":
                self._focus_phase = "break"
                self._focus_ends = self._t + BREAK_MINUTES * 60
                self.play("click", force=True)
                self.sparkle_burst(20)
                self.say(f"Done! {BREAK_MINUTES} min break — stretch, water! 🎉", 6000)
            else:
                self._focus_phase = None
                self.timer_label.hide()
                self.play("hover", force=True)
                self.say("Break over — back to it, Nathan! 🥁", 4000)
            return
        mins, secs = divmod(int(remaining), 60)
        icon = "🎯" if self._focus_phase == "focus" else "☕"
        self.timer_label.setText(f"{icon} {mins:02d}:{secs:02d}")
        self.timer_label.show()
        self.timer_label.raise_()

    def sparkle_burst(self, count=12):
        cx, cy = self.width() / 2, self.height() - self.avatar_size * 0.75
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(1.0, 2.6)
            self._sparkles.append({
                "x": cx + random.uniform(-40, 40), "y": cy + random.uniform(-35, 35),
                "vx": math.cos(angle) * speed, "vy": math.sin(angle) * speed - 1.0,
                "life": random.uniform(0.45, 0.8)})

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        ground_y = self.height() - 6

        if self.has_frames:
            frame = self.anims[self.state].frame(
                self.frame_index, self.avatar_size, self.devicePixelRatioF())
            painter.save()
            if self.state == "dragging" and not self.steady:
                painter.translate(self.width() / 2, ground_y)
                painter.rotate(self._drag_tilt)
                painter.translate(-self.width() / 2, -ground_y)
            if self.state == "music" and not self.steady:
                painter.translate(0, abs(math.sin(self._t * 6)) * -7)  # beat bob
            if self.state == "sleepy":
                painter.setOpacity(0.85 - 0.1 * sleepiness(datetime.now().hour))
            dpr = frame.devicePixelRatio()
            painter.drawPixmap(int((self.width() - frame.width() / dpr) / 2),
                               int(ground_y - frame.height() / dpr), frame)
            painter.restore()
            if self.state == "music":
                painter.setFont(QFont("Segoe UI", 18, QFont.Bold))
                for i in range(3):
                    phase = (self._t * 0.6 + i / 3) % 1.0
                    painter.setPen(QColor(230, 90, 140, int(230 * (1 - phase))))
                    painter.drawText(
                        int(self.width() / 2 + (60 if i % 2 else -85)
                            + math.sin(phase * 6) * 8),
                        int(ground_y - self.avatar_size + 90 - phase * 80),
                        "♪" if i % 2 else "♫")
            if self.state == "sleepy":
                painter.setFont(QFont("Segoe UI", 16, QFont.Bold))
                for i in range(2 + sleepiness(datetime.now().hour)):
                    phase = (self._t * 0.5 + i / 3) % 1.0
                    painter.setPen(QColor(120, 130, 200, int(220 * (1 - phase))))
                    painter.drawText(int(self.width() / 2 + 55 + phase * 25),
                                     int(ground_y - self.avatar_size + 60 - phase * 55),
                                     "Z")
        else:
            bob = 0 if self.steady else math.sin(self._t * 2.2) * 4
            breathe = 1.0 if self.steady else 1.0 + math.sin(self._t * 1.6) * 0.015
            painter.save()
            painter.translate(self.width() / 2, ground_y + bob)
            painter.scale(breathe, breathe)
            painter.rotate(0 if self.steady else math.sin(self._t * 1.4) * 1.2)
            if self.movie is not None:
                frame = self.movie.currentPixmap()
                if not frame.isNull():
                    frame = frame.scaledToHeight(260, Qt.SmoothTransformation)
                    painter.drawPixmap(-frame.width() // 2, -frame.height(), frame)
            elif self.pixmap is not None:
                painter.drawPixmap(-self.pixmap.width() // 2,
                                   -self.pixmap.height(), self.pixmap)
            elif self.svg is not None:
                size = self.svg.defaultSize()
                w = 260 * size.width() / max(size.height(), 1)
                self.svg.render(painter, QRectF(-w / 2, -260, w, 260))
            else:
                painter.translate(-self.width() / 2, -(ground_y + bob))
                self._draw_placeholder(painter, ground_y + bob)
            painter.restore()

        for s in self._sparkles:
            alpha = max(0, min(255, int(255 * s["life"] / 0.8)))
            painter.setPen(QPen(QColor(255, 190, 60, alpha), 2))
            r = 5
            painter.drawLine(int(s["x"] - r), int(s["y"]), int(s["x"] + r), int(s["y"]))
            painter.drawLine(int(s["x"]), int(s["y"] - r), int(s["x"]), int(s["y"] + r))

    def _draw_placeholder(self, painter, ground_y):
        """Built-in Nijika-style placeholder if no avatar files exist at all."""
        cx = self.width() / 2
        blink = (self._t % 3.6) > 3.45
        hair, skin, red, navy = (QColor("#f7c948"), QColor("#ffe3c2"),
                                 QColor("#e63950"), QColor("#2b3a67"))
        painter.setPen(QPen(QColor("#333"), 2))
        painter.setBrush(QBrush(hair))
        painter.drawEllipse(int(cx + 38), int(ground_y - 235), 34, 150)
        painter.drawEllipse(int(cx - 52), int(ground_y - 258), 104, 110)
        painter.setBrush(QBrush(skin))
        painter.drawEllipse(int(cx - 38), int(ground_y - 238), 76, 80)
        painter.setBrush(QBrush(hair))
        painter.drawChord(int(cx - 40), int(ground_y - 248), 80, 55, 0, 180 * 16)
        painter.setBrush(QBrush(red))
        painter.drawEllipse(int(cx - 34), int(ground_y - 172), 30, 20)
        painter.drawEllipse(int(cx + 4), int(ground_y - 172), 30, 20)
        painter.drawEllipse(int(cx - 8), int(ground_y - 168), 16, 16)
        painter.setBrush(QBrush(QColor("#3a3f4a")))
        painter.drawRoundedRect(int(cx - 36), int(ground_y - 152), 72, 74, 12, 12)
        painter.setBrush(QBrush(navy))
        painter.drawPolygon(
            QPoint(int(cx - 34), int(ground_y - 82)),
            QPoint(int(cx + 34), int(ground_y - 82)),
            QPoint(int(cx + 48), int(ground_y - 34)),
            QPoint(int(cx - 48), int(ground_y - 34)))
        painter.setBrush(QBrush(QColor("#8a3b12")))
        if blink:
            painter.drawLine(int(cx - 24), int(ground_y - 196), int(cx - 10), int(ground_y - 196))
            painter.drawLine(int(cx + 10), int(ground_y - 196), int(cx + 24), int(ground_y - 196))
        else:
            painter.drawEllipse(int(cx - 24), int(ground_y - 206), 13, 18)
            painter.drawEllipse(int(cx + 11), int(ground_y - 206), 13, 18)
        painter.setBrush(Qt.NoBrush)
        painter.drawArc(int(cx - 9), int(ground_y - 188), 18, 14, 200 * 16, 140 * 16)

    # ------------------------------------------------------------ interaction
    def enterEvent(self, event):
        if self.state == "idle" and self._t - self._last_hover > 6.0:
            self._last_hover = self._t
            self.play("hover", force=True)  # stretch / wake-up animation
            self.sparkle_burst(8)
        super().enterEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.globalPos()
            self._drag_offset = event.globalPos() - self.frameGeometry().topLeft()
            self._dragging = False

    def mouseMoveEvent(self, event):
        if self._press_pos is None or not (event.buttons() & Qt.LeftButton):
            return
        moved = math.hypot(event.globalX() - self._press_pos.x(),
                           event.globalY() - self._press_pos.y())
        if moved >= CLICK_MAX_MOVE_PX:
            self._dragging = True
        if self._dragging:
            self._drag_target = event.globalPos() - self._drag_offset
            if not self.steady:
                self.move(self._drag_target)
            if self.state != "dragging":
                self.play("dragging", force=True)
            if self._last_drag_x is not None and not self.steady:
                velocity = event.globalX() - self._last_drag_x
                target_tilt = max(-14.0, min(14.0, velocity * 0.7))
                self._drag_tilt += (target_tilt - self._drag_tilt) * 0.3
            self._last_drag_x = event.globalX()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self._press_pos is None:
            return
        moved = math.hypot(event.globalX() - self._press_pos.x(),
                           event.globalY() - self._press_pos.y())
        was_dragging = self._dragging
        self._press_pos = None
        self._drag_offset = None
        self._dragging = False
        self._drag_tilt = 0.0
        self._last_drag_x = None
        if was_dragging:
            self.play(self.manual_state or "idle", force=True)
        # ONLY a true click (< 5 px press->release) opens the Muse chat,
        # and not the release that ends a double-click.
        if moved < CLICK_MAX_MOVE_PX and self._t - self._double_clicked_at > 0.5:
            self.play("click", force=True)  # celebration animation
            self.sparkle_burst(16)
            # wait a beat: a double-click means magic, not chat
            self._pending_chat.start(280)

    def _open_chat_now(self):
        open_muse_chat()                # <-- opens THIS chat (Quick chat)
        self._working_until = self._t + WORKING_AFTER_CHAT_SEC

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pending_chat.stop()   # double-click = magic, not chat
            self._double_clicked_at = self._t
            self.play("magic", force=True)
            self.sparkle_burst(14)

    def set_steady(self, checked):
        self.steady = checked
        self._drag_tilt = 0.0
        self.say("Steady mode — no shaking 🥁" if checked
                 else "Bouncy mode back on!", 2000)
        self.update()

    def set_manual_state(self, state):
        self.manual_state = state
        if state:
            self.play(state, force=True)
            self.say(f"Okay, {state} mode!", 2000)
        else:
            self.play("idle", force=True)
            self.say("Auto mode — I'll react to things myself 🥁", 2500)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        chat = QAction("Open Muse Chat", self)
        chat.triggered.connect(open_muse_chat)
        menu.addAction(chat)
        web = QAction("Open muse.ai in Browser", self)
        web.triggered.connect(lambda: webbrowser.open(MUSE_URL))
        menu.addAction(web)

        state_menu = menu.addMenu("State")
        for label, value in (("Auto (react to situations)", None),
                             ("Idle", "idle"), ("Working 💻", "working"),
                             ("Magic ✨", "magic"), ("Music 🎵", "music"),
                             ("Sleepy 🌙", "sleepy")):
            action = QAction(label, self, checkable=True)
            action.setChecked(self.manual_state == value)
            action.triggered.connect(
                lambda _checked=False, v=value: self.set_manual_state(v))
            state_menu.addAction(action)

        steady = QAction("Steady (no shake)", self, checkable=True)
        steady.setChecked(self.steady)
        steady.triggered.connect(self.set_steady)
        menu.addAction(steady)

        size_menu = menu.addMenu("Size")
        for label, value in (("Tiny (50%)", 0.5), ("Small (75%)", 0.75),
                             ("Normal (100%)", 1.0), ("Big (125%)", 1.25)):
            action = QAction(label, self, checkable=True)
            action.setChecked(abs(self.scale - value) < 0.01)
            action.triggered.connect(
                lambda _checked=False, v=value: self.set_scale(v))
            size_menu.addAction(action)

        focus_menu = menu.addMenu("Focus Timer")
        if self._focus_phase:
            stop = QAction("Stop Timer", self)
            stop.triggered.connect(self.stop_focus)
            focus_menu.addAction(stop)
        else:
            start = QAction(f"Start {FOCUS_MINUTES} min Focus", self)
            start.triggered.connect(lambda: self.start_focus())
            focus_menu.addAction(start)

        top = QAction("Always on Top", self, checkable=True)
        top.setChecked(self.always_on_top)
        top.triggered.connect(self.toggle_always_on_top)
        menu.addAction(top)

        menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(quit_action)
        menu.exec_(event.globalPos())

    def toggle_always_on_top(self, checked):
        self.always_on_top = checked
        pos = self.pos()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
        self.show()
        self.move(pos)


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    avatar = DesktopAvatar()
    avatar.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
