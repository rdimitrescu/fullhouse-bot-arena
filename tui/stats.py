from engine.game import STARTING_STACK


class Stats:
    def __init__(self, names):
        self.rows = {n: {"hands": 0, "vpip": 0, "pfr": 0, "flop": 0, "aggr": 0, "calls": 0, "chips": 0} for n in names}

    def add_hand(self, events, final_stacks):
        vpip, pfr, folded_pre = set(), set(), set()
        reached_flop = False
        for e in events:
            if e["type"] == "street_start" and e["street"] == "flop":
                reached_flop = True
            if e["type"] != "action":
                continue
            name, act = e["bot_id"], e["action"]
            aggressive = act in ("raise", "all_in")
            if e["street"] == "preflop":
                if act != "fold" and act != "check":
                    vpip.add(name)
                if aggressive:
                    pfr.add(name)
                if act == "fold":
                    folded_pre.add(name)
            elif aggressive:
                self.rows[name]["aggr"] += 1
            elif act == "call":
                self.rows[name]["calls"] += 1

        for name, stack in final_stacks.items():
            row = self.rows[name]
            row["hands"] += 1
            row["vpip"] += name in vpip
            row["pfr"] += name in pfr
            row["flop"] += reached_flop and name not in folded_pre
            row["chips"] = stack - STARTING_STACK

    def table(self):
        out = {}
        for name, r in self.rows.items():
            hands = r["hands"] or 1
            out[name] = {
                "hands": r["hands"],
                "vpip": round(100 * r["vpip"] / hands, 1),
                "pfr": round(100 * r["pfr"] / hands, 1),
                "flop": round(100 * r["flop"] / hands, 1),
                "af": round(r["aggr"] / r["calls"], 1) if r["calls"] else float(r["aggr"]),
                "chips": r["chips"],
            }
        return out
