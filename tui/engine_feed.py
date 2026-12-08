import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine.game import PokerEngine, STARTING_STACK
from sandbox.match import BotProcess, _inject_match_log
from tui.stats import Stats

VERBS = {"fold": "folds", "check": "checks", "call": "calls", "raise": "raises to",
         "all_in": "all-in", "small_blind": "posts SB", "big_blind": "posts BB"}


def bot_name(path, taken):
    p = Path(path)
    base = p.parent.name if p.name == "bot.py" else p.stem
    name, n = base, 2
    while name in taken:
        name, n = f"{base}_{n}", n + 1
    return name


def won(winners):
    totals = {}
    for w in winners:
        totals[w["bot_id"]] = totals.get(w["bot_id"], 0) + w["amount"]
    return totals


class MatchFeed:
    """Plays a real match and yields one table snapshot per decision, plus one at the end of each hand."""

    def __init__(self, bot_paths, n_hands=400, seed=None):
        self.names = []
        for path in bot_paths:
            self.names.append(bot_name(path, self.names))
        self.paths = dict(zip(self.names, bot_paths))
        self.n_hands, self.seed = n_hands, seed
        self.stats = Stats(self.names)
        self.stopped = False

    def stop(self):
        self.stopped = True

    def __iter__(self):
        procs = {name: BotProcess(name, path) for name, path in self.paths.items()}
        stacks = dict.fromkeys(self.names, STARTING_STACK)
        match_log = []
        try:
            for p in procs.values():
                p.warmup()
            for hand in range(self.n_hands):
                alive = [b for b in self.names if stacks[b] > 0]
                if len(alive) < 2 or self.stopped:
                    break
                engine = PokerEngine(
                    hand_id=f"tui_h{hand:04d}",
                    bot_ids=alive,
                    dealer_seat=hand % len(alive),
                    starting_stacks={b: stacks[b] for b in alive},
                    seed=self.seed * 1000003 + hand if self.seed is not None else None,
                )
                result = yield from self._play(engine, procs, alive, match_log, hand)
                stacks.update(result["final_stacks"])
        finally:
            for p in procs.values():
                p.stop()

    def _play(self, engine, procs, alive, match_log, hand):
        state = _inject_match_log(engine.start_hand(), match_log)
        log, last, seen = [], {}, 0
        while True:
            seen = self._read_events(engine.events, seen, log, last)
            if state["type"] != "action_request":
                break
            seat = state["seat_to_act"]
            yield self._snapshot(engine, hand, log, last, active=seat)
            action = procs[alive[seat]].act(state)
            match_log.append({"hand_num": hand, "seat": seat, "bot_id": alive[seat],
                              "action": action.get("action"), "amount": action.get("amount")})
            state = _inject_match_log(engine.apply_action(seat, action), match_log)

        self.stats.add_hand(state["events"], state["final_stacks"])
        totals = won(state["winners"])
        yield self._snapshot(engine, hand, log, last, winner=max(totals, key=totals.get), street="showdown")
        return state

    def _read_events(self, events, seen, log, last):
        for e in events[seen:]:
            kind = e["type"]
            if kind == "street_start":
                if e["street"] == "preflop":
                    log.insert(0, "--- PREFLOP ---")
                else:
                    for name, text in list(last.items()):
                        if text != "folds":
                            last[name] = ""
                    log.append(f"--- {e['street'].upper()} {' '.join(e['community_cards'])} ---")
            elif kind in ("blind", "action"):
                text = VERBS[e["action"]]
                if e["amount"] and e["action"] != "fold":
                    text += f" {e['amount']}"
                last[e["bot_id"]] = text
                log.append(f"{e['bot_id']} {text}")
            elif kind == "showdown":
                log.append(f"--- SHOWDOWN {' '.join(e['community_cards'])} ---")
                for name, cards in e["revealed"].items():
                    log.append(f"{name} shows {' '.join(cards)} ({e['hand_strengths'][name]})")
                for name, amount in won(e["winners"]).items():
                    log.append(f"{name} wins {amount}")
            elif kind == "uncontested_win":
                log.append(f"{e['bot_id']} wins {e['amount']}")
        return len(events)

    def _snapshot(self, engine, hand, log, last, active=None, winner=None, street=None):
        seats = {p.bot_id: p for p in engine.players}
        players = []
        for name in self.names:
            p = seats.get(name)
            if p is None:
                players.append({"name": name, "stack": 0, "cards": [], "folded": True, "last": "busted"})
            else:
                players.append({"name": name, "stack": p.stack, "cards": [str(c) for c in p.hole_cards],
                                "folded": p.is_folded, "last": last.get(name, "")})
        return {
            "hand": hand,
            "street": street or engine.street,
            "pot": 0 if winner else engine.pot,
            "board": [str(c) for c in engine.community_cards],
            "players": players,
            "active": self.names.index(engine.players[active].bot_id) if active is not None else None,
            "winner": self.names.index(winner) if winner else None,
            "log": list(log),
        }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("bots", nargs="+")
    parser.add_argument("--hands", type=int, default=3)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    feed = MatchFeed(args.bots, args.hands, args.seed)
    for snap in feed:
        if snap["winner"] is not None:
            print(f"\n=== hand {snap['hand']} ===")
            print("\n".join(snap["log"]))
            for name, row in feed.stats.table().items():
                print(f"  {name:14} {row}")
