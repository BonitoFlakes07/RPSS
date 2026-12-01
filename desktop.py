"""Tkinter board for the local Django game server."""

import json
from http.cookiejar import CookieJar
from random import Random
from math import atan2, ceil
from time import monotonic
import tkinter as tk
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener

from warehouse_art import CREAM, CROWN_NAMES, GOLD, INK, JEWELS, MUTED, crown_emblem, draw_gun, gun_point, sprite, tabletop

API = "http://127.0.0.1:8000/api/"
PLAYER_SLOT = (218, 331)
CPU_SLOT = (218, 212)
SLOT_WIDTH, SLOT_HEIGHT = 101, 94
SNAP_MARGIN = 14
PHASES = {
    "draw": "Choose a deck", "battle": "Play a card or skip",
    "defend": "The opponent challenges you", "bonus": "Bonus draw", "over": "Match over",
}
EFFECTS = {
    "Greed": "Skip every second draw phase. On alternate turns, draw in each phase.",
    "Sloth": "Immediately heal 20 HP. Can exceed 100 HP.",
    "Pride": "Take 5 less damage. Minimum damage is 3.",
    "Wrath": "Deal 5 additional damage.",
    "Envy": "Copy the opponent's latest Crown.",
    "Gluttony": "Draw twice, then discard a random card at end of turn.",
    "Lust": "Reveal a random opposing card when battle starts.",
    "Charity": "Give the opponent an extra RPS draw every second turn.",
    "Diligence": "Transfer 5 HP to the opponent on each of your next three turns.",
    "Humility": "Reveal two cards from your hand at the start of your turn.",
    "Chastity": "You cannot play Wildcards.",
    "Temperance": "You lose your bonus draw after winning a battle.",
    "Patience": "You cannot initiate battle on your next two turns.",
    "Kindness": "Heal the opponent by 10 HP when you win a battle.",
}


class Board:
    def __init__(self, root):
        self.root = root
        self.state = None
        self.error = ""
        self.screen = "lobby"
        self.gallery_return = "lobby"
        self.animating = False
        self.drag = None
        self.deals = []
        self.phase_banner = None
        self.crown_modal = None
        self.discard_modal = None
        self.username = None
        self.csrf = None
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self.account_fields = {}
        self.account_mode = "login"
        self.deadline = None
        self.room = None
        self.room_poll_at = 0
        self.room_input = None
        root.title("Rock Papers Scissors Shoot")
        root.configure(bg=INK)
        root.resizable(False, False)
        self.canvas = tk.Canvas(root, width=1000, height=620, bg=INK, highlightthickness=0)
        self.canvas.pack()
        tabletop(self.canvas)
        self.button_index = 0
        self.canvas.bind("<B1-Motion>", self.drag_motion)
        self.canvas.bind("<ButtonRelease-1>", self.drag_release)
        self.render()
        self.root.after(250, self.tick)

    def request(self, action, **data):
        if self.animating:
            return
        previous_phase = (self.state["turn"], self.state["phase"]) if self.state else None
        try:
            self.state = self.send("move/", {"action": action, **data})
            left = self.state["time_left"]
            self.deadline = monotonic() + left if left is not None else None
            self.error = ""
            if self.state["phase"] == "over":
                self.crown_modal = self.discard_modal = None
        except (ValueError, OSError) as error:
            self.error = str(error)
        self.deals = list(self.state.get("deals", [])) if not self.error else []
        if not self.error and (action == "new" or (self.state["turn"], self.state["phase"]) != previous_phase):
            self.phase_banner = self.state["phase"]
        if not self.error and action == "new":
            self.screen = "match"
            self.animate("coin")
        elif not self.error and action == "play" and self.state.get("reveal"):
            self.animate("clash")
        elif self.deals:
            self.animate_deal()
        else:
            self.finish_transition()


    def send(self, path, payload=None):
        if payload is not None and self.csrf is None:
            self.refresh_account()
        data = None if payload is None else json.dumps(payload).encode()
        headers = {} if data is None else {
            "Content-Type": "application/json", "X-CSRFToken": self.csrf,
        }
        try:
            with self.opener.open(Request(API + path, data, headers), timeout=2) as response:
                return json.load(response)
        except HTTPError as error:
            try:
                message = json.load(error)["error"]
            except (ValueError, KeyError):
                message = f"Local server returned HTTP {error.code}."
            if error.code == 403:
                self.csrf = None
            raise ValueError(message) from error
        except (URLError, TimeoutError, OSError) as error:
            raise OSError("Start the Django server on 127.0.0.1:8000 and try again.") from error

    def refresh_account(self):
        result = self.send("account/")
        self.username, self.csrf = result["username"], result["csrf"]

    def open_account(self, mode="login"):
        self.account_mode = mode
        self.show("account")
        if self.csrf is None:
            try:
                self.refresh_account()
            except (ValueError, OSError) as error:
                self.error = str(error)
            self.render()

    def submit_account(self, action):
        payload = {"action": action}
        payload.update({name: entry.get() for name, entry in self.account_fields.items()})
        try:
            result = self.send("account/action/", payload)
        except (ValueError, OSError) as error:
            self.error = str(error)
            self.canvas.delete("account-error")
            self.text(284, 525, self.error, 11, "#e6a099", tag="account-error")
            return
        self.username, self.csrf = result["username"], result["csrf"]
        self.state = None
        self.show("lobby")

    def show(self, screen):
        if self.animating:
            return
        if screen == "gallery":
            self.gallery_return = self.screen
        self.screen = screen
        self.error = ""
        self.render()

    def text(self, x, y, label, size=12, color=CREAM, anchor="w", tag="ui"):
        self.canvas.create_text(x, y, text=label, font=("Consolas", size, "bold"),
                                fill=color, anchor=anchor, tags=tag)

    def box(self, x, y, w, h, fill, outline="", tag="ui"):
        self.canvas.create_rectangle(x, y, x + w, y + h, fill=fill,
                                     outline=outline, tags=tag)

    def card(self, x, y, name, size=1, tag="ui"):
        if tag.startswith(("hand", "gallery", "cpu-card", "draw-card")):
            tag = ("ui", tag)
        w, h = (96, 126) if size == 2 else (58, 77)
        back = name == "Back"
        self.box(x + 3, y + 4, w, h, "#25201a", tag=tag)
        self.box(x, y, w, h, "#f5edd9", "#ad987b", tag)
        if back:
            self.box(x + 4, y + 4, w - 8, h - 8, "#7c303a", "#a95a60", tag)
            for row in range(10, h - 9, 8):
                for col in range(9 + (row // 8 % 2) * 4, w - 7, 8):
                    self.canvas.create_polygon(x + col, y + row - 2, x + col + 2, y + row,
                                               x + col, y + row + 2, x + col - 2, y + row,
                                               fill="#cb8380", tags=tag)
            return
        if name == "Crown" or name in CROWN_NAMES:
            jewel = JEWELS[CROWN_NAMES.index(name)] if name in CROWN_NAMES else "#894e42"
            self.box(x + 4, y + 4, w - 8, h - 8, "#f5edd9", "#c6ab79", tag)
            scale = 3 if size == 2 else 2
            top = y + 14
            sprite(self.canvas, x + (w - 16 * scale) // 2, top, "Crown", scale, tag, jewel)
            if name in CROWN_NAMES:
                crown_emblem(self.canvas, x + (w - 5 * scale) // 2, top + 12 * scale, name, scale, tag)
            rank, color = "C", "#604236"
        elif name in ("Rock", "Paper", "Scissors"):
            scale = 3 if size == 2 else 2
            sprite(self.canvas, x + (w - 16 * scale) // 2, y + (h - 12 * scale) // 2 - 4,
                   name, scale, tag)
            rank, color = "", "#27242c"
        else:
            rank, suit, color = "*", "\u2666", "#aa343c"
            font_size = 34 if size == 2 else 22
            self.canvas.create_text(x + w // 2, y + h // 2 - 4, text=suit,
                                    font=("Segoe UI Symbol", font_size), fill=color, tags=tag)
        if rank:
            self.text(x + 6, y + 11, rank, 9, color, tag=tag)
            self.canvas.create_text(x + w - 7, y + h - 8, text=rank, angle=180,
                                    font=("Consolas", 9, "bold"), fill=color, tags=tag)
        self.text(x + w // 2, y + h - 17, name, 9 if size == 2 else 8, color, "center", tag)

    def button(self, label, command, enabled=True):
        match = self.screen == "match"
        x = 744 if match else 136 + self.button_index * 184
        screen_y = {"lobby": 207, "coin": 387, "online": 413, "gallery": 537, "account": 471}
        y = 343 + self.button_index * 37 if match else screen_y[self.screen]
        if self.screen == "lobby":
            x = 617
            y += self.button_index * 51
        if self.screen in ("coin", "online"):
            x = 238 + self.button_index * 182
        if self.screen == "gallery":
            x = 707
        if self.screen == "account":
            x = 255 + self.button_index * 171
        tag = f"control{self.button_index}" if enabled else "ui"
        self.button_index += 1
        tags = ("ui", tag)
        lobby = self.screen == "lobby"
        width, height = (224, 44) if lobby else (164, 30)
        primary = label in ("Offline Play", "Play Again")
        danger = label in ("Quit", "Forfeit")
        accent = "#a95551" if primary or danger else "#536162"
        surface = "#452529" if primary else "#202729"
        if not enabled:
            accent, surface = "#34393b", "#1b2022"
        self.box(x + 3, y + 4, width, height, "#0a0c0e", tag=tags)
        self.box(x, y, width, height, surface, accent, tags)
        self.box(x + 1, y + 1, 3, height - 2, accent, tag=tags)
        self.text(x + 16, y + height // 2, label, 12 if lobby else 10,
                  CREAM if enabled else MUTED, tag=tags)
        if lobby:
            self.text(x + width - 21, y + height // 2, ">", 12, accent, "center", tags)
        if enabled:
            hover = "#633439" if primary or danger else "#334143"
            self.canvas.tag_bind(tag, "<Enter>", lambda e: self.highlight(tag, "#b98b77", hover))
            self.canvas.tag_bind(tag, "<Leave>", lambda e: self.highlight(tag, accent, surface))
            self.canvas.tag_bind(tag, "<ButtonPress-1>", lambda e: self.highlight(tag, "#d38c7c", "#502a2b"))
            self.canvas.tag_bind(tag, "<ButtonRelease-1>", lambda e: command())

    def highlight(self, tag, outline, fill):
        items = self.canvas.find_withtag(tag)
        if len(items) >= 2:
            self.canvas.itemconfigure(items[1], outline=outline, fill=fill)

    def move_button(self, label, action, enabled=True, **data):
        self.button(label, lambda: self.request(action, **data), enabled)

    def health(self, x, y, label, hp, tag="ui", trail=None):
        self.text(x, y, f"{label}  {hp} HP", 11, GOLD, tag=tag)
        self.box(x, y + 12, 155, 8, INK, tag=tag)
        if trail is not None and trail > hp:
            self.box(x, y + 12, int(min(trail, 100) * 1.55), 8, "#745341", tag=tag)
        if hp > 0:
            self.box(x, y + 12, int(min(hp, 100) * 1.55), 8, "#af5745", tag=tag)

    def trophies(self, y, names, owner):
        self.text(750, y, f"{owner.upper()} CROWNS  {len(names)}/5", 10, GOLD)
        for index, name in enumerate(names):
            x = 750 + index * 22
            tag = f"trophy-{owner}-{index}"
            tags = ("ui", tag)
            jewel = JEWELS[CROWN_NAMES.index(name)]
            self.box(x + 2, y + 17, 45, 67, "#16171b", tag=tags)
            self.box(x, y + 15, 45, 67, "#362b2c", jewel, tags)
            self.box(x + 3, y + 19, 39, 59, "#292329", jewel, tags)
            sprite(self.canvas, x + 7, y + 30, "Crown", 2, tags, jewel)
            crown_emblem(self.canvas, x + 9, y + 55, name, 2, tags)
            self.canvas.tag_bind(tag, "<Enter>", lambda e, name=name, y=y: self.crown_hint(name, y))
            self.canvas.tag_bind(tag, "<Leave>", lambda e: self.canvas.delete("crown-hint"))
            self.canvas.tag_bind(tag, "<Button-1>",
                                 lambda e, owner=owner, index=index: self.open_crowns(owner, index))

    def crown_hint(self, name, y):
        if self.animating or self.crown_modal is not None:
            return
        self.canvas.delete("crown-hint")
        self.box(745, y - 29, 169, 22, INK, GOLD, "crown-hint")
        self.text(753, y - 18, f"Crown of {name}", 10, CREAM, tag="crown-hint")

    def open_crowns(self, owner, index):
        if self.animating:
            return
        self.crown_modal = (owner, index)
        self.render()

    def close_crowns(self):
        self.crown_modal = None
        self.render()

    def crown_reader(self):
        owner, selected = self.crown_modal
        names = self.state["trophies" if owner == "Your" else "cpu_trophies"]
        self.box(172, 119, 656, 391, "#211d21", GOLD)
        heading = "YOUR CROWNS" if owner == "Your" else "OPPONENT'S CROWNS"
        self.text(199, 153, heading, 19, GOLD)
        self.box(691, 138, 110, 29, "#694752", GOLD, ("ui", "close-crowns"))
        self.text(746, 152, "Close", 11, CREAM, "center", ("ui", "close-crowns"))
        self.canvas.tag_bind("close-crowns", "<Button-1>", lambda e: self.close_crowns())
        for index, name in enumerate(names):
            x = 199 + index * 120
            tag = f"gallery-reader-{index}"
            if index == selected:
                self.box(x - 4, 184, 104, 134, "#6d4c37", GOLD)
            self.card(x, 188, name, size=2, tag=tag)
            self.canvas.tag_bind(tag, "<Button-1>",
                                 lambda e, index=index: self.open_crowns(owner, index))
        name = names[selected]
        self.text(199, 355, f"Crown of {name}", 16, GOLD)
        self.text(199, 394, EFFECTS[name], 11)

    def pile(self, x, label, count, kind, action=None, inspect=None):
        y = 317
        for offset in (6, 3, 0):
            self.card(x + offset, y + offset, kind)
        self.text(x + 29, y + 97, f"{label}  {count}", 10, CREAM, "center")
        drawable = action in self.state["actions"]
        if drawable or inspect:
            tag = f"deck-{action or 'discard'}"
            if drawable:
                self.box(x - 5, y - 5, 74, 93, "", "#a47749", ("ui", tag))
            self.box(x - 2, y - 2, 68, 87, "", "#ffe19a" if drawable else "#93988d", ("ui", tag))
            # An invisible item has no hit area. Bind the cards and label as well.
            for item in self.canvas.find_overlapping(x - 2, y - 2, x + 66, y + 104):
                if "ui" in self.canvas.gettags(item):
                    self.canvas.addtag_withtag(tag, item)
            self.canvas.tag_bind(tag, "<Button-1>", lambda event: inspect() if inspect else self.request(action))

    def open_discard(self, pool):
        if self.animating or self.drag is not None:
            return
        self.discard_modal = pool
        self.render()

    def close_discard(self):
        self.discard_modal = None
        self.render()

    def discard_reader(self):
        crown = self.discard_modal == "crown"
        cards = self.state.get("discard_crowns" if crown else "discard_cards", [])
        self.box(68, 66, 864, 491, "#211d21", GOLD)
        self.text(102, 111, f"DISCARD POOL  /  {len(cards)} CARDS", 18, GOLD)
        for x, label, tag, command in (
            (555, "RPS", "discard-rps", lambda: self.open_discard("rps")),
            (667, "Crowns", "discard-crown", lambda: self.open_discard("crown")),
            (779, "Close", "discard-close", self.close_discard),
        ):
            tags = ("ui", tag)
            self.box(x, 96, 99, 30, "#694752", GOLD, tags)
            self.text(x + 49, 111, label, 11, CREAM, "center", tags)
            self.canvas.tag_bind(tag, "<Button-1>", lambda event, command=command: command())
        if not cards:
            self.text(102, 171, "This discard pile is empty.", 12, MUTED)
        for index, name in enumerate(reversed(cards)):
            self.card(102 + (index % 13) * 62, 158 + (index // 13) * 89, name)

    def drag_start(self, event, index, name):
        if self.animating or self.drag is not None:
            return
        self.drag = index
        self.card(event.x - 29, event.y - 38, name, tag="held")
        self.held_position = (event.x - 29, event.y - 38)
        self.canvas.itemconfigure(f"hand{index}", state="hidden")

    def drag_motion(self, event):
        if self.drag is None:
            return
        snapped = self.in_slot(event)
        slot_x, slot_y = PLAYER_SLOT
        target = (slot_x + 21, slot_y + 8) if snapped else (event.x - 29, event.y - 38)
        x, y = self.held_position
        self.canvas.move("held", target[0] - x, target[1] - y)
        self.held_position = target
        self.canvas.itemconfigure("drop-border", outline="#fff0ad" if snapped else "#e9ad65")

    def in_slot(self, event):
        x, y = PLAYER_SLOT
        return (x - SNAP_MARGIN <= event.x <= x + SLOT_WIDTH + SNAP_MARGIN
                and y - SNAP_MARGIN <= event.y <= y + SLOT_HEIGHT + SNAP_MARGIN)

    def drag_release(self, event):
        if self.drag is None:
            return
        index, self.drag = self.drag, None
        self.canvas.delete("held")
        self.canvas.itemconfigure(f"hand{index}", state="normal")
        self.canvas.itemconfigure("drop-border", outline="#e9ad65")
        if self.in_slot(event):
            self.request("play", index=index)

    def lobby(self):
        self.box(78, 127, 830, 386, "#111719", "#444c4b")
        self.box(88, 137, 810, 366, "#151c1e", "#2d3637")
        self.canvas.create_polygon(89, 138, 405, 138, 580, 502, 89, 502,
                                   fill="#1d2526", tags="ui")
        self.canvas.create_line(589, 188, 589, 459, fill="#3b4545", tags="ui")
        self.box(117, 196, 34, 4, "#a95551")
        self.text(164, 198, "THE WAREHOUSE", 12, "#c29083")
        for y, title, color in ((285, "ROCK PAPERS", "#e3ddd0"), (349, "SCISSORS SHOOT", "#c77770")):
            self.text(121, y + 5, title, 40, "#0b1012")
            self.text(117, y, title, 40, color)
        self.text(117, 422, "Take a seat. Call the toss.", 13, "#a3a7a0")
        self.button("Offline Play", lambda: self.show("coin"))
        self.button("Online Play", lambda: self.show("online"))
        self.button("Crown Collection", lambda: self.show("gallery"))
        self.profile_icon()
        self.button("Quit", self.root.destroy)
        identity = f"Signed in as {self.username}" if self.username else "Guest"
        self.text(117, 461, identity[:48], 11, "#a3a7a0")

    def profile_icon(self):
        tags = ("ui", "profile")
        color = "#c29083"
        self.box(916, 14, 40, 34, "#101719", "#585c58", tags)
        self.box(931, 20, 10, 9, color, tag=tags)
        self.box(927, 32, 18, 4, color, tag=tags)
        self.box(924, 36, 24, 6, color, tag=tags)
        self.canvas.tag_bind("profile", "<Enter>",
                             lambda event: self.text(907, 30, "Account", 10, CREAM, "e", "profile-tip"))
        self.canvas.tag_bind("profile", "<Leave>", lambda event: self.canvas.delete("profile-tip"))
        self.canvas.tag_bind("profile", "<Button-1>", lambda event: self.open_account())

    def account_screen(self):
        self.box(235, 122, 530, 440, "#161d20", "#585c58")
        if self.username is not None:
            self.text(284, 179, "ACCOUNT", 24, CREAM)
            self.text(284, 237, f"Signed in as {self.username}"[:48], 13, MUTED)
            self.button("Sign Out", lambda: self.submit_account("logout"))
            self.button("Back", lambda: self.show("lobby"))
            return
        creating = self.account_mode == "register"
        self.text(284, 179, "CREATE ACCOUNT" if creating else "SIGN IN", 24, CREAM)
        fields = [("username", "Username"), ("password1" if creating else "password", "Password")]
        if creating:
            fields.append(("password2", "Confirm password"))
        for index, (name, label) in enumerate(fields):
            y = 226 + index * 73
            self.text(284, y, label, 11, MUTED)
            entry = tk.Entry(self.root, bg="#252e30", fg=CREAM, insertbackground=CREAM,
                             relief="flat", font=("Consolas", 12), show="" if name == "username" else "*")
            self.canvas.create_window(284, y + 17, window=entry, width=430, height=29,
                                      anchor="nw", tags="ui")
            self.account_fields[name] = entry
            entry.bind("<Return>", lambda event: self.submit_account(self.account_mode))
        self.account_fields["username"].focus_set()
        self.button("Create Account" if creating else "Sign In",
                    lambda: self.submit_account(self.account_mode))
        self.button("Sign In" if creating else "Create Account",
                    lambda: self.open_account("login" if creating else "register"))
        self.button("Back", lambda: self.show("lobby"))

    def tick(self):
        now = monotonic()
        if self.deadline is not None and now >= self.deadline and not self.animating:
            self.deadline = None
            self.screen = "match"
            self.request("clock")
        if self.screen == "match" and not self.animating and not (self.crown_modal or self.discard_modal):
            self.draw_timer()
        if self.screen == "online" and self.room and not self.room["result"] and now >= self.room_poll_at:
            self.room_poll_at = now + 1.25
            self.online_request("status")
        self.root.after(250, self.tick)

    def draw_timer(self):
        self.canvas.delete("timer")
        phase = self.state["phase"]
        phases = {"draw": "DRAW", "battle": "BATTLE", "defend": "DEFEND",
                  "bonus": "BONUS DRAW", "over": "MATCH OVER"}
        left = ceil(max(0, self.deadline - monotonic())) if self.deadline is not None else 0
        urgent = self.deadline is not None and left <= 30
        color = "#ef887c" if urgent else CREAM
        tag = ("ui", "timer")
        self.box(744, 216, 112, 96, "#151c20", "#a95551" if urgent else "#536162", tag)
        self.text(800, 232, phases[phase], 10, GOLD, "center", tag)
        count = f"{left // 60:02}:{left % 60:02}" if phase != "over" else "--:--"
        self.text(800, 263, count, 22, color, "center", tag)
        self.text(800, 292, "TIME RUNNING OUT" if urgent else "INACTIVITY", 8, color, "center", tag)

    def online_request(self, action):
        code = self.room["code"] if self.room else ""
        if action == "join" and self.room_input is not None:
            code = self.room_input.get().strip().upper()
        data = {"action": action, "code": code}
        if action in ("Heads", "Tails"):
            data.update(action="call", call=action)
        try:
            room = self.send("online-toss/", data)
        except (ValueError, OSError) as error:
            self.error = str(error)
            if action == "status":
                self.room = None
                self.render()
            self.canvas.delete("online-error")
            self.text(250, 466, self.error, 10, "#e6a099", tag="online-error")
            return
        if room != self.room:
            self.room = room
            self.error = ""
            self.render()

    def online(self):
        if self.room and self.room["paired"] and self.room["caller"] and not self.room["result"]:
            self.coin_modal(online=True)
            return
        self.box(213, 151, 574, 346, "#161d20", "#585c58")
        self.text(500, 185, "ONLINE COIN TOSS", 22, GOLD, "center")
        self.text(500, 221, "Local pairing and coin toss only", 11, MUTED, "center")
        if self.room:
            self.text(500, 266, f"ROOM CODE   {self.room['code']}", 15, CREAM, "center")
            if self.room["result"]:
                result = "You would play first." if self.room["first"] else "Your opponent would play first."
                self.text(500, 327, f"{self.room['result']}   /   {result}", 13, GOLD, "center")
            else:
                label = "Your opponent is calling the toss." if self.room["paired"] else "Waiting for another client to join."
                self.text(500, 327, label, 12, MUTED, "center")
        else:
            self.text(500, 269, "Enter a room code to join.", 12, CREAM, "center")
            self.room_input = tk.Entry(self.root, bg="#252e30", fg=CREAM, insertbackground=CREAM,
                                       justify="center", font=("Consolas", 14))
            self.canvas.create_window(500, 318, window=self.room_input, width=200, height=32, tags="ui")
            self.button("Create Room", lambda: self.online_request("host"))
            self.button("Join Room", lambda: self.online_request("join"))
        self.button("Back to Lobby", self.leave_online)

    def leave_online(self):
        self.room = None
        self.show("lobby")

    def coin_modal(self, online=False):
        self.box(218, 156, 570, 313, "#0f1418")
        self.box(213, 151, 570, 313, "#172023", "#856c55")
        self.box(224, 162, 548, 290, "#172023", "#384348")
        self.text(500, 190, "CALL THE TOSS", 23, CREAM, "center")
        subtitle = "The server picked you to call." if online else "The toss decides who moves first."
        self.text(500, 220, subtitle, 11, MUTED, "center")
        for x, face, icon in ((320, "HEADS", "H"), (502, "TAILS", "T")):
            self.canvas.create_oval(x - 42, 247, x + 42, 331, fill="#57382c", outline="#a87351", width=3, tags="ui")
            self.canvas.create_oval(x - 34, 255, x + 34, 323, fill="#9c653f", outline="#e7b875", width=2, tags="ui")
            self.text(x, 286, icon, 28, CREAM, "center")
            self.text(x, 349, face, 10, GOLD, "center")
        for face in ("Heads", "Tails"):
            if online:
                self.button(face, lambda face=face: self.online_request(face))
            else:
                self.move_button(face, "new", call=face)
        self.button("Back to Lobby", self.leave_online)

    def gallery(self):
        self.box(92, 108, 816, 458, "#161d20", "#585c58")
        self.text(125, 144, "CROWN COLLECTION", 22, GOLD)
        self.text(125, 177, "Select a Crown to inspect its effect.", 11, MUTED)
        for index, name in enumerate(CROWN_NAMES):
            x = 129 + (index % 7) * 106
            y = 198 + (index // 7) * 136
            tag = f"gallery{index}"
            self.card(x, y, name, size=2, tag=tag)
            self.canvas.tag_bind(tag, "<Button-1>", lambda event, name=name: self.describe(name))
        self.button("Back", lambda: self.show(self.gallery_return))

    def describe(self, name):
        self.canvas.delete("description")
        self.text(125, 479, f"Crown of {name}", 13, GOLD, tag="description")
        self.text(125, 508, EFFECTS[name], 11, tag="description")

    def match(self):
        state = self.state
        self.draw_timer()
        self.health(218, 95, "OPPONENT", state["cpu_hp"])
        self.health(146, 462, "YOU", state["hp"])
        for index in range(state["cpu_cards"]):
            self.card(self.hand_x(index, state["cpu_cards"], True), 121, "Back", tag=f"cpu-card{index}")
        for index, name in enumerate(state["hand"]):
            can_play = "play" in state["actions"] and index in state.get("playable", range(len(state["hand"])))
            tag = f"hand{index}" if can_play else f"draw-card{index}"
            self.card(self.hand_x(index, len(state["hand"]), False), 485, name, tag=tag)
            if can_play:
                self.canvas.tag_bind(tag, "<Enter>", lambda event, tag=tag: self.hover_card(tag, True))
                self.canvas.tag_bind(tag, "<Leave>", lambda event, tag=tag: self.hover_card(tag, False))
                self.canvas.tag_bind(tag, "<Button-1>",
                                     lambda event, index=index, name=name: self.drag_start(event, index, name))
        self.trophies(118, state["cpu_trophies"], "Opponent")
        self.trophies(478, state["trophies"], "Your")
        self.pile(355, "DISCARD", state["discard"], "Back", inspect=lambda: self.open_discard("rps"))
        self.pile(477, "RPS DECK", state["rps"], "Back", "rps")
        self.pile(600, "CROWN DECK", state["crowns"], "Crown", "crown")
        playable = "play" in state["actions"]
        self.battle_slot(CPU_SLOT, "OPPONENT", False)
        self.battle_slot(PLAYER_SLOT, "DRAG CARD" if playable else "YOUR CARD", playable)
        if state.get("exposed"):
            self.text(218, 73, "Revealed opponent cards: " + ", ".join(state["exposed"]), 10, GOLD)
        if state.get("crown_events"):
            self.text(28, 574, "  ".join(state["crown_events"])[-135:], 10, MUTED)
        title = f"TURN {state['turn']}   /   {PHASES[state['phase']]}"
        if state["losers"]:
            title += f"   /   Lost: {', '.join(state['losers'])}"
        self.text(28, 34, title, 15, GOLD)
        actions = state["actions"]
        if state["phase"] == "over":
            self.button("Play Again", lambda: self.show("coin"))
            self.button("Lobby", lambda: self.show("lobby"))
        else:
            if state["phase"] == "battle":
                self.move_button("Skip Battle", "skip", "skip" in actions)
            self.move_button("Forfeit", "forfeit")
            self.button("Crown Collection", lambda: self.show("gallery"))

    def hand_x(self, index, count, cpu):
        start, pitch = (218, 58) if cpu else (146, 65)
        return start + index * min(pitch, (682 - start) // max(1, count - 1))

    def battle_slot(self, position, label, playable):
        x, y = position
        tag = ("ui", "drop-border") if position == PLAYER_SLOT else "ui"
        self.box(x, y, SLOT_WIDTH, SLOT_HEIGHT, "#262b33", "#e9ad65" if playable else "#625960", tag)
        self.text(x + SLOT_WIDTH // 2, y + SLOT_HEIGHT // 2, label, 10, GOLD, "center")

    def hover_card(self, tag, active):
        items = self.canvas.find_withtag(tag)
        if len(items) >= 2:
            self.canvas.itemconfigure(items[1], outline="#fff2b6" if active else "#ad987b",
                                      width=3 if active else 1)
        self.canvas.configure(cursor="hand2" if active else "")

    def clear(self):
        self.canvas.configure(cursor="")
        self.drag = None
        self.button_index = 0
        for entry in self.account_fields.values():
            entry.destroy()
        self.account_fields.clear()
        if self.room_input is not None:
            self.room_input.destroy()
            self.room_input = None
        for tag in ("ui", "description", "animation", "held", "crown-hint", "account-error", "profile-tip", "online-error"):
            self.canvas.delete(tag)

    def render(self):
        self.clear()
        if self.discard_modal is not None:
            self.discard_reader()
            return
        if self.crown_modal is not None:
            self.crown_reader()
            return
        if self.screen == "lobby":
            self.lobby()
        elif self.screen == "online":
            self.online()
        elif self.screen == "account":
            self.account_screen()
        elif self.screen == "gallery":
            self.gallery()
        elif self.screen == "coin":
            self.coin_modal()
        else:
            self.match()
        log = self.state["log"] if self.screen == "match" else ""
        if self.error or log:
            self.box(0, 585, 1000, 35, INK)
            self.text(28, 603, self.error or log, 11, "#f28f71" if self.error else CREAM)

    def animate(self, kind, frame=0):
        if frame == 0:
            self.clear()
            self.animating = True
            if kind == "clash":
                self.canvas.itemconfigure("idle-gun", state="hidden")
        self.canvas.delete("animation")
        if kind == "clash":
            reveal = self.state["reveal"]
            last_frame = 87 if reveal["outcome"] == "tie" else 73
        else:
            last_frame = 24
        if frame == last_frame:
            self.canvas.itemconfigure("idle-gun", state="normal")
            self.animate_deal()
            return
        tag = "animation"
        self.box(305, 228, 390, 240, "#161d20", "#585c58", tag)
        if kind == "coin":
            width = (6, 16, 30, 44, 54, 44, 30, 16)[frame % 8] if frame < 16 else 54
            y = 337 - int(55 * (1 - abs(frame - 8) / 8)) if frame < 16 else 337
            self.canvas.create_oval(500 - width//2, y - 27, 500 + width//2, y + 27,
                                    fill="#b37b42", outline="#f9cd7b", width=3, tags=tag)
            if width >= 30:
                self.text(500, y, "H" if frame < 16 and frame < 8 else
                          (self.state["log"][0] if frame >= 16 else "T"), 14, CREAM, "center", tag)
            label = "Coin toss" if frame < 16 else self.state["log"]
        elif kind == "clash":
            reveal = self.state["reveal"]
            offset = max(0, 7 - frame) * 10
            outcome = reveal["outcome"]
            winner = {"win": "you", "loss": "cpu", "tie": None}[outcome]
            loser = "cpu" if winner == "you" else "you"
            shot_frame = 43 if winner else 29
            shake = {0: -5, 1: 4, 2: -2}.get(frame - shot_frame, 0)
            attack = reveal[winner] if winner else None
            if attack == "Wildcard":
                attack = reveal[loser]
            for (x, y), player in ((CPU_SLOT, "cpu"), (PLAYER_SLOT, "you")):
                self.box(x, y, SLOT_WIDTH, SLOT_HEIGHT, "#262b33", "#a9825e", tag)
                if winner and player == loser and frame >= 22:
                    self.card_impact(x + 21, y + 8, reveal[loser], attack, frame - 22, tag)
                else:
                    travel = -offset if player == "cpu" else offset
                    name = reveal[player] if frame >= 8 else "Back"
                    if name == "Wildcard" and player == winner and frame >= 18:
                        name = attack
                    self.card(x + 21 + shake, y + 8 + travel, name, tag=tag)
            self.text(500, 332, "CARDS REVEALED" if frame >= 8 else "BATTLE", 16, GOLD, "center", tag)
            self.animate_shots(reveal, frame, shot_frame, loser, tag)
            verdict = {"win": "YOU WON THE CLASH", "loss": "YOU LOST THE CLASH", "tie": "TIE"}
            label = verdict[reveal["outcome"]] if frame >= 10 else "Clash"
        self.text(500, 430, label, 14, GOLD, "center", tag)
        self.root.after(38, self.animate, kind, frame + 1)

    def animate_deal(self, frame=0):
        self.canvas.delete("animation")
        if not self.deals:
            self.finish_transition()
            return
        if frame == 0:
            self.render()
            self.animating = True
        if frame == 17:
            self.deals.pop(0)
            self.animate_deal()
            return
        deal = self.deals[0]
        crown = deal["source"] == "crown"
        cpu = deal["recipient"] == "cpu"
        start_x = 600 if crown else 477
        end_y = (100 if cpu else 454) if crown else (121 if cpu else 485)
        if crown:
            end_x = 750
        else:
            count = self.state["cpu_cards"] if cpu else len(self.state["hand"])
            index = min(max(0, count - 1), max(0, deal.get("index", count - 1)))
            end_x = self.hand_x(index, count, cpu)
            if frame == 0:
                prefixes = ("cpu-card",) if cpu else ("hand", "draw-card")
                for prefix in prefixes:
                    self.canvas.itemconfigure(f"{prefix}{index}", state="hidden")
        progress = frame / 16
        eased = progress * progress * (3 - 2 * progress)
        x = round(start_x + (end_x - start_x) * eased)
        y = round(317 + (end_y - 317) * eased - 76 * progress * (1 - progress))
        self.card(x, y, deal["card"] if frame >= 10 else "Back", tag="animation")
        self.root.after(25, self.animate_deal, frame + 1)

    def finish_transition(self):
        if self.phase_banner is not None:
            phase, self.phase_banner = self.phase_banner, None
            self.splash(phase)
        else:
            self.animating = False
            self.render()

    def splash(self, phase, frame=0):
        if frame == 0:
            self.animating = True
            self.render()
        self.canvas.delete("animation")
        if frame == 19:
            self.animating = False
            return
        titles = {"draw": "DRAW PHASE", "battle": "BATTLE PHASE",
                  "defend": "OPPONENT'S BATTLE", "bonus": "BONUS DRAW",
                  "over": "MATCH OVER"}
        shift = -900 + min(frame, 5) * 180 + max(0, frame - 14) * 225
        tag = "animation"
        self.canvas.create_polygon(shift - 30, 277, shift + 1015, 277,
                                   shift + 960, 353, shift - 85, 353,
                                   fill="#20272a", outline="#a95551", width=2, tags=tag)
        self.canvas.create_line(shift + 100, 290, shift + 885, 290,
                                fill="#a66452", width=2, tags=tag)
        self.text(shift + 500, 316, titles[phase], 26, CREAM, "center", tag)
        self.root.after(34, self.splash, phase, frame + 1)

    def card_impact(self, x, y, name, attack, age, tag):
        if age >= 19:
            return
        if attack == "Rock":
            if age < 5:
                self.card(x, y, name, tag=tag)
                self.box(x + 18, y + 24, 22, 22, "#efd092", tag=tag)
            for index in range(12):
                rng = Random(index + 52)
                dx, dy = rng.randrange(-4, 5), rng.randrange(-3, 4)
                self.box(x + 29 + dx * age, y + 39 + dy * age, 3, 3,
                         ("#9aa8ac", "#e9c985", "#886c61")[index % 3], tag=tag)
        elif attack == "Scissors":
            if age < 5:
                self.card(x, y, name, tag=tag)
                self.canvas.create_line(x + 56, y + 4, x + 4, y + 73,
                                        fill="#f3e4c8", width=2, tags=tag)
            else:
                drift = (age - 4) * 2
                self.canvas.create_polygon(x - drift, y + 4, x + 51 - drift, y + 4,
                                           x - drift, y + 70, fill="#bc9d78", outline=GOLD, tags=tag)
                self.canvas.create_polygon(x + 56 + drift, y + 8, x + 56 + drift, y + 75,
                                           x + 6 + drift, y + 75, fill="#ddc39c", outline=GOLD, tags=tag)
        else:
            if age < 6:
                self.card(x, y, name, tag=tag)
            else:
                self.box(x + 5, y + 30 + min(age, 15), 48, max(3, 40 - age * 2),
                         "#9b7968", GOLD, tag)
            clamp = min(32, age * 3)
            self.box(x - 2, y + clamp, 62, 5, "#e4c582", tag=tag)
            self.box(x - 2, y + 76 - clamp, 62, 5, "#e4c582", tag=tag)

    def animate_shots(self, reveal, frame, first_shot, loser, tag):
        shots = {"you": first_shot, "cpu": first_shot + 28} if reveal["outcome"] == "tie" else {
            loser: first_shot
        }
        locations = {"cpu": (218, 95, "OPPONENT"), "you": (146, 462, "YOU")}
        angle = 0
        recoil = 0
        flash = None
        for player, shot in shots.items():
            if frame >= shot - 12:
                x, y, _ = locations[player]
                target = atan2(275 - y, 850 - x)
                progress = min(1, (frame - shot + 12) / 12)
                angle += (target - angle) * progress
                age = frame - shot
                if 0 <= age < 14:
                    recoil = (9, 6, 3)[age] if age < 3 else 0
                    flash = age
        draw_gun(self.canvas, angle, recoil, tag)
        if flash is not None:
            self.clash_effect(flash, tag, angle, recoil)
        for player, (x, y, label) in locations.items():
            before = reveal["hp_before"][player]
            after = reveal["hp_after"][player]
            elapsed = frame - shots[player] if player in shots else 0
            progress = min(1, max(0, elapsed) / 22)
            hp = round(before + (after - before) * progress)
            self.health(x, y, label, hp, tag, before if 0 < progress < 1 else None)

    def clash_effect(self, age, tag, angle, recoil):
        if age <= 2:
            for color, shape in (
                ("#e57a42", (849, 275, 829, 269, 835, 258, 808, 270, 789, 275,
                             813, 278, 821, 291, 831, 279)),
                ("#fff5c6", (849, 275, 828, 269, 808, 275, 830, 279)),
            ):
                points = [point for x, y in zip(shape[::2], shape[1::2])
                          for point in gun_point(x, y, angle, recoil)]
                self.canvas.create_polygon(*points, fill=color, tags=tag)
        rng = Random(52)
        for index in range(15):
            dx, dy = rng.randint(3, 12), rng.randint(-5, 5)
            if age < 3 + index % 5:
                x, y = gun_point(843 - dx * age, 275 + dy * age, angle, recoil)
                self.box(x, y, 2 + index % 3, 2, "#ffcf83" if age < 3 else "#ab6540", tag=tag)
        for index, tint in enumerate(("#776d60", "#655e54", "#534e45", "#49463e")):
            if age >= index + 2:
                x, y = gun_point(839 - age * (3 + index) - index * 7,
                                 271 - age * 2 - index * 3, angle, recoil)
                self.box(x, y, 5 + age, 3 + age // 2, tint, tag=tag)


if __name__ == "__main__":
    root = tk.Tk()
    Board(root)
    root.mainloop()

