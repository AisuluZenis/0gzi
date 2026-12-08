"""
Главное меню для хоррор-игры на pygame.
Стиль: мрачная «сказочная» заставка — качающийся фон, пепел, виньетка,
мерцание, плёночное зерно, дрожащие буквы и глаз, который следит за выбором.

Свои файлы клади в папку assets/ (см. README.md):
    assets/background.png  (или .jpg)  — задняя обложка
    assets/music.ogg       (или .mp3 / .wav) — музыка меню
    assets/click.wav       (необязательно) — звук выбора пункта
    assets/font.ttf        (необязательно) — свой шрифт
"""

import json
import math
import os
import random
import sys

import pygame

import story_engine

# ============================================================
#  НАСТРОЙКИ — меняй здесь
# ============================================================
GAME_TITLE = "Сонная Лощина"          # название игры на заставке
SUBTITLE = "...она снова слышит шёпот за стеной"
WIDTH, HEIGHT = 1280, 720             # внутреннее разрешение
FPS = 60

BG_DARKEN = 90          # насколько затемнить твою картинку (0..255)
BG_SWAY = 14            # насколько сильно качается фон (пиксели)
ASH_COUNT = 70          # сколько частиц пепла
SCARE_EVERY = (18, 35)  # раз в сколько секунд бывает «вспышка» (от, до)

# Цвета: кость, запёкшаяся кровь, серость
COL_BONE = (214, 200, 176)
COL_BLOOD = (150, 14, 22)
COL_DIM = (95, 88, 80)
COL_SHADOW = (10, 4, 6)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE_DIR, "assets")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
SAVE_FILE = os.path.join(BASE_DIR, "save.json")   # если есть — «Продолжить» активно


# ============================================================
#  Вспомогательные функции
# ============================================================
def find_asset(name, exts):
    for ext in exts:
        path = os.path.join(ASSETS, name + ext)
        if os.path.exists(path):
            return path
    return None


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_col(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


def load_settings():
    data = {"music": 0.7, "sfx": 0.7, "fullscreen": False}
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass
    return data


def save_settings(data):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def get_font(size):
    custom = find_asset("font", [".ttf", ".otf"])
    if custom:
        return pygame.font.Font(custom, size)
    # шрифты с кириллицей, которые обычно есть в Windows / macOS / Linux
    return pygame.font.SysFont("georgia,palatinolinotype,bookantiqua,timesnewroman,"
                               "dejavuserif,liberationserif,serif", size)


# ============================================================
#  Фон
# ============================================================
def cover_scale(img, w, h):
    """Растянуть картинку так, чтобы она закрыла экран без искажений."""
    iw, ih = img.get_size()
    k = max(w / iw, h / ih)
    return pygame.transform.smoothscale(img, (int(iw * k) + 1, int(ih * k) + 1))


def draw_branch(surf, x, y, angle, length, width, depth, rng):
    if depth == 0 or length < 4:
        return
    x2 = x + math.cos(angle) * length
    y2 = y - math.sin(angle) * length
    pygame.draw.line(surf, (8, 6, 8), (x, y), (x2, y2), max(1, int(width)))
    for _ in range(rng.randint(2, 3)):
        draw_branch(surf, x2, y2, angle + rng.uniform(-0.7, 0.7),
                    length * rng.uniform(0.6, 0.78), width * 0.68, depth - 1, rng)


def make_fallback_background(w, h):
    """Если картинки нет — рисуем свой мрачный пейзаж: луна, туман, мёртвые деревья."""
    rng = random.Random(13)
    surf = pygame.Surface((w, h))
    for y in range(h):                       # градиент неба
        t = y / h
        pygame.draw.line(surf, lerp_col((38, 22, 34), (12, 8, 12), t), (0, y), (w, y))

    moon = pygame.Surface((w, h), pygame.SRCALPHA)   # луна с ореолом
    mx, my = int(w * 0.72), int(h * 0.26)
    for r in range(160, 60, -4):
        a = int(18 * (1 - (r - 60) / 100))
        pygame.draw.circle(moon, (200, 170, 150, a), (mx, my), r)
    pygame.draw.circle(moon, (222, 205, 180, 255), (mx, my), 62)
    pygame.draw.circle(moon, (190, 170, 150, 255), (mx - 18, my - 10), 10)
    pygame.draw.circle(moon, (195, 175, 155, 255), (mx + 20, my + 18), 7)
    surf.blit(moon, (0, 0))

    for layer, (shade, base_y) in enumerate([((26, 16, 22), 0.78), ((14, 9, 12), 0.86)]):
        pts = [(0, h)]                        # холмы
        for x in range(0, w + 40, 40):
            pts.append((x, h * base_y + math.sin(x * 0.006 + layer * 2) * 30
                        + rng.uniform(-6, 6)))
        pts.append((w, h))
        pygame.draw.polygon(surf, shade, pts)

    for x in [90, 260, 1010, 1180]:          # деревья
        base = h * 0.9
        draw_branch(surf, x, base, math.pi / 2 + rng.uniform(-0.1, 0.1),
                    h * 0.2, 14, 7, rng)

    # силуэт дома с одним горящим окном
    hx, hy = int(w * 0.5), int(h * 0.8)
    pygame.draw.polygon(surf, (6, 4, 6), [(hx - 90, hy), (hx - 90, hy - 110), (hx, hy - 180),
                                          (hx + 90, hy - 110), (hx + 90, hy)])
    pygame.draw.rect(surf, (6, 4, 6), (hx + 40, hy - 200, 22, 60))
    pygame.draw.rect(surf, (150, 40, 30), (hx - 20, hy - 120, 26, 34))
    pygame.draw.rect(surf, (6, 4, 6), (hx - 8, hy - 120, 3, 34))
    pygame.draw.rect(surf, (6, 4, 6), (hx - 20, hy - 104, 26, 3))
    return surf


def make_vignette(w, h):
    small = pygame.Surface((160, 90), pygame.SRCALPHA)
    small.fill((0, 0, 0, 235))
    steps = 40
    for i in range(steps):
        t = i / steps
        rw, rh = int(lerp(230, 70, t)), int(lerp(150, 40, t))
        a = int(lerp(235, 0, t ** 0.7))
        rect = pygame.Rect(0, 0, rw, rh)
        rect.center = (80, 45)
        pygame.draw.ellipse(small, (0, 0, 0, a), rect)
    return pygame.transform.smoothscale(small, (w, h))


def make_grain_frames(w, h, count=4):
    frames = []
    for _ in range(count):
        s = pygame.Surface((w // 2, h // 2), pygame.SRCALPHA)
        for _ in range(2600):
            v = random.randint(120, 255)
            s.set_at((random.randrange(w // 2), random.randrange(h // 2)),
                     (v, v, v, random.randint(10, 35)))
        frames.append(pygame.transform.scale(s, (w, h)))
    return frames


# ============================================================
#  Пепел
# ============================================================
class Ash:
    def __init__(self, first=False):
        self.reset(first)

    def reset(self, first=False):
        self.x = random.uniform(0, WIDTH)
        self.y = random.uniform(0, HEIGHT) if first else HEIGHT + 10
        self.speed = random.uniform(8, 30)
        self.size = random.choice([1, 1, 2, 2, 3])
        self.phase = random.uniform(0, math.tau)
        self.shade = random.randint(90, 190)

    def update(self, dt, t):
        self.y -= self.speed * dt
        self.x += math.sin(t * 0.8 + self.phase) * 12 * dt
        if self.y < -10:
            self.reset()

    def draw(self, surf):
        c = (self.shade, int(self.shade * 0.85), int(self.shade * 0.8))
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), self.size)


# ============================================================
#  Пункт меню
# ============================================================
class MenuItem:
    def __init__(self, text_fn, action, enabled=True):
        self.text_fn = text_fn if callable(text_fn) else (lambda s=text_fn: s)
        self.action = action
        self.enabled = enabled
        self.hover = 0.0          # 0..1 анимация наведения
        self.rect = pygame.Rect(0, 0, 0, 0)

    @property
    def text(self):
        return self.text_fn()


# ============================================================
#  Игра / меню
# ============================================================
class HorrorMenu:
    def __init__(self):
        pygame.init()
        self.settings = load_settings()
        flags = pygame.SCALED | pygame.RESIZABLE
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
        pygame.display.set_caption(GAME_TITLE)
        if self.settings["fullscreen"]:
            pygame.display.toggle_fullscreen()
        self.clock = pygame.time.Clock()

        # --- звук ---
        self.audio = True
        try:
            pygame.mixer.init()
        except pygame.error:
            self.audio = False
        self.click = None
        self.player = None
        self.music_k = 1.0
        self.music_path = None
        music = find_asset("music", [".ogg", ".mp3", ".wav"])
        if self.audio:
            if music:
                pygame.mixer.music.load(music)
                pygame.mixer.music.set_volume(self.settings["music"])
                pygame.mixer.music.play(-1, fade_ms=4000)
                self.music_path = music
            click = find_asset("click", [".wav", ".ogg", ".mp3"])
            if click:
                self.click = pygame.mixer.Sound(click)

        # --- фон ---
        bg_path = find_asset("background", [".png", ".jpg", ".jpeg", ".webp", ".bmp"])
        if bg_path:
            raw = pygame.image.load(bg_path).convert()
        else:
            raw = make_fallback_background(WIDTH, HEIGHT)
        self.bg = cover_scale(raw, WIDTH + BG_SWAY * 2, HEIGHT + BG_SWAY * 2)
        dark = pygame.Surface(self.bg.get_size())
        dark.fill((20, 0, 8))
        dark.set_alpha(BG_DARKEN)
        self.bg.blit(dark, (0, 0))

        self.vignette = make_vignette(WIDTH, HEIGHT)
        self.grain = make_grain_frames(WIDTH, HEIGHT)
        self.ash = [Ash(first=True) for _ in range(ASH_COUNT)]
        self.overlay = pygame.Surface((WIDTH, HEIGHT))

        # --- шрифты ---
        self.f_title = get_font(86)
        self.f_sub = get_font(24)
        self.f_item = get_font(40)
        self.f_small = get_font(18)
        self.title_chars = [self.f_title.render(ch, True, COL_BONE) for ch in GAME_TITLE]
        self.title_ghost = [self.f_title.render(ch, True, COL_BLOOD) for ch in GAME_TITLE]

        # --- состояние ---
        self.t = 0.0
        self.state = "menu"
        self.selected = 0
        self.fade = 255.0           # начинаем с чёрного экрана
        self.fade_to = 0.0
        self.after_fade = None
        self.shake = 0.0
        self.flash = 0.0
        self.next_scare = random.uniform(*SCARE_EVERY)
        self.blink = 0.0
        self.next_blink = random.uniform(2, 5)
        self.running = True

        self.menus = {
            "menu": [
                MenuItem("Новая игра", self.new_game),
                MenuItem("Продолжить", self.continue_game, enabled=os.path.exists(SAVE_FILE)),
                MenuItem("Настройки", lambda: self.go("settings")),
                MenuItem("Выход", self.quit_game),
            ],
            "settings": [
                MenuItem(lambda: f"Музыка: {round(self.settings['music'] * 100)}%",
                         lambda d=1: self.change_volume("music", d)),
                MenuItem(lambda: f"Звуки: {round(self.settings['sfx'] * 100)}%",
                         lambda d=1: self.change_volume("sfx", d)),
                MenuItem(lambda: "Полный экран: " + ("да" if self.settings["fullscreen"] else "нет"),
                         lambda d=1: self.toggle_fullscreen()),
                MenuItem("Назад", lambda: self.go("menu")),
            ],
        }

    # ---------------- действия ----------------
    def items(self):
        return self.menus.get(self.state, [])

    def fade_out_then(self, callback):
        self.fade_to = 255.0
        self.after_fade = callback

    def go(self, state):
        self.state = state
        self.selected = 0
        while self.items() and not self.items()[self.selected].enabled:
            self.selected += 1

    def new_game(self, load=False):
        if not load:
            try:
                os.remove(SAVE_FILE)
            except OSError:
                pass
        self.fade_out_then(lambda: self.start_story(load))

    def continue_game(self):
        self.new_game(load=True)

    def start_story(self, load):
        self.player = story_engine.StoryPlayer((WIDTH, HEIGHT), ASSETS, SAVE_FILE,
                                               get_font, self.draw_fx, load=load)
        self.go("game")
        self.switch_music("game_music")

    def back_to_menu(self):
        self.player = None
        self.menus["menu"][1].enabled = os.path.exists(SAVE_FILE)
        self.go("menu")
        self.fade = 255
        self.switch_music("music")

    def switch_music(self, name):
        """В сюжете играет assets/game_music.*, а если его нет — музыка меню тише."""
        if not self.audio:
            return
        path = find_asset(name, [".ogg", ".mp3", ".wav"])
        self.music_k = 1.0
        if name == "game_music" and not path:
            self.music_k = 0.45
        elif path and path != self.music_path:
            try:
                pygame.mixer.music.load(path)
                pygame.mixer.music.play(-1, fade_ms=3000)
                self.music_path = path
            except pygame.error:
                pass
        pygame.mixer.music.set_volume(self.settings["music"] * self.music_k)

    def draw_fx(self, surf):
        surf.blit(self.vignette, (0, 0))
        surf.blit(self.grain[int(self.t * 24) % len(self.grain)], (0, 0))

    def quit_game(self):
        if self.audio:
            pygame.mixer.music.fadeout(1200)
        self.fade_out_then(self.stop)

    def stop(self):
        self.running = False

    def change_volume(self, key, direction):
        v = round(self.settings[key] + 0.1 * direction, 1)
        if v > 1.0:
            v = 0.0 if direction > 0 else 1.0
        self.settings[key] = max(0.0, min(1.0, v))
        if key == "music" and self.audio:
            pygame.mixer.music.set_volume(self.settings["music"] * self.music_k)
        save_settings(self.settings)

    def toggle_fullscreen(self):
        pygame.display.toggle_fullscreen()
        self.settings["fullscreen"] = not self.settings["fullscreen"]
        save_settings(self.settings)

    def play_click(self):
        if self.click:
            self.click.set_volume(self.settings["sfx"])
            self.click.play()

    def activate(self, item, direction=1):
        if not item.enabled or self.fade_to > 0:
            return
        self.play_click()
        self.shake = 0.25
        if self.state == "settings" and item is not self.items()[-1]:
            item.action(direction)
        else:
            item.action()

    def move_selection(self, step):
        items = self.items()
        for _ in range(len(items)):
            self.selected = (self.selected + step) % len(items)
            if items[self.selected].enabled:
                break

    # ---------------- события ----------------
    def handle_event(self, e):
        if e.type == pygame.QUIT:
            self.running = False
        elif (self.state == "game" and self.player and self.fade_to == 0
              and e.type in (pygame.KEYDOWN, pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN)
              and not (e.type == pygame.KEYDOWN and e.key == pygame.K_F11)):
            if self.player.handle_event(e) == "menu":
                self.back_to_menu()
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_F11:
                self.toggle_fullscreen()
            elif self.state == "game":
                pass
            elif e.key in (pygame.K_UP, pygame.K_w):
                self.move_selection(-1)
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self.move_selection(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.activate(self.items()[self.selected])
            elif self.state == "settings" and e.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                d = -1 if e.key in (pygame.K_LEFT, pygame.K_a) else 1
                item = self.items()[self.selected]
                if item is not self.items()[-1]:
                    self.activate(item, d)
            elif e.key == pygame.K_ESCAPE:
                if self.state == "settings":
                    self.go("menu")
                else:
                    self.quit_game()
        elif e.type == pygame.MOUSEMOTION:
            for i, it in enumerate(self.items()):
                if it.enabled and it.rect.collidepoint(e.pos):
                    self.selected = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
            for i, it in enumerate(self.items()):
                if it.rect.collidepoint(e.pos):
                    self.selected = i
                    self.activate(it, 1 if e.button == 1 else -1)

    # ---------------- логика ----------------
    def update(self, dt):
        self.t += dt
        if self.state == "game" and self.player and self.fade < 40:
            self.player.update(dt)   # ждём, пока экран проявится из черноты
        for a in self.ash:
            a.update(dt, self.t)
        for i, it in enumerate(self.items()):
            target = 1.0 if i == self.selected and it.enabled else 0.0
            it.hover = lerp(it.hover, target, min(1, dt * 10))

        # затемнение/проявление
        speed = 220 * dt
        if self.fade < self.fade_to:
            self.fade = min(self.fade_to, self.fade + speed)
            if self.fade >= 255 and self.after_fade:
                cb, self.after_fade = self.after_fade, None
                cb()
                self.fade_to = 0.0
        elif self.fade > self.fade_to:
            self.fade = max(self.fade_to, self.fade - speed * 0.6)

        # редкий «испуг»: вспышка и дрожь
        self.next_scare -= dt
        if self.next_scare <= 0:
            self.flash, self.shake = 1.0, 0.45
            self.next_scare = random.uniform(*SCARE_EVERY)
        self.flash = max(0.0, self.flash - dt * 3)
        self.shake = max(0.0, self.shake - dt)

        # моргание глаза
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blink = 1.0
            self.next_blink = random.uniform(2.5, 6)
        self.blink = max(0.0, self.blink - dt * 6)

    # ---------------- отрисовка ----------------
    def draw_title(self, surf, ox, oy):
        total_w = sum(c.get_width() for c in self.title_chars)
        x = WIDTH // 2 - total_w // 2 + ox
        y0 = 110 + oy
        glitch = random.random() < 0.03
        for i, (ch, ghost) in enumerate(zip(self.title_chars, self.title_ghost)):
            dy = math.sin(self.t * 1.6 + i * 0.7) * 4
            rot = math.sin(self.t * 1.1 + i * 1.3) * 3
            g = pygame.transform.rotate(ghost, rot)
            c = pygame.transform.rotate(ch, rot)
            gx = 3 + (random.randint(-6, 6) if glitch else 0)
            surf.blit(g, (x + gx, y0 + dy + 3))
            surf.blit(c, (x, y0 + dy))
            x += ch.get_width()

        sub = self.f_sub.render(SUBTITLE, True, COL_DIM)
        sub.set_alpha(int(150 + 60 * math.sin(self.t * 0.9)))
        surf.blit(sub, (WIDTH // 2 - sub.get_width() // 2 + ox, y0 + 112))

    def draw_eye(self, surf, cx, cy):
        """Глаз рядом с выбранным пунктом. Зрачок смотрит на мышь, иногда моргает."""
        open_k = 1 - math.sin(self.blink * math.pi)
        w, h = 34, max(2, int(18 * open_k))
        rect = pygame.Rect(0, 0, w, h)
        rect.center = (cx, cy)
        pygame.draw.ellipse(surf, (205, 190, 165), rect)
        if h > 6:
            mx, my = pygame.mouse.get_pos()
            ang = math.atan2(my - cy, mx - cx)
            px, py = cx + math.cos(ang) * 5, cy + math.sin(ang) * 2.5
            pygame.draw.circle(surf, COL_BLOOD, (int(px), int(py)), 7)
            pygame.draw.circle(surf, (5, 0, 2), (int(px), int(py)), 3)
        pygame.draw.ellipse(surf, (25, 10, 12), rect, 2)
        for k in (-1, 0, 1):                   # ресницы
            sx = cx + k * 9
            pygame.draw.line(surf, (25, 10, 12), (sx, cy - h // 2), (sx + k * 3, cy - h // 2 - 7), 2)

    def draw_items(self, surf, ox, oy):
        items = self.items()
        start_y = 380 if self.state == "menu" else 330
        for i, it in enumerate(items):
            h = it.hover
            if not it.enabled:
                col = (60, 55, 52)
            else:
                col = lerp_col(COL_BONE, COL_BLOOD, h)
                # пункты слегка «дышат», выбранный дрожит
                col = lerp_col(col, COL_DIM, 0.15 + 0.15 * math.sin(self.t * 2 + i))
            label = self.f_item.render(it.text, True, col)
            shadow = self.f_item.render(it.text, True, COL_SHADOW)
            jitter_x = random.uniform(-1.5, 1.5) * h
            jitter_y = random.uniform(-1, 1) * h
            x = WIDTH // 2 - label.get_width() // 2 + ox + jitter_x + h * 14
            y = start_y + i * 62 + oy + jitter_y
            surf.blit(shadow, (x + 3, y + 3))
            surf.blit(label, (x, y))
            it.rect = pygame.Rect(WIDTH // 2 - 220, start_y + i * 62, 440, 52)
            if h > 0.3:
                self.draw_eye(surf, int(x - 40), int(y + label.get_height() / 2))
                # капля «крови» под выбранным пунктом
                line_w = int(label.get_width() * h)
                pygame.draw.line(surf, COL_BLOOD, (x, y + 48), (x + line_w, y + 48), 2)
                drip = int((math.sin(self.t * 1.5) * 0.5 + 0.5) * 10 * h)
                pygame.draw.line(surf, COL_BLOOD, (x + line_w * 0.7, y + 48),
                                 (x + line_w * 0.7, y + 48 + drip), 2)

        if self.state == "settings":
            hint = "← → или правая кнопка мыши — уменьшить, F11 — полный экран"
        else:
            hint = "↑ ↓ / мышь — выбор,  Enter — подтвердить,  F11 — полный экран"
        tip = self.f_small.render(hint, True, COL_DIM)
        surf.blit(tip, (WIDTH // 2 - tip.get_width() // 2, HEIGHT - 40))

    def draw(self):
        s = self.screen
        ox = oy = 0
        if self.shake > 0:
            k = self.shake * 14
            ox, oy = int(random.uniform(-k, k)), int(random.uniform(-k, k))

        if self.state == "game" and self.player:
            self.player.draw(s)
        else:
            # фон медленно качается, как подвешенная картина
            bx = -BG_SWAY + math.sin(self.t * 0.25) * BG_SWAY + ox
            by = -BG_SWAY + math.cos(self.t * 0.18) * BG_SWAY * 0.6 + oy
            s.blit(self.bg, (bx, by))

            for a in self.ash:
                a.draw(s)

            # мерцание, как у старой лампы
            flicker = 0
            if random.random() < 0.06:
                flicker = random.randint(30, 90)
            flicker += int(18 + 14 * math.sin(self.t * 3.1) * math.sin(self.t * 1.7))
            self.overlay.fill((0, 0, 0))
            self.overlay.set_alpha(max(0, flicker))
            s.blit(self.overlay, (0, 0))

            # виньетка «дышит»
            s.blit(self.vignette, (0, 0))

            self.draw_title(s, ox, oy)
            self.draw_items(s, ox, oy)

            # красная вспышка испуга
            if self.flash > 0:
                self.overlay.fill((120, 0, 10))
                self.overlay.set_alpha(int(110 * self.flash))
                s.blit(self.overlay, (0, 0))

            s.blit(self.grain[int(self.t * 24) % len(self.grain)], (0, 0))

        if self.fade > 0:
            self.overlay.fill((0, 0, 0))
            self.overlay.set_alpha(int(self.fade))
            s.blit(self.overlay, (0, 0))

        pygame.display.flip()

    def run(self):
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000, 0.05)
            for e in pygame.event.get():
                self.handle_event(e)
            self.update(dt)
            self.draw()
        save_settings(self.settings)
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    HorrorMenu().run()
