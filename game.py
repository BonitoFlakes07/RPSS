"""In-memory rules for a local player-versus-CPU match."""

from dataclasses import dataclass, field
from random import choice, randrange, sample, shuffle
from time import monotonic

BEATS = {"Rock": "Scissors", "Paper": "Rock", "Scissors": "Paper"}
TURN_TIMEOUT = 180
CROWNS = (
    "Greed", "Sloth", "Pride", "Wrath", "Envy", "Gluttony", "Lust",
    "Charity", "Diligence", "Humility", "Chastity", "Temperance",
    "Patience", "Kindness",
)


@dataclass
class Player:
    hp: int = 100
    hand: list = field(default_factory=list)
    trophies: list = field(default_factory=list)
    crown_ready: int = 0
    turns: int = 0
    timers: dict = field(default_factory=dict)
    patience_start: int = 0


class Match:
    def __init__(self, call):
        self.deck = list(BEATS) * 16 + ["Wildcard"] * 4
        self.crowns = list(CROWNS) * 2
        shuffle(self.deck)
        shuffle(self.crowns)
        self.discard = []
        self.crown_discard = []
        self.you, self.cpu = Player(), Player()
        self.deals = []
        self.crown_events = []
        self.exposed = []
        for player in (self.you, self.cpu):
            for _ in range(6):
                self.draw(player, "rps")
        self.deals.clear()
        self.turn = 1
        self.skips = 0
        self.losers = []
        self.reveal = None
        self.active = self.you
        self.phase = "battle"
        toss = choice(("Heads", "Tails"))
        self.log = f"{toss}. {'You go first.' if toss == call else 'CPU goes first.'}"
        if toss != call:
            self.active = self.cpu
            self.cpu_turn(first=True)
        self.reset_clock()

    def reset_clock(self):
        self.deadline = monotonic() + TURN_TIMEOUT

    def expire_clock(self):
        if self.phase != "over" and monotonic() >= self.deadline:
            self.losers = ["You"]
            self.phase = "over"
            self.log = "Time expired. You lose the match."
            self.deals.clear()
            self.reveal = None

    def opponent(self, player):
        return self.cpu if player is self.you else self.you

    def effects(self, player):
        effects = set(player.trophies)
        opposing = self.opponent(player).trophies
        if "Envy" in effects and opposing and opposing[-1] != "Envy":
            effects.add(opposing[-1])
        return effects

    def activate_crowns(self, holder, crown, previous):
        for player, old in previous:
            current = self.effects(player)
            triggered = current - old
            if player is holder:
                triggered.add(crown)
            if "Sloth" in triggered:
                player.hp += 20
            for timed, duration in (("Diligence", 3), ("Patience", 2)):
                if timed not in current:
                    player.timers.pop(timed, None)
                elif timed in triggered:
                    player.timers[timed] = duration
                    if timed == "Patience":
                        player.patience_start = player.turns + (player is self.active)

    def greed_draws(self, player):
        return "Greed" in self.effects(player) and player.turns % 2 == 0

    def start_turn(self, player):
        opponent = self.opponent(player)
        name = "You" if player is self.you else "Opponent"
        if player.timers.get("Diligence", 0):
            player.hp -= 5
            opponent.hp += 5
            player.timers["Diligence"] -= 1
            self.crown_events.append(f"Diligence: {name} transferred 5 HP.")
            if player.hp <= 0:
                self.losers = ["You" if player is self.you else "CPU"]
                self.phase = "over"
                return False
        effects = self.effects(player)
        if "Humility" in effects:
            self.expose(player, 2, "Humility")
        if "Charity" in effects and player.turns % 2 == 1:
            self.draw(opponent, "rps")
            if opponent is self.cpu:
                self.trim(opponent)
            self.crown_events.append("Charity granted the other side an RPS draw.")
        return True

    def expose(self, target, count, source):
        cards = sample(target.hand, min(count, len(target.hand)))
        if cards and target is self.cpu:
            self.exposed.extend(cards)
        elif cards:
            self.crown_events.append(f"{source}: your opponent saw {', '.join(cards)}.")

    def enter_battle(self, player):
        if self.greed_draws(player):
            self.draw(player, "rps")
        for holder in (self.you, self.cpu):
            if "Lust" in self.effects(holder):
                self.expose(self.opponent(holder), 1, "Lust")

    def patient(self, player):
        return player.turns >= player.patience_start and player.timers.get("Patience", 0) > 0

    def finish_turn(self, player):
        if self.greed_draws(player):
            self.draw(player, "rps")
        if "Gluttony" in self.effects(player) and player.hand:
            self.discard.append(player.hand.pop(randrange(len(player.hand))))
            self.crown_events.append("Gluttony discarded one card.")
        if self.patient(player):
            player.timers["Patience"] -= 1
        self.trim(player)
        player.turns += 1

    def draw_phase(self, player, source):
        extra = "Gluttony" in self.effects(player)
        message = self.draw(player, source)
        if extra or "Gluttony" in self.effects(player):
            self.draw(player, "rps")
        return message

    def legal_cards(self, player):
        restricted = "Chastity" in self.effects(player)
        return [i for i, card in enumerate(player.hand) if not restricted or card != "Wildcard"]

    def can_crown(self, player):
        return self.turn >= 3 and player.turns >= player.crown_ready and bool(
            self.crowns or self.crown_discard
        )

    def draw(self, player, source):
        if source == "crown":
            if not self.can_crown(player):
                raise ValueError("The Crown deck is unavailable.")
            if not self.crowns:
                self.crowns, self.crown_discard = self.crown_discard, []
                shuffle(self.crowns)
            previous = [(holder, self.effects(holder)) for holder in (self.you, self.cpu)]
            crown = self.crowns.pop()
            player.trophies.append(crown)
            self.record_deal(player, "crown", crown)
            player.crown_ready = player.turns + 4
            if len(player.trophies) > 5:
                self.crown_discard.append(player.trophies.pop(0))
            self.activate_crowns(player, crown, previous)
            return f"Drew Crown of {crown}."
        if not self.deck:
            self.deck, self.discard = self.discard, []
            shuffle(self.deck)
        if not self.deck:
            return "The RPS deck is empty."
        card = self.deck.pop()
        player.hand.append(card)
        self.record_deal(player, "rps", card)
        return "Drew an RPS card."

    def record_deal(self, player, source, card):
        recipient = "you" if player is self.you else "cpu"
        self.deals.append({"recipient": recipient, "source": source, "index": len(player.hand) - 1,
                           "card": "Back" if recipient == "cpu" and source == "rps" else card})

    def damage(self, attacker, victim):
        damage = choice((5, 7, 10, 12, 15))
        if "Wrath" in self.effects(attacker):
            damage += 5
        if "Pride" in self.effects(victim):
            damage = max(3, damage - 5)
        victim.hp -= damage
        return damage

    def clash(self, index):
        self.refill_for_battle(self.cpu)
        cpu_choices = self.legal_cards(self.cpu)
        if not cpu_choices:
            raise ValueError("CPU has no cards available for battle.")
        ours = self.you.hand.pop(index)
        theirs = self.cpu.hand.pop(choice(cpu_choices))
        self.reveal = {"you": ours, "cpu": theirs}
        self.discard.extend((ours, theirs))
        self.skips = 0
        self.log = f"{ours} vs. {theirs}. "
        hp_before = {"you": self.you.hp, "cpu": self.cpu.hp}
        winner = None
        if ours == theirs:
            loss = self.damage(self.cpu, self.you)
            cpu_loss = self.damage(self.you, self.cpu)
            self.log += f"Tie. You lose {loss} HP and CPU loses {cpu_loss} HP."
        elif ours == "Wildcard" or BEATS.get(ours) == theirs:
            winner = self.you
            self.log += f"CPU loses {self.damage(self.you, self.cpu)} HP."
        else:
            winner = self.cpu
            self.log += f"You lose {self.damage(self.cpu, self.you)} HP."
        self.reveal["hp_before"] = hp_before
        self.reveal["hp_after"] = {"you": self.you.hp, "cpu": self.cpu.hp}
        if winner is not None and "Kindness" in self.effects(winner):
            self.opponent(winner).hp += 10
            self.crown_events.append("Kindness restored 10 HP to the other side.")
        self.reveal["outcome"] = "tie" if winner is None else "win" if winner is self.you else "loss"
        self.losers = [
            name for name, player in (("You", self.you), ("CPU", self.cpu))
            if player.hp <= 0
        ]
        if self.losers:
            self.phase = "over"
        else:
            if winner is not None and self.earns_bonus(winner):
                if winner is self.you:
                    if winner.turns >= winner.crown_ready:
                        self.phase = "bonus"
                        return
                    self.log += " " + self.bonus(winner, "rps")
                else:
                    self.bonus(winner, "rps")
            self.finish_clash()

    def earns_bonus(self, player):
        return "Temperance" not in self.effects(player) and not (
            player is self.active and self.greed_draws(player)
        )

    def bonus(self, player, source):
        if player.turns < player.crown_ready:
            player.crown_ready -= 1
            return "Crown cooldown reduced by one turn."
        return self.draw(player, source)

    def finish_clash(self):
        if self.active is self.you:
            self.end_your_turn()
        else:
            self.begin_your_turn()

    def trim(self, player):
        while len(player.hand) > 8:
            self.discard.append(player.hand.pop(randrange(len(player.hand))))

    def begin_your_turn(self):
        self.finish_turn(self.cpu)
        self.turn += 1
        self.active = self.you
        if not self.start_turn(self.you):
            return
        if "Greed" in self.effects(self.you) and not self.greed_draws(self.you):
            self.crown_events.append("Greed skipped your draw phase.")
            self.begin_your_battle()
        else:
            self.phase = "draw"

    def begin_your_battle(self):
        self.phase = "battle"
        self.enter_battle(self.you)
        if self.skips >= 2 and not self.patient(self.you):
            self.refill_for_battle(self.you)

    def end_your_turn(self):
        self.finish_turn(self.you)
        self.turn += 1
        self.active = self.cpu
        self.cpu_turn()

    def refill_for_battle(self, player):
        while not self.legal_cards(player) and (self.deck or self.discard):
            self.draw(player, "rps")

    def cpu_turn(self, first=False):
        if not self.start_turn(self.cpu):
            return
        if not first and ("Greed" not in self.effects(self.cpu) or self.greed_draws(self.cpu)):
            source = "crown" if self.can_crown(self.cpu) and randrange(3) == 0 else "rps"
            self.draw_phase(self.cpu, source)
        self.enter_battle(self.cpu)
        blocked = self.patient(self.cpu)
        if blocked or (self.skips < 2 and (not self.legal_cards(self.cpu) or randrange(3) == 0)):
            self.skips += 1
            self.begin_your_turn()
            return
        self.refill_for_battle(self.cpu)
        self.refill_for_battle(self.you)
        if self.legal_cards(self.cpu) and self.legal_cards(self.you):
            self.phase = "defend"
        else:
            self.begin_your_turn()

    def actions(self):
        if self.phase == "over":
            return []
        actions = ["forfeit"]
        if self.phase in ("draw", "bonus"):
            actions.append("rps")
            if self.can_crown(self.you):
                actions.append("crown")
            return actions
        playable = self.legal_cards(self.you)
        blocked = self.phase == "battle" and self.patient(self.you)
        if playable and not blocked:
            actions.append("play")
        if self.phase == "battle" and (self.skips < 2 or not playable or blocked):
            actions.append("skip")
        return actions

    def act(self, action, index):
        if action not in self.actions():
            raise ValueError("That move is unavailable in this phase.")
        self.reveal = None
        self.deals.clear()
        self.crown_events.clear()
        self.exposed.clear()
        if action == "forfeit":
            self.losers = ["You"]
            self.phase = "over"
        elif action == "play":
            if type(index) is not int or index not in self.legal_cards(self.you):
                raise ValueError("Choose a card in your hand.")
            self.clash(index)
        elif action == "skip":
            self.skips += 1
            self.log = "You skipped battle."
            self.end_your_turn()
        elif self.phase == "bonus":
            self.log += " " + self.bonus(self.you, action)
            self.finish_clash()
        else:
            self.log = self.draw_phase(self.you, action)
            self.begin_your_battle()

    def snapshot(self):
        return {
            "hp": self.you.hp, "cpu_hp": self.cpu.hp,
            "hand": self.you.hand, "cpu_cards": len(self.cpu.hand),
            "trophies": self.you.trophies, "cpu_trophies": self.cpu.trophies,
            "rps": len(self.deck), "crowns": len(self.crowns),
            "discard": len(self.discard), "discard_cards": self.discard,
            "discard_crowns": self.crown_discard, "turn": self.turn,
            "time_left": max(0, self.deadline - monotonic()) if self.phase != "over" else None,
            "phase": self.phase, "log": self.log, "losers": self.losers,
            "playable": self.legal_cards(self.you), "exposed": self.exposed,
            "crown_events": self.crown_events, "actions": self.actions(), "reveal": self.reveal, "deals": self.deals,
        }
