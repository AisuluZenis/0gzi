"""
Движок сюжетных сцен: показывает реплики, выборы, фон, портреты,
меняет переменные и сохраняет прогресс. Сам текст — в story.py.

Свои картинки (необязательно):
    assets/scenes/<фон>.png      — фоны сцен: ward, common, canteen, busstop, station, cafe
    assets/characters/<кто>.png  — портреты: coraline, claire, moreau, luc, jacob, clerk
"""

import copy
import json
import os

import pygame

import story

TYPE_SPEED = 45            # букв в секунду
BOX_H = 210
MARGIN = 40


def check_cond(cond, vars):
    """Условие вида "trust_claire >= 1 and found_photo == true"."""
    if not cond:
        return True
    for part in cond.split(" and "):
        name, op, raw = part.split(maxsplit=2)
        low = raw.lower()
        if low in ("true", "false"):
            value = low == "true"
        else:
            try:
                value = int(raw)
            except ValueError:
                value = raw
        cur = vars.get(name)
        ok = {
            "==": lambda: cur == value, "!=": lambda: cur != value,
            ">=": lambda: cur >= value, "<=": lambda: cur <= value,
            ">": lambda: cur > value, "<": lambda: cur < value,
        }[op]()
        if not ok:
            return False
    return True


def wrap(text, font, width):
    lines, line = [], ""
    for word in text.split(" "):
        test = (line + " " + word).strip()
        if font.size(test)[0] <= width:
            line = test
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


def find_image(folder, name):
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        p = os.path.join(folder, name + ext)
        if os.path.exists(p):
            return p
    return None


class StoryPlayer:
    def __init__(self, size, assets_dir, save_file, make_font, overlay_fx, load=False):
        self.w, self.h = size
        self.assets = assets_dir
        self.save_file = save_file
        self.fx = overlay_fx            # функция, рисующая виньетку и зерно поверх
        self.f_text = make_font(28)
        self.f_italic = make_font(28)
        self.f_italic.set_italic(True)
        self.f_name = make_font(26)
        self.f_choice = make_font(27)
        self.f_title = make_font(54)
        self.f_small = make_font(18)
        self.bg_cache, self.portrait_cache = {}, {}
        self.dim = pygame.Surface((self.w, self.h))

        self.vars = copy.deepcopy(story.VARS)
        self.bg = None
        self.finished = False
        self.selected = 0
        self.choice_rects = []
        if load and self.load():
            pass
        else:
            self.enter(story.START)

    # ------------------------------------------------------------ логика
    def apply(self, item):
        for k, v in (item.get("set") or {}).items():
            self.vars[k] = v
        for k, v in (item.get("add") or {}).items():
            self.vars[k] = self.vars.get(k, 0) + v

    def enter(self, node_id):
        """Перейти к узлу: применить эффекты, пройти развилки, показать реплику."""
        for _ in range(100):
            node = story.NODES[node_id]
            if "branch" in node:
                node_id = node["default"]
                for cond, target in node["branch"]:
                    if check_cond(cond, self.vars):
                        node_id = target
                        break
                continue
            self.apply(node)
            break
        self.show(node_id)
        self.save()

    def show(self, node_id, with_title=True):
        self.node_id = node_id
        self.node = story.NODES[node_id]
        if self.node.get("bg"):
            self.bg = self.node["bg"]
        self.title_t = 2.6 if (with_title and self.node.get("title")) else 0.0
        self.shown = 0.0
        speaker = story.SPEAKERS.get(self.node["who"], ("", (220, 220, 220)))
        self.name, self.color = speaker
        font = self.f_italic if self.node["who"] in ("narr", "inner") else self.f_text
        self.font = font
        self.lines = wrap(self.node["text"], font, self.w - MARGIN * 2 - 60)
        self.total = sum(len(l) for l in self.lines)
        self.choices = [c for c in self.node.get("choices", [])
                        if check_cond(c.get("cond"), self.vars)]
        self.selected = 0

    def typing(self):
        return self.shown < self.total

    def advance(self):
        if self.title_t > 0:
            self.title_t = 0
        elif self.typing():
            self.shown = self.total
        elif self.finished:
            return "menu"
        elif self.choices:
            return None
        elif "ending" in self.node:
            self.finished = True
            self.delete_save()
        else:
            self.enter(self.node["next"])
        return None

    def pick(self, index):
        if self.typing() or self.title_t > 0 or not (0 <= index < len(self.choices)):
            return
        c = self.choices[index]
        self.apply(c)
        self.enter(c["next"])

    # ------------------------------------------------------------ сохранение
    def save(self):
        try:
            with open(self.save_file, "w", encoding="utf-8") as f:
                json.dump({"node": self.node_id, "vars": self.vars, "bg": self.bg},
                          f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def load(self):
        try:
            with open(self.save_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data["node"] not in story.NODES:
                return False
            self.vars.update(data["vars"])
            self.bg = data.get("bg")
            self.show(data["node"], with_title=False)
            return True
        except (OSError, ValueError, KeyError):
            return False

    def delete_save(self):
        try:
            os.remove(self.save_file)
        except OSError:
            pass

    # ------------------------------------------------------------ ввод
    def handle_event(self, e):
        """Возвращает "menu", если нужно выйти в главное меню."""
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                return "menu"
            if self.choices and not self.typing() and self.title_t <= 0 and not self.finished:
                if e.key in (pygame.K_UP, pygame.K_w):
                    self.selected = (self.selected - 1) % len(self.choices)
                elif e.key in (pygame.K_DOWN, pygame.K_s):
                    self.selected = (self.selected + 1) % len(self.choices)
                elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    self.pick(self.selected)
                elif pygame.K_1 <= e.key <= pygame.K_9:
                    self.pick(e.key - pygame.K_1)
                return None
            if e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return self.advance()
        elif e.type == pygame.MOUSEMOTION:
            for i, r in enumerate(self.choice_rects):
                if r.collidepoint(e.pos):
                    self.selected = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.choices and not self.typing() and self.title_t <= 0 and not self.finished:
                for i, r in enumerate(self.choice_rects):
                    if r.collidepoint(e.pos):
                        self.pick(i)
            else:
                return self.advance()
        return None

    def update(self, dt):
        if self.title_t > 0:
            self.title_t = max(0.0, self.title_t - dt)
        elif self.typing():
            self.shown = min(self.total, self.shown + TYPE_SPEED * dt)

    # ------------------------------------------------------------ отрисовка
    def background(self):
        key = self.bg or "ward"
        if key not in self.bg_cache:
            path = find_image(os.path.join(self.assets, "scenes"), key)
            if path:
                img = pygame.image.load(path).convert()
                iw, ih = img.get_size()
                k = max(self.w / iw, self.h / ih)
                img = pygame.transform.smoothscale(img, (int(iw * k) + 1, int(ih * k) + 1))
            else:
                top, bottom = story.SCENE_COLORS.get(key, ((40, 36, 40), (12, 10, 12)))
                img = pygame.Surface((self.w, self.h))
                for y in range(self.h):
                    t = y / self.h
                    c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
                    pygame.draw.line(img, c, (0, y), (self.w, y))
            self.bg_cache[key] = img
        return self.bg_cache[key]

    def portrait(self, who):
        if who not in self.portrait_cache:
            path = find_image(os.path.join(self.assets, "characters"), who)
            img = None
            if path:
                img = pygame.image.load(path).convert_alpha()
                k = (self.h - BOX_H - 40) / img.get_height()
                img = pygame.transform.smoothscale(
                    img, (int(img.get_width() * k), int(img.get_height() * k)))
            self.portrait_cache[who] = img
        return self.portrait_cache[who]

    def draw_end(self, surf):
        surf.fill((0, 0, 0))
        t1 = self.f_small.render("КОНЕЦ ГЛАВЫ 1", True, (150, 14, 22))
        t2 = self.f_title.render(story.ENDINGS.get(self.node["ending"], ""), True, (214, 200, 176))
        surf.blit(t1, (self.w // 2 - t1.get_width() // 2, 170))
        surf.blit(t2, (self.w // 2 - t2.get_width() // 2, 200))
        y = 320
        for cond, text in story.RECAP:
            if check_cond(cond, self.vars):
                r = self.f_choice.render(text, True, (170, 160, 150))
                surf.blit(r, (self.w // 2 - r.get_width() // 2, y))
                y += 40
        hint = self.f_small.render("Нажми, чтобы вернуться в меню", True, (95, 88, 80))
        surf.blit(hint, (self.w // 2 - hint.get_width() // 2, self.h - 60))

    def draw(self, surf):
        if self.finished:
            self.draw_end(surf)
            self.fx(surf)
            return

        bg = self.background()
        surf.blit(bg, (self.w // 2 - bg.get_width() // 2, self.h // 2 - bg.get_height() // 2))

        who = self.node["who"]
        img = self.portrait(who) if who not in ("narr", "inner") else None
        if img:
            x = 60 if who == "coraline" else self.w - img.get_width() - 60
            surf.blit(img, (x, self.h - BOX_H - img.get_height() - 10 + 40))

        # окно текста
        box = pygame.Rect(MARGIN, self.h - BOX_H - 20, self.w - MARGIN * 2, BOX_H)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        tint = (16, 10, 24, 215) if who == "inner" else (10, 4, 8, 215)
        panel.fill(tint)
        surf.blit(panel, box.topleft)
        pygame.draw.rect(surf, (95, 88, 80), box, 1)
        pygame.draw.line(surf, (150, 14, 22), (box.x + 12, box.y + 6), (box.right - 12, box.y + 6), 1)

        if self.name:
            name = self.f_name.render(self.name, True, self.color)
            plate = pygame.Rect(box.x + 20, box.y - 22, name.get_width() + 30, 40)
            pygame.draw.rect(surf, (12, 6, 10), plate)
            pygame.draw.rect(surf, self.color, plate, 1)
            surf.blit(name, (plate.x + 15, plate.y + 6))

        left = int(self.shown)
        y = box.y + 34
        for line in self.lines:
            part = line[:max(0, left)]
            left -= len(line)
            if part:
                surf.blit(self.font.render(part, True, self.color), (box.x + 30, y))
            y += 38

        if not self.typing() and not self.choices and (pygame.time.get_ticks() // 500) % 2:
            ax, ay = box.right - 34, box.bottom - 30
            pygame.draw.polygon(surf, (150, 14, 22), [(ax - 8, ay - 6), (ax + 8, ay - 6), (ax, ay + 6)])

        # выборы
        self.choice_rects = []
        if self.choices and not self.typing():
            n = len(self.choices)
            y = box.y - 40 - n * 54
            for i, c in enumerate(self.choices):
                sel = i == self.selected
                text = f"{i + 1}. {c['text']}"
                r = self.f_choice.render(text, True, (190, 30, 38) if sel else (214, 200, 176))
                rect = pygame.Rect(0, 0, r.get_width() + 60, 46)
                rect.midtop = (self.w // 2, y + i * 54)
                bgc = pygame.Surface(rect.size, pygame.SRCALPHA)
                bgc.fill((30, 6, 10, 225) if sel else (8, 4, 6, 200))
                surf.blit(bgc, rect.topleft)
                pygame.draw.rect(surf, (150, 14, 22) if sel else (70, 62, 58), rect, 1)
                surf.blit(r, (rect.x + 30, rect.y + 8))
                self.choice_rects.append(rect)

        hint = self.f_small.render("Esc — в меню (прогресс сохраняется)", True, (95, 88, 80))
        surf.blit(hint, (self.w - hint.get_width() - 16, 12))

        self.fx(surf)

        # заставка с названием сцены
        if self.title_t > 0:
            a = min(1.0, self.title_t / 0.6)
            self.dim.fill((0, 0, 0))
            self.dim.set_alpha(int(255 * a))
            surf.blit(self.dim, (0, 0))
            t = self.f_title.render(self.node["title"], True, (214, 200, 176))
            t.set_alpha(int(255 * min(1.0, (2.6 - self.title_t) / 0.6, a)))
            surf.blit(t, (self.w // 2 - t.get_width() // 2, self.h // 2 - t.get_height() // 2))
