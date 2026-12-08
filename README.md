# Fullhouse Bot Arena

Project meant for the Python elective made by Dimitrescu Robert, Lacatus Tudor and Ciumacencu Serban: no limit texas holdem poker bots + and matchup arenta for the [Fullhouse Hackathon](https://github.com/mbatv/fullhouse-engine).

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

### Serban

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
