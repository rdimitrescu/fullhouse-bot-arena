import random
import time

import eval7

BOT_NAME = "alex"

RANKS = "23456789TJQKA"
BB = 100


def expand(spec):
    """'77+ ATs+ KQo' -> set of hand classes like {'77', 'ATs', 'KQo'}."""
    hands = set()
    for tok in spec.split():
        plus = tok.endswith("+")
        tok = tok.rstrip("+")
        hi, lo = tok[0], tok[1]
        if hi == lo:
            top = "A" if plus else hi
            for r in RANKS[RANKS.index(hi):RANKS.index(top) + 1]:
                hands.add(r + r)
        else:
            top = RANKS[RANKS.index(hi) - 1] if plus else lo
            for r in RANKS[RANKS.index(lo):RANKS.index(top) + 1]:
                hands.add(hi + r + tok[2])
    return hands


OPEN = {
    "UTG": expand("66+ A9s+ KTs+ QTs+ JTs ATo+ KQo"),
    "MP": expand("55+ A7s+ A5s A4s K9s+ Q9s+ J9s+ T9s 98s ATo+ KJo+"),
    "CO": expand("33+ A2s+ K8s+ Q9s+ J9s+ T8s+ 98s 87s 76s A8o+ KTo+ QTo+ JTo"),
    "BTN": expand("22+ A2s+ K5s+ Q7s+ J7s+ T7s+ 97s+ 86s+ 75s+ 65s 54s A2o+ K9o+ Q9o+ J9o+ T9o"),
    "SB": expand("22+ A2s+ K8s+ Q9s+ J9s+ T8s+ 98s 87s 76s A7o+ KTo+ QTo+ JTo"),
}
THREE_BET = expand("QQ+ AKs AKo")
CALL = expand("22+ ATs+ KJs+ QJs JTs T9s AQo")
BB_DEFEND = CALL | expand("A2s+ K9s+ Q9s+ J9s+ 98s 87s 76s ATo+ KJo+ QJo")
FOUR_BET = expand("KK+")
CALL_THREE_BET = expand("QQ AKs AKo")


def hand_class(cards):
    a, b = sorted(cards, key=lambda c: RANKS.index(c[0]), reverse=True)
    if a[0] == b[0]:
        return a[0] + b[0]
    return a[0] + b[0] + ("s" if a[1] == b[1] else "o")


def position(state):
    log = state["action_log"]
    n = len(state["players"])
    seat = state["seat_to_act"]
    sb = next((a["seat"] for a in log if a["action"] == "small_blind"), None)
    bb = next((a["seat"] for a in log if a["action"] == "big_blind"), None)
    if sb is None:
        return "MP"
    if seat == sb:
        return "SB"
    if seat == bb:
        return "BB"
    dealer = sb if n == 2 else (sb - 1) % n
    return ["BTN", "CO", "MP", "UTG", "UTG", "UTG"][(dealer - seat) % n]


def raise_to(state, amount):
    max_total = state["your_stack"] + state["your_bet_this_street"]
    if amount >= max_total:
        return {"action": "all_in"}
    return {"action": "raise", "amount": max(int(amount), state["min_raise_to"])}


def preflop(state):
    hand = hand_class(state["your_cards"])
    pos = position(state)
    log = state["action_log"]
    raises = sum(a["action"] in ("raise", "all_in") for a in log)
    limpers = sum(a["action"] == "call" for a in log)

    if raises == 0:
        if hand in OPEN["UTG" if pos == "BB" else pos]:
            return raise_to(state, 2.5 * BB + limpers * BB)
        return {"action": "check"} if state["can_check"] else {"action": "fold"}

    if raises == 1:
        if hand in THREE_BET:
            return raise_to(state, 3 * state["current_bet"])
        cheap = state["amount_owed"] <= 4 * BB
        defend = BB_DEFEND if pos == "BB" else CALL
        if cheap and hand in defend:
            return {"action": "call"}
        return {"action": "fold"}

    if hand in FOUR_BET:
        return {"action": "all_in"}
    if hand in CALL_THREE_BET:
        return {"action": "call"}
    return {"action": "fold"}


# All 169 hand classes, strongest first (equity vs one random hand, precomputed).
HAND_ORDER = """
    AA KK QQ JJ TT 99 88 AKs AQs AJs 77 AKo ATs AQo AJo KQs A9s 66 ATo KJs A8s KTs A7s
    KQo A5s KJo K9s QJs A9o 55 KTo A6s A8o A4s QTs A7o QJo K9o A5o A3s A6o K8s QTo K7s
    44 Q9s JTs A2s K8o A3o A4o Q8s K6s J9s K5s Q9o JTo A2o K4s K7o K6o 33 Q7s T9s J9o
    J8s K3s K5o K2s Q6s Q8o Q5s T8s K4o Q4s J7s Q7o Q6o Q3s J8o T7s 98s K3o T9o K2o J6s
    J5s 22 Q2s T8o 97s Q5o Q4o J7o T6s J4s T7o 87s Q3o J6o 98o J3s 96s T5s J5o J2s Q2o
    86s T4s T6o 95s 87o J4o 97o T3s 76s J3o T2s 96o J2o 85s T4o T5o 94s 75s 86o 93s 95o
    65s 84s T3o 74s 92s 76o T2o 54s 85o 64s 83s 82s 75o 94o 73s 63s 84o 65o 53s 92o 93o
    43s 54o 74o 64o 72s 52s 83o 62s 42s 82o 63o 73o 32s 53o 43o 52o 72o 62o 42o 32o
""".split()


def preflop_top():
    """Share of starting hands at least as strong as each hand class."""
    top, seen = {}, 0
    for cls in HAND_ORDER:
        seen += 6 if len(cls) == 2 else 4 if cls[2] == "s" else 12
        top[cls] = seen / 1326
    return top


PREFLOP_TOP = preflop_top()


def split_streets(log, n):
    """The engine log has no street markers: a street ends once every player
    still able to act has acted since the last raise."""
    streets = [[]]
    bet, acted, out = 0, set(), set()
    for a in log:
        streets[-1].append(a)
        act, seat = a["action"], a["seat"]
        if act in ("small_blind", "big_blind"):
            bet = max(bet, a["amount"])
            continue
        if act in ("raise", "all_in") and a["amount"] > bet:
            bet, acted = a["amount"], {seat}
        else:
            acted.add(seat)
        if act in ("fold", "all_in"):
            out.add(seat)
        active = set(range(n)) - out
        if active <= acted:
            streets.append([])
            bet, acted = 0, set()
    return streets


def opponent_range(seat, streets):
    """(top share of preflop hands, top share of hands on this board) for a seat."""
    pre, post = streets[0], streets[1:]
    raises = [a for a in pre if a["action"] in ("raise", "all_in")]
    own = [i for i, a in enumerate(raises) if a["seat"] == seat]
    if own and own[-1] > 0:
        top_pre = 0.07
    elif own:
        top_pre = 0.2
    elif raises and any(a["seat"] == seat and a["action"] == "call" for a in pre):
        top_pre = 0.35
    else:
        top_pre = 1.0
    bets = sum(a["seat"] == seat and a["action"] in ("raise", "all_in") for st in post for a in st)
    calls = sum(a["seat"] == seat and a["action"] == "call" for st in post for a in st)
    top_post = 0.2 if bets >= 2 else 0.4 if bets == 1 else 0.6 if calls else 1.0
    return top_pre, top_post


def candidates(dead, board, top_pre, top_post):
    deck = [c for c in eval7.Deck().cards if c not in dead]
    hands = [(c1, c2) for i, c1 in enumerate(deck) for c2 in deck[i + 1:]
             if PREFLOP_TOP[hand_class([str(c1), str(c2)])] <= top_pre]
    if board and top_post < 1.0:
        scored = sorted(hands, key=lambda h: eval7.evaluate(list(h) + board), reverse=True)
        hands = scored[:max(1, int(len(scored) * top_post))]
    return hands


def equity(cards, board, ranges, sims=1000, budget=0.5):
    mine = [eval7.Card(c) for c in cards]
    known = [eval7.Card(c) for c in board]
    deck = [c for c in eval7.Deck().cards if c not in mine + known]
    pools = [candidates(mine + known, known, *r) or [tuple(deck[:2])] for r in ranges]
    need = 5 - len(known)
    wins, done = 0.0, 0
    deadline = time.time() + budget
    while done < sims and time.time() < deadline:
        used = set()
        opp = []
        for pool in pools:
            h = random.choice(pool)
            if h[0] in used or h[1] in used:
                break
            used.update(h)
            opp.append(list(h))
        else:
            full = known + random.sample([c for c in deck if c not in used], need)
            me = eval7.evaluate(mine + full)
            best = max(eval7.evaluate(h + full) for h in opp)
            wins += 1 if me > best else 0.5 if me == best else 0
            done += 1
    return wins / max(done, 1)


VALUE = {1: 0.65, 2: 0.55, 3: 0.5}
RAISE = 0.8
SURCHARGE = 0.1
raised_preflop = set()


def postflop(state):
    me = state["seat_to_act"]
    others = [p["seat"] for p in state["players"] if p["seat"] != me and not p["is_folded"]]
    opponents = max(1, len(others))
    streets = split_streets(state["action_log"], len(state["players"]))
    ranges = [opponent_range(seat, streets) for seat in others] or [(1.0, 1.0)]
    eq = equity(state["your_cards"], state["community_cards"], ranges)
    pot = state["pot"]
    owed = state["amount_owed"]

    if owed == 0:
        if eq > VALUE[min(opponents, 3)]:
            return raise_to(state, pot * 2 / 3)
        cbet = state["street"] == "flop" and state["hand_id"] in raised_preflop and opponents == 1
        if cbet:
            return raise_to(state, pot / 2)
        return {"action": "check"}

    if eq > RAISE and state["your_bet_this_street"] == 0:
        return raise_to(state, 3 * state["current_bet"])
    needed = owed / (pot + owed) + SURCHARGE * owed / pot
    if eq > needed:
        return {"action": "call"}
    return {"action": "fold"}


def decide(state):
    if state["street"] != "preflop":
        return postflop(state)
    action = preflop(state)
    if action["action"] in ("raise", "all_in"):
        raised_preflop.add(state["hand_id"])
    return action
