# Fullhouse Bot Arena

Project meant for the Python elective made by Dimitrescu Robert, Lacatus Tudor Alexandru and Ciumacencu Serban: no limit texas holdem poker bots + and matchup arenta for the [Fullhouse Hackathon](https://github.com/mbatv/fullhouse-engine).

Repo: https://github.com/rdimitrescu/fullhouse-bot-arena

## Technologies

- Python 3.10
- eval7 (hand evaluation, Monte Carlo)
- numpy, scipy, treys, scikit-learn (allowed in the bot sandbox)
- Flask for the web demo
- Textual and Rich for the terminal interface
- pytest
- Docker for the sandbox
- Make

## How to run

Needs Python 3.10, eval7 doesn't compile on newer versions.

```bash
python3.10 -m venv .venv
source .venv/bin/activate
make install
```

```bash
make test
make validate BOT=bots/alex/bot.py
python3 demo.py        # http://localhost:5001
```

Match between up to 6 bots:

```bash
python3 sandbox/match.py bots/alex/bot.py bots/harvey-bot/bot.py bots/serban_c_bot/bot.py \
    bots/shark/bot.py bots/zealousear/bot.py bots/txnujk09/bot.py --hands 400 --seed 1
```

`--seed` gives the same cards every time, `--json` prints the result as JSON.

## Terminal interface (TUI)

Watch a match between 6 bots in the terminal, action by action: the table with every bot's cards, chips and last move, the stats of each bot and the log of the hand.

```bash
pip install textual
python3 tui/app.py                       # harvey-bot, alex, serban_c_bot, lucashsu007, txnujk09, zealousear
python3 tui/app.py bots/alex bots/shark bots/aggressor bots/txnujk09 bots/zealousear bots/luv-barnwal --hands 100 --seed 1
```

The whole match is played first (it shows `played hand x/50`), then the window opens. Tables always have 6 bots, and you pass the bot folders, not `bot.py`.

| Key | Action |
|---|---|
| `n` / `→` | next action |
| `p` / `←` | previous action |
| `a` | autoplay on/off (on at the start) |
| `q` | quit |

Stats on the right, updated after every hand:

| Column | Meaning |
|---|---|
| Hands | hands the bot was dealt into |
| VPIP% | how often it put money in preflop by choice |
| PFR% | how often it raised preflop |
| Flop% | how often it was still in the hand when the flop came |
| Aggr | bets and raises divided by calls after the flop |
| Chips | chips won or lost |

## Our bots

### Robert

`bots/harvey-bot/` · Plays the player, not the cards.

Harvey watches how each opponent plays and bases its decisions mostly on that. It never sees their cards, only what they do.

- **Learns each opponent:** how often they fold, raise or bet, before and after the flop.
- **Bets when it pays off:** it compares what happens if they fold, call or re-raise, then picks the best move. So it bluffs players who fold a lot and bets for value against players who call a lot.
- **Reads the bettor:** a player who rarely bets is respected, one who always bets gets called more.
- **Gets bolder over the match:** it starts careful and trusts its reads more as it sees more hands. This also makes it harder to learn: bots that study Harvey early see a careful player, but it plays looser later on.
- **Hand strength:** a quick formula before the flop, a simulation after it.
- **Avoids going broke:** it gets more careful when opponents keep raising or when a call would risk most of its stack.

### Alex

`bots/alex/` · Tight-aggressive, Monte Carlo equity against estimated ranges.

Plays few hands but plays them aggressively. After the flop it decides based on how often it wins against what the others probably have.

- **Preflop:** fixed ranges per position for opening (tight in early position, wide on the button), 3-betting (QQ+, AK), calling a raise and defending the big blind. Against a 3-bet it only continues with QQ+/AK and goes all in with KK+.
- **Opponent ranges:** from the action log it guesses what each opponent can have. Someone who re-raised preflop gets the top 7% of hands, an opener the top 20%, a caller the top 35%. After the flop every bet or call cuts the range down to the hands that hit the board best.
- **Equity:** deals random hands from those ranges and the rest of the board with eval7 and counts how often it wins. Max 1000 simulations or 0.5 s, the limit is 2 s.
- **Postflop:** bets 2/3 pot when equity is high enough (65% heads-up, less with more players), c-bets half pot on the flop if it raised preflop, raises with 80%+ equity, otherwise calls only if equity beats the pot odds.

### Serban

`bots/serban_c_bot/` · Monte Carlo equity against random hands + pot odds.

A simple, readable bot. At every decision it simulates the rest of the hand many times and plays based on how often it wins. It doesn't model opponents or use position, only its own cards, the board and the price of a call.

- **Equity:** 500 Monte Carlo simulations with eval7. Each one deals random hands to the opponents still in the hand and finishes the board, then compares hands. A win counts 1, a tie 0.5.
- **Preflop:** equity against one random hand. 65%+ raises to 3x the current bet, 55%+ calls if equity beats the pot odds, otherwise checks or folds.
- **Postflop:** equity against all the opponents still in the hand. 75%+ raises by 3/4 of the pot. If nobody bet, 55%+ bets 3/8 of the pot, otherwise checks. Facing a bet, it calls only if equity beats the pot odds (`to call / (pot + to call)`), otherwise folds.
- **Safe raises:** a raise below the minimum is bumped up to the minimum, and one bigger than the stack becomes an all in.

## Built-in bots

Simple bots that come with the [Fullhouse engine](https://github.com/mbatv/fullhouse-engine), used as easy opponents and for testing.

| Folder | Style |
|---|---|
| `bots/template/` | starter template: raises AA/KK, takes free checks, calls small bets, folds the rest |
| `bots/aggressor/` | raises most of the time and bets big, almost never folds |
| `bots/mathematician/` | calls only when the pot odds are good enough |
| `bots/shark/` | tight preflop, uses position, value bets |
| `bots/ref_bot_2/` | reference pot-odds caller, for testing |

## External bots (opponents only)

Public bots from finalists of the Fullhouse Hackathon 2026. They are included **unmodified**, under each author's MIT license, and are used **only as opponents** in simulations. None of their code is used in our own bots or in the application.

| Folder | Author | Result | Approach | Works here | Source |
|---|---|---|---|---|---|
| `bots/lucashsu007/` | lucashsu007-create | 5th place | heuristic, value-heavy | ✅ | [fullhouse-hackathon-write-up-repo](https://github.com/lucashsu007-create/fullhouse-hackathon-write-up-repo) |
| `bots/zealousear/` | Farhad (ZealousEar) | finalist | preflop from solver charts + opponent adaptation | ✅ | [PokerBot](https://github.com/ZealousEar/PokerBot) |
| `bots/txnujk09/` | Tanuj Kakumani | top 64 | Monte Carlo + per-opponent modelling | ✅ | [fullhouse-poker-bot](https://github.com/txnujk09/fullhouse-poker-bot) |
| `bots/luv-barnwal/` | luv-barnwal | top 64 | rules + precomputed equity | ✅ | [crimsonbot-fullhouse-poker-bot](https://github.com/luv-barnwal/crimsonbot-fullhouse-poker-bot) |
| `bots/advitrocks9/` | advitrocks9 | | | ❌ | |

## Who did what

### Robert

- Forked the engine, set up the repo
- Added the external bots
- Harvey bot
- Terminal interface (`tui/app.py`): connected Alex's match feed and stats to a Textual interface, with the table, cards, stats and hand log, stepping forward and back through every action
- Flop% stat in `tui/stats.py`
- README

### Alex

- Alex bot
- Fixed the external bots that were crashing (missing data files and modules)
- Match feed and stats (`tui/engine_feed.py`, `tui/stats.py`), the backend for the terminal interface. The feed runs a match and returns the state of the table after every action, so the interface can replay it. The stats are per bot: hands played, VPIP, PFR, aggression factor and chips won/lost.

### Serban

- Serban bot (Monte Carlo equity + pot odds)
- another individual contribution in another LLM project (not part of this project)

## Problems

- eval7 doesn't build on Python 3.11+ and doesn't install with a normal `pip install`. We used Python 3.10 and `make install`, which installs `Cython<3` first and then eval7 with `--no-build-isolation`.
- Some external bots crashed on import because files were missing (`zealousear/data/`, `zealousear/src/`, `luv-barnwal/data/preflop_equity.json`). After adding them they work, except `advitrocks9`, which imports a `bot.features` package that isn't in the folder.
- Each decision has a 2 s limit, and if the bot goes over it folds. Monte Carlo is better with more simulations, so I capped it at 1000 simulations or 0.5 s.
- The estimated ranges aren't exact, so I tried asking for a bit more equity than the pot odds before calling. On several seeds it didn't help, so I took it out.
- A 400-hand match is very noisy, so we compared versions on the same seeds and on more than one seed.
