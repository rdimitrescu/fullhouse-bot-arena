BOT_NAME = "alex"


def decide(state):
    cards = state["your_cards"]
    owed = state["amount_owed"]
    pot = state["pot"]

    if cards[0][0] == cards[1][0] and cards[0][0] in "AK":
        all_chips = state["your_stack"] + state["your_bet_this_street"]
        return {"action": "raise", "amount": max(min(pot * 3, all_chips), state["min_raise_to"])}

    if state["can_check"]:
        return {"action": "check"}
    if owed < pot * 0.25:
        return {"action": "call"}
    return {"action": "fold"}
