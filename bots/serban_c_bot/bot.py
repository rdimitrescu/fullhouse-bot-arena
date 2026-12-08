
import random
import eval7

BOT_NAME = "SerbanBot"

# culori si carti
RANKS = "23456789TJQKA"
SUITS = "shdc"

NUM_SIMULATIONS = 500

# Pragurile de decizie ale botului.
# Equity = procentul de simulari Monte Carlo castigate (0.65 = 65%)
# peste 65% -> raise (mana foarte buna)
PREFLOP_RAISE_EQUITY = 0.65
# intre 55% si 65% -> call (mana cat de cat buna)
PREFLOP_CALL_EQUITY = 0.55

# Dupa Flop: 
# peste 75% -> raise (oricat a pariat cienba)
POSTFLOP_RAISE_EQUITY = 0.75
# peste 55% -> pariu mic daca nimeni n-a pariat
POSTFLOP_BET_EQUITY = 0.55

# Cat parieaza botul postflop, ca fractiune din pot (0.75 = 75% din pot).
# La pariul mic se foloseste jumatate din valoare (37.5% din pot).
BET_SIZE = 0.75


# evalueaza mana si apoi face un scor maxim cu
# cartile de pe masa
def evaluate_hand(player_cards, board_cards):
    # lista goala la inceput
    cards = []
    for card in player_cards:
        # evaluam cartile
        cards.append(eval7.Card(card))
    for card in board_cards:
        # adaugam si cartile de pe board
        cards.append(eval7.Card(card))
    # eval7.Card transfoema din text in obiect eval7
    score = eval7.evaluate(cards)
    # returnam score-ul: un int care zice cat de buna e mana noastra
    # dupa regulile generale din poker
    return score


# construim pachetul de carti ramase: ce nu e pe masa si ce nu e in 
# mana noastra, inseamna ca e in pachet
def build_deck(my_cards, board_cards):
    deck = []
    for rank in RANKS:
        for suit in SUITS:
            card = rank + suit
            # cautam in lista de my_cards si board_cards card-ul curent
            if card not in my_cards and card not in board_cards:
                deck.append(card)
    return deck


# Calculeaza probabilitatea de castig din NUM_SIMULATIONS (500 simulari)
# cu carti alese aleator pentru restul de carti de pe board
# si cele din mana adversarilor
def estimate_equity(my_cards, board_cards, num_opponents):
    if num_opponents < 1:
        num_opponents = 1

    # deck tine string-uri
    deck = build_deck(my_cards, board_cards)
    wins = 0

    for _ in range(NUM_SIMULATIONS):
        # amestecam cartile si incepem simularea
        random.shuffle(deck)
        position = 0

        # aici impartim cartile adversarilor
        opponents_hands = []
        for _ in range(num_opponents):
            hand = [deck[position], deck[position + 1]]
            opponents_hands.append(hand)
            position = position + 2

        # punem cartile ce mai trebuie pana la 5 pe masa. Astfel vom
        # face predictii pe orice outcome cu cartile de pana acum + ce mai
        # poate urma
        full_board = []
        for card in board_cards:
            full_board.append(card)
        while len(full_board) < 5:
            full_board.append(deck[position])
            position = position + 1

        # calculam scorul meu, folosind functia de mai sus
        my_score = evaluate_hand(my_cards, full_board)
        best_opponent_score = 0
        for hand in opponents_hands:
            # calculam scorul maxim cel mai bun al unui alt adversar
            opponent_score = evaluate_hand(hand, full_board)
            if opponent_score > best_opponent_score:
                best_opponent_score = opponent_score

        # calculam castigul. Daca e la fel, crestem doar cu jumatate, daca e mai bun
        # total crestem cu 1
        if my_score > best_opponent_score:
            wins = wins + 1
        elif my_score == best_opponent_score:
            wins = wins + 0.5
        # Daca nu avem scorul mai mare sau egal, nu adaugam nimic in wins

    # Equity-ul e ponderea: in cate cazuri castig din totalul de cazuri,
    # e o probabilitate
    equity = wins / NUM_SIMULATIONS
    return equity

# Ce e "state" si la ce il folosim
#
# La fiecare decizie, engine-ul apeleaza decide(state). "state" este un
# dictionar cu situatia jocului din perspectiva botului nostru.
#
# Documentatia oficiala: bots/template/bot.py, docstring-ul functiei decide()
# 
# In codul meu:
# 1. "street" = "preflop" / "flop" / "turn" / "river"
# 2. "your_cards" = cele 2 carti ale noastre, de exemplu ["As", "Kh"]
# 3. "community_cards" = cartile de pe masa (0, 3, 4 sau 5)
# 4. pot = jetoanele din pot (pe masa)
# 5. "amount_owed" = cat trebuie sa platim ca sa facem call
# 6. "can_check" = True daca nu avem nimic de platit
# 7. "current_bet" = cel mai mare pariu curent
# 8. "min_raise_to" = raise-ul minim permis (suma totala)
# 9. "your_stack" = banii nostri ramasi 
# 10. "your_bet_this_street" = cat am pus deja pe runda curenta de pariuri
# 11. "seat_to_act" = locul nostru la masa
# 12. "players" =lista cu toti jucatorii


# Calculam numarul de adversari
def count_opponents(state):
    my_seat = state["seat_to_act"]
    count = 0
    for player in state["players"]:
        if player["seat"] != my_seat:
            # Daca player-ul nu a dat fold
            if player["is_folded"] == False:
                count = count + 1
    return count


# Calculeaza pot odds (adica daca merita sau nu sa ma arunc, ce equity trebuie
# sa am cel putin ca sa merite)
# Formula = cat platesc / (pot + cat platesc).
def get_pot_odds(state):
    amount_to_pay = state["amount_owed"]
    pot = state["pot"]
    if amount_to_pay == 0:
        return 0
    # cat trebuie sa castig ca sa nu pierd
    pot_odds = amount_to_pay / (pot + amount_to_pay)
    return pot_odds


# Verificam daca putem sa dam check si dam daca avem cum, daca nu fold
def check_or_fold(state):
    if state["can_check"] == True:
        # Returnam un dictionar fiindca asta trebuie sa primeasca engine-ul
        # (documentatie: bots/template/bot.py - linia 49)
        return {"action": "check"}
    else:
        return {"action": "fold"}


# Verificam daca putem sa dam check si daca nu, dam call, nu fold ca mai sus
def check_or_call(state):
    if state["can_check"] == True:
        return {"action": "check"}
    else:
        return {"action": "call"}


# Anuntam cu cat vrem sa marim si vedem daca putem face asta. Nu vom schimba
# nimic in "your_stack", asta face engine-ul(engine/game.py - linia 344)
def make_raise(state, raise_to):
    # calculam tot ce ne-a mai ramas: ce avem deja pe masa runda asta
    # + ce avem deoparte
    max_total = state["your_stack"] + state["your_bet_this_street"]

    # Daca vrem sa dam raise la ceva mai mic decat raise-ul minim curent
    # egalam raise_to cu raise-ul minim impus de mana curenta
    if raise_to < state["min_raise_to"]:
        raise_to = state["min_raise_to"]

    # Validam raise_to cu ce jetoane mai avem noi. Daca e mai mare decat
    # ce avem noi ramas, dam all in
    if raise_to >= max_total:
        return {"action": "all_in"}

    return {"action": "raise", "amount": int(raise_to)}


# Luam decizia pe care vrem sa o facem inainte de a vedea primele 3 carti
# in functie de ce ne zice equity-ul calculat
def preflop_decision(state):
    my_cards = state["your_cards"]

    # Calculam probabilitatea de castig cu cartile din mana si
    # equity-ul minim necesar ca un call sa fie profitabil (pot odds)
    equity = estimate_equity(my_cards, [], 1)
    pot_odds = get_pot_odds(state)

    # Daca avem mai mult decat boundary-ul impus de noi pentru raise,
    # marim de 3 ori miza curenta (regula din Poker in general)
    if equity >= PREFLOP_RAISE_EQUITY:
        raise_to = state["current_bet"] * 3
        return make_raise(state, raise_to)

    # Daca avem mai mult sau egal cu boundary-ul impus de noi pentru call
    # si e profitabil sa intram, dam check sau call
    if equity >= PREFLOP_CALL_EQUITY and equity > pot_odds:
        return check_or_call(state)

    # Daca nu sunt indeplinite niciuna din conditii, nu avem o mana asa buna,
    # asa ca iesim sau dam check daca nu costa nimic
    return check_or_fold(state)


# Vedem ce facem cand avem 3,4,5 carti pe masa
def postflop_decision(state):
    my_cards = state["your_cards"]
    board_cards = state["community_cards"]
    pot = state["pot"]

    num_opponents = count_opponents(state)
    equity = estimate_equity(my_cards, board_cards, num_opponents)
    pot_odds = get_pot_odds(state)

    # Daca avem posibilitate mai mare de castig decat limita impisa,
    # marim cu BET_SIZE (impus de noi)
    if equity >= POSTFLOP_RAISE_EQUITY:
        raise_to = state["current_bet"] + pot * BET_SIZE
        return make_raise(state, raise_to)

    # Daca nu a marit nimeni si avem un equity destul de bun,
    # marim cu jumatate din BET_SIZE, daca nu, check
    if state["can_check"] == True:
        if equity >= POSTFLOP_BET_EQUITY:
            raise_to = pot * BET_SIZE / 2
            return make_raise(state, raise_to)
        return {"action": "check"}

    # Daca cineva a pariat si equity e mai mare decat pot odds,
    # call-ul e profitabil pe termen lung, asa ca platim
    if equity > pot_odds:
        return {"action": "call"}

    # Daca niciuna de mai sus, fold
    return {"action": "fold"}


# Functie ce decide ce facem la pasul curent
def decide(state):
    # Daca suntem in perioada de warmup data de engine (perioada de 30s in care unii
    # boti pot incarca fisiere mai mari sau retele neuronale, dam check)
    if state.get("type") == "warmup":
        return {"action": "check"}

    # Decidem apoi ce facem in functie de stadiul turei
    if state["street"] == "preflop":
        return preflop_decision(state)
    else:
        return postflop_decision(state)
