import random
import time
import eval7

# Values we reuse in more than one place
BIG_BLIND = 100
AGGRESSIVE = ("raise", "all_in")
CAUTIOUS = {"fold_pre": 0.6, "raise_pre": 0.15, "fold_post": 0.3, "raise_post": 0.15}
FORCE_LOOSEN_RAISE = 0.08
RAISER_DISCOUNT_MAX = 0.20
PRESSURE_PENALTY = 0.2

# Build the 52 card deck once so the simulations can reuse it
FULL_DECK = [eval7.Card(rank + suit) for rank in "23456789TJQKA" for suit in "cdhs"]

# Our memory between calls, it gets reset when a new match starts
opponent_stats = {}
memory = {"last_hand": -1}


# Keep a value inside the [low, high] range
def clamp(value, low, high):
    return max(low, min(high, value))


# Mix our default guess with what we learned, based on how confident we are
def blend(default_value, learned_value, confidence):
    return default_value * (1 - confidence) + learned_value * confidence


# Rate with fake observations added so a few hands dont swing it too much
def smoothed_rate(count, total, prior, prior_weight):
    return (count + prior * prior_weight) / (total + prior_weight)


# Turn our raw action counts for a bot into fold, raise and bet rates
def get_profile(bot_id):
    c = opponent_stats.get(bot_id, {})

    def rate(hits, chances, prior, weight):
        return smoothed_rate(c.get(hits, 0), c.get(chances, 0), prior, weight)

    hands = c.get("hands", 0)
    return {
        "confidence": hands / (hands + 40),
        "fold_pre": rate("pre_face_fold", "pre_face", 0.7, 10),
        "raise_pre": rate("pre_face_raise", "pre_face", 0.08, 10),
        "pfr": rate("pre_open_raise", "pre_open", 0.25, 10),
        "fold_post": rate("post_face_fold", "post_face", 0.4, 6),
        "raise_post": rate("post_face_raise", "post_face", 0.07, 6),
        "bet_post": rate("post_open_bet", "post_open", 0.33, 6),
    }


# The match runner sends hand_id as "<match>_hNNNN", we take the number at the end
def current_hand_number(state):
    suffix = str(state.get("hand_id", "")).rsplit("_h", 1)[-1]
    return int(suffix) if suffix.isdigit() else 0


# Replay a finished hand from the log and count what each opponent did
def replay_hand(entries, my_bot_id):
    active = set(entry["bot_id"] for entry in entries)
    all_in = set()
    acted = set()
    owes = set()
    street = 0

    for entry in entries:
        bot_id = entry["bot_id"]
        action = entry["action"]

        if bot_id != my_bot_id:
            counts = opponent_stats.setdefault(bot_id, {})
            phase = "pre" if street == 0 else "post"
            facing = bot_id in owes
            key = phase + ("_face" if facing else "_open")
            counts[key] = counts.get(key, 0) + 1
            if facing and action == "fold":
                counts[key + "_fold"] = counts.get(key + "_fold", 0) + 1
            elif action in AGGRESSIVE:
                hit = key + ("_raise" if facing or phase == "pre" else "_bet")
                counts[hit] = counts.get(hit, 0) + 1

        acted.add(bot_id)
        if action == "fold":
            active.discard(bot_id)
        if action in AGGRESSIVE:
            owes = active - all_in - {bot_id}
        if action == "all_in":
            all_in.add(bot_id)
        owes.discard(bot_id)

        # The log has no streets so a street ends when everyone acted and nobody owes chips
        if not owes and (active - all_in) <= acted:
            street += 1
            acted = set()


# Only learn from hands we havent processed yet since the log only keeps the last entries
def learn_from_log(state, my_bot_id):
    hand_now = current_hand_number(state)

    # Hand number went back so a new match started, forget everything
    if hand_now < memory["last_hand"]:
        opponent_stats.clear()
        memory["last_hand"] = -1

    hands = {}
    for entry in state.get("match_action_log") or []:
        hand = entry.get("hand_num")
        if hand is not None and memory["last_hand"] < hand < hand_now:
            hands.setdefault(hand, []).append(entry)

    for hand in sorted(hands):
        for bot_id in {entry["bot_id"] for entry in hands[hand]} - {my_bot_id}:
            counts = opponent_stats.setdefault(bot_id, {})
            counts["hands"] = counts.get("hands", 0) + 1
        replay_hand(hands[hand], my_bot_id)

    memory["last_hand"] = max(memory["last_hand"], hand_now - 1)


# Monte Carlo simulation of how often we win against random hands
def equity(hole, board, opponent_count, time_budget):
    deck = [card for card in FULL_DECK if card not in hole and card not in board]
    cards_needed = 5 - len(board)
    wins = 0.0
    rounds = 0
    deadline = time.time() + time_budget

    while rounds < 3000:
        # Stop early when the time budget runs out
        if rounds % 50 == 0 and time.time() > deadline:
            break

        random.shuffle(deck)
        position = 2 * opponent_count
        full_board = board + deck[position:position + cards_needed]
        my_score = eval7.evaluate(hole + full_board)
        scores = [eval7.evaluate(deck[2 * i:2 * i + 2] + full_board) for i in range(opponent_count)]
        best_score = max(scores, default=-1)

        if my_score > best_score:
            wins += 1
        elif my_score == best_score:
            wins += 1 / (scores.count(best_score) + 1)

        rounds += 1

    return wins / max(rounds, 1)


# Quick formula for our heads-up equity against a random hand (22 ~0.50, AA ~0.85)
def preflop_strength(hole):
    # Ranks go from 0 (deuce) to 12 (ace)
    high = max(hole[0].rank, hole[1].rank)
    low = min(hole[0].rank, hole[1].rank)

    if high == low:
        return 0.50 + 0.35 * high / 12

    gap_penalty = 0.01 * min(high - low - 1, 4)
    suited_bonus = 0.03 if hole[0].suit == hole[1].suit else 0
    return 0.27 + 0.025 * high + 0.008 * low - gap_penalty + suited_bonus


# Make sure the raise is legal, if it is bigger than our stack we just go all in
def raise_to(state, total):
    most_we_can_bet = state["your_stack"] + state.get("your_bet_this_street", 0)
    total = int(max(total, state["min_raise_to"]))

    if total >= most_we_can_bet:
        return {"action": "all_in"}
    return {"action": "raise", "amount": total}


# Bet size as a fraction of the pot after we call what we owe
def pot_raise_total(state, pot_fraction):
    owed = state["amount_owed"]
    after_call = state.get("your_bet_this_street", 0) + owed
    return after_call + pot_fraction * (state["pot"] + owed)


# Check when it is free, otherwise fold
def check_or_fold(state):
    return {"action": "check" if state.get("can_check") else "fold"}


# Extra equity we need on top of pot odds, it gets smaller as we learn the table
def call_margin(confidence, force):
    return blend(0.10, 0.02, (confidence + force) / 2)


# Count how many times opponents raised after we put chips in this hand
def raises_against_me(state):
    my_seat = state.get("seat_to_act")
    involved = False
    count = 0

    for entry in state.get("action_log", []):
        if entry.get("seat") == my_seat:
            if entry.get("action") in ("call", "raise", "all_in"):
                involved = True
        elif involved and entry.get("action") in AGGRESSIVE:
            count += 1

    return count


# Chance that everyone folds and chance that someone re-raises our bet
def responses(profiles, street, force):
    fold_chance = 1.0
    nobody_raises = 1.0
    for profile in profiles:
        fold_key, raise_key = "fold_" + street, "raise_" + street
        # Good news about a bot comes in slowly with force, bad news is trusted right away
        fold_chance *= min(profile[fold_key], blend(CAUTIOUS[fold_key], profile[fold_key], force))
        nobody_raises *= 1 - max(profile[raise_key], blend(CAUTIOUS[raise_key], profile[raise_key], force))
    reraise_chance = min(1 - nobody_raises, 1 - fold_chance)
    return fold_chance, reraise_chance


# Expected chips from betting, counting the chance they fold, call or re-raise
def aggression_ev(state, total, fold_chance, reraise_chance, equity_when_called):
    risk = min(total, state["your_stack"] + state.get("your_bet_this_street", 0)) - state.get("your_bet_this_street", 0)
    pot = state["pot"]
    call_chance = 1 - fold_chance - reraise_chance
    called_ev = equity_when_called * (pot + 2 * risk) - risk
    # If they re-raise we fold and lose our bet
    return fold_chance * pot + call_chance * called_ev - reraise_chance * risk


# Preflop play, steal or 3-bet when the table folds enough
def play_preflop(state, profiles, force, bettor):
    strength = preflop_strength([eval7.Card(card) for card in state["your_cards"]])
    owed = state["amount_owed"]
    pot = state["pot"]
    caution = (1 - force) * 0.1 * pot
    fold_chance, reraise_chance = responses(profiles, "pre", force)

    # Nobody raised yet so we try to open or steal
    if state["current_bet"] <= BIG_BLIND:
        total = BIG_BLIND * 3
        steal_ev = aggression_ev(state, total, fold_chance, reraise_chance, strength - 0.08)
        passive_ev = 0.5 * strength * pot if state.get("can_check") else 0

        if strength >= 0.66 - FORCE_LOOSEN_RAISE * force or steal_ev > passive_ev + caution:
            return raise_to(state, total)

        return check_or_fold(state)

    # Facing a raise we respect tight raisers more than maniacs
    raiser = get_profile(bettor["bot_id"] if bettor else None)
    learned_discount = clamp(RAISER_DISCOUNT_MAX - 0.45 * (raiser["pfr"] - 0.10), 0.02, RAISER_DISCOUNT_MAX)
    adjusted = strength - blend(0.12, learned_discount, raiser["confidence"])
    pot_odds = owed / (pot + owed)
    first_raise = state.get("your_bet_this_street", 0) <= BIG_BLIND

    can_call = adjusted >= 0.49 - 0.04 * force and adjusted >= pot_odds + call_margin(raiser["confidence"], force)
    call_ev = adjusted * (pot + owed) - owed if can_call else 0

    if first_raise:
        total = state["current_bet"] * 3
        three_bet_ev = aggression_ev(state, total, fold_chance, reraise_chance, adjusted - 0.05)
        if adjusted >= 0.72 - FORCE_LOOSEN_RAISE * force or three_bet_ev > max(0, call_ev) + caution:
            return raise_to(state, total)

    if can_call:
        return {"action": "call"}

    return check_or_fold(state)


# Postflop play, pick check, bet, call, raise or fold by expected value
def play_postflop(state, opponents, profiles, force, bettor):
    hole = [eval7.Card(card) for card in state["your_cards"]]
    board = [eval7.Card(card) for card in state["community_cards"]]
    owed = state["amount_owed"]
    pot = state["pot"]
    we_got_raised = state.get("your_bet_this_street", 0) > 0
    pressure = raises_against_me(state)
    caution = (1 - force) * 0.05 * pot

    # Lower our equity based on how often the bettor usually bets
    range_penalty = 0
    for index in range(len(opponents)):
        profile = profiles[index]
        if opponents[index] is bettor or opponents[index].get("is_all_in"):
            showing = profile["raise_post"] * 3 if we_got_raised else profile["bet_post"] * 1.2
            fraction = clamp(showing, 0.1, 0.9)
        else:
            fraction = 0.6
        range_penalty = max(range_penalty, 0.25 * (1 - fraction))

    opponent_count = len(opponents)
    win_chance = equity(hole, board, opponent_count, 0.4) - range_penalty
    fold_chance, reraise_chance = responses(profiles, "post", force)
    average_fold = sum(profile["fold_post"] for profile in profiles) / max(1, len(profiles))
    equity_when_called = win_chance - 0.2 * average_fold

    if owed > 0:
        bettor_profile = get_profile(bettor["bot_id"] if bettor else None)
        # Every raise after we put chips in means they probably have it
        win_chance -= PRESSURE_PENALTY * pressure * (1 - bettor_profile["bet_post"])
        equity_when_called -= PRESSURE_PENALTY * pressure * (1 - bettor_profile["bet_post"])

        pot_odds = owed / (pot + owed)
        commitment = min(1.0, owed / max(1, state["your_stack"]))
        can_call = win_chance >= pot_odds + call_margin(bettor_profile["confidence"], force) + 0.15 * commitment
        call_ev = win_chance * (pot + owed) - owed if can_call else 0

        if not we_got_raised:
            total = pot_raise_total(state, 0.75)
            raise_ev = aggression_ev(state, total, fold_chance * 0.6, reraise_chance, equity_when_called)
            if raise_ev > max(0, call_ev) + caution:
                return raise_to(state, total)

        if can_call:
            return {"action": "call"}

        return {"action": "fold"}

    if pressure:
        equity_when_called -= PRESSURE_PENALTY * pressure

    check_ev = max(0, win_chance) * pot
    best_total, best_ev = None, check_ev + caution
    for size in (0.5, 0.8):
        total = pot_raise_total(state, size)
        bet_ev = aggression_ev(state, total, fold_chance, reraise_chance, equity_when_called)
        if bet_ev > best_ev:
            best_total, best_ev = total, bet_ev

    if best_total is not None:
        return raise_to(state, best_total)

    return {"action": "check"}


# Main entry point, learn from the log then pick preflop or postflop play
def decide(state):
    try:
        if state.get("type") == "warmup":
            return {"action": "check"}

        players = state.get("players") or []
        my_seat = state.get("seat_to_act")
        my_bot_id = next((p["bot_id"] for p in players if p["seat"] == my_seat), None)
        learn_from_log(state, my_bot_id)

        opponents = [p for p in players if p["seat"] != my_seat and not p.get("is_folded")]
        profiles = [get_profile(p["bot_id"]) for p in opponents]
        table_confidence = sum(p["confidence"] for p in profiles) / len(profiles) if profiles else 0

        progress = clamp(current_hand_number(state) / 300, 0, 1)
        # Force goes from 0 to 1 with match progress and how well we know the table
        force = (progress + table_confidence) / 2

        bettor = None
        if state["amount_owed"] > 0:
            bettor = next((p for p in opponents if p.get("bet_this_street") == state["current_bet"]), None)

        if state["street"] == "preflop":
            return play_preflop(state, profiles, force, bettor)

        return play_postflop(state, opponents, profiles, force, bettor)

    except Exception:
        return check_or_fold(state)
