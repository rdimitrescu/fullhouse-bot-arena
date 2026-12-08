# Run it with: python tui/app.py bots/harvey-bot bots/alex bots/serban_c_bot bots/lucashsu007 bots/txnujk09 bots/zealousear --seed 1
import argparse
import sys
from pathlib import Path

from rich import box
from rich.align import Align
from rich.console import Group
from rich.padding import Padding
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Footer, Header, RichLog, Static

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tui.engine_feed import MatchFeed

# Bots we play when none are given in the command line, tables always have 6
DEFAULT_BOTS = ["harvey-bot", "alex", "serban_c_bot", "lucashsu007", "txnujk09", "zealousear"]

# Table colours
FELT_GREEN = "#0e4d2c"
FELT = "on " + FELT_GREEN
TABLE_BORDER = "#3fa86b"
EMPTY_SLOT = "#1a6b40"
SEAT_BACKGROUND = "#15181f"

# Card colours
CARD_FACE = "#f4f1ea"
FOLDED_CARD_FACE = "#2a2d35"
FOLDED_CARD_TEXT = "#5a5a5a"
RED_SUIT = "#c8102e"
BLACK_SUIT = "#111111"

# Text and border colours
HIGHLIGHT = "gold1"
WINNER_GREEN = "green3"
ACTION_TEXT = "cyan"
FOLDED_TEXT = "grey50"
WAITING_GREY = "grey35"
SEAT_BORDER = "grey66"

# Sizes for the cards and the seats
CARD_W = 4
SEAT_W = 22
BLOCK = "█"
SUITS = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}


# Play the whole match first and keep a snapshot of the table after every action
def build_snapshots(bots, hands, seed):
    feed = MatchFeed(bots, hands, seed)
    snaps, stats = [], {}
    for snap in feed:
        # Stats only change when a hand ends
        if snap["winner"] is not None:
            stats = feed.stats.table()
            print(f"played hand {snap['hand'] + 1}/{hands}", end="\r")
        snap["stats"] = stats
        snaps.append(snap)
    return snaps


# Turn engine cards like "Td" into "10♦"
def pretty(card):
    rank, suit = card[:-1], card[-1]
    return ("10" if rank == "T" else rank) + SUITS[suit]


# Hearts and diamonds are red
def is_red(card):
    return card[-1] in "hd"


# Draw cards as small 3 line tiles, rank in the corners and suit in the middle
def cards_art(cards, dim=False, placeholders=0):
    lines = [Text(), Text(), Text()]
    for k, c in enumerate(cards):
        if k:
            for ln in lines:
                ln.append(" ")
        rank, suit = pretty(c)[:-1], pretty(c)[-1]
        bg = FOLDED_CARD_FACE if dim else CARD_FACE
        fg = FOLDED_CARD_TEXT if dim else ("bold " + (RED_SUIT if is_red(c) else BLACK_SUIT))
        # Solid blocks in the card colour instead of spaces so the edges dont get stripped
        fill = f"{bg} on {bg}"
        mid = (CARD_W - 1) // 2
        rows = [(rank, CARD_W - len(rank), 0),
                (suit, CARD_W - 1 - mid, mid),
                (rank, 0, CARD_W - len(rank))]
        for ln, (txt, right, left) in zip(lines, rows):
            ln.append(BLOCK * left, style=fill)
            ln.append(txt, style=f"{fg} on {bg}")
            ln.append(BLOCK * right, style=fill)
    # Empty green slots for board cards that are not dealt yet
    for _ in range(placeholders):
        for ln in lines:
            ln.append(" " if len(ln) else "")
            ln.append(BLOCK * CARD_W, style=f"{EMPTY_SLOT} on {EMPTY_SLOT}")
    return Group(*lines)


# One player box with the name, cards, chips and their last action
def seat(p, active, winner):
    name = Text(p["name"], style="bold " + (HIGHLIGHT if active else "white"))
    stack = Text(f"● {p['stack']:,} chips", style="bold " + HIGHLIGHT)
    if winner:
        action, a_style = "WINNER", "bold black on " + WINNER_GREEN
    elif p["last"]:
        action, a_style = p["last"], (FOLDED_TEXT if p["folded"] else "bold " + ACTION_TEXT)
    else:
        action, a_style = "waiting", WAITING_GREY
    body = Group(Align.center(name),
                 Align.center(cards_art(p["cards"], p["folded"])),
                 Align.center(stack), Align.center(Text(action, style=a_style)))
    border = WINNER_GREEN if winner else (HIGHLIGHT if active else (WAITING_GREY if p["folded"] else SEAT_BORDER))
    return Panel(Padding(body, (0, 0), style="on " + SEAT_BACKGROUND, expand=True), width=SEAT_W, border_style=border,
                 box=box.HEAVY if active or winner else box.ROUNDED,
                 title="▶ to act" if active else None, title_align="center")


# The green felt with the 6 seats around the board
class TableView(Static):
    # Draw one snapshot of the table
    def render_snap(self, s):
        players, act, win = s["players"], s["active"], s["winner"]
        seats = [seat(p, i == act, i == win) for i, p in enumerate(players)]

        street = Text(s["street"].upper(), style=f"bold {HIGHLIGHT} " + FELT)
        pot = Text(f"POT  {s['pot']:,}" if s["pot"] else " ", style="bold white " + FELT)
        board = Group(Align.center(street), Text(" "),
                      Align.center(cards_art(s["board"], placeholders=5 - len(s["board"]))),
                      Text(" "), Align.center(pot))

        grid = Table.grid(expand=True, padding=(0, 1))
        grid.add_column(justify="center", vertical="middle", width=SEAT_W)
        grid.add_column(justify="center", vertical="middle", min_width=5 * (CARD_W + 1), ratio=1)
        grid.add_column(justify="center", vertical="middle", width=SEAT_W)
        grid.add_row(seats[2], Align.center(seats[3]), seats[4])
        grid.add_row(seats[1], board, seats[5])
        grid.add_row("", Align.center(seats[0]), "")

        h = max(self.size.height - 2, 1)
        self.update(Panel(Align.center(grid, vertical="middle", height=h),
                          title=f"[bold]♠ ♥ Fullhouse Bot Arena ♦ ♣[/]  hand {s['hand'] + 1}",
                          border_style=TABLE_BORDER, style=FELT, box=box.DOUBLE))


# Main app, the table on the left and the stats + action log on the right
class PokerTUI(App):
    CSS = """
    TableView { height: 1fr; width: 1fr; }
    #side { width: 66; }
    RichLog { height: 1fr; border: round $accent; }
    DataTable { height: 12; border: round $accent; }
    """
    BINDINGS = [("n,right", "next", "Next"), ("p,left", "prev", "Prev"),
                ("a", "auto", "Autoplay"), ("s", "speed", "Speed"), ("q", "quit", "Quit")]

    # The snapshots of the match we already played
    def __init__(self, snaps):
        super().__init__()
        self.snaps, self.i, self.auto = snaps, 0, True
        self.speed = 1

    # Layout of all the widgets
    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield TableView()
            with Vertical(id="side"):
                yield DataTable()
                yield RichLog(markup=True)
        yield Footer()

    # Set up the stats columns and the autoplay timer
    def on_mount(self):
        self.title = "Fullhouse Bot Arena - TUI"
        self.query_one(DataTable).add_columns("Bot", "Hands", "VPIP%", "PFR%", "Flop%", "Aggr", "Chips")
        self.refresh_view()
        self.timer = self.set_interval(1.2, self.tick)

    # Autoplay moves one action forward every tick
    def tick(self):
        if self.auto and self.i < len(self.snaps) - 1:
            self.action_next()

    # Redraw the table, stats and log for the snapshot we are on
    def refresh_view(self):
        s = self.snaps[self.i]
        self.query_one(TableView).render_snap(s)

        dt = self.query_one(DataTable)
        dt.clear()
        for name, row in s["stats"].items():
            dt.add_row(name, row["hands"], row["vpip"], row["pfr"], row["flop"], row["af"],
                       Text(f"{row['chips']:+d}", style="green" if row["chips"] > 0 else "red"))

        log = self.query_one(RichLog)
        log.clear()
        for line in s["log"]:
            log.write(Text(line, style="bold " + HIGHLIGHT if line.startswith("---") else ""))

    # Go one action forward
    def action_next(self):
        self.i = min(len(self.snaps) - 1, self.i + 1)
        self.refresh_view()

    # Go one action back
    def action_prev(self):
        self.i = max(0, self.i - 1)
        self.refresh_view()

    # Redraw when the terminal changes size
    def on_resize(self):
        self.call_after_refresh(self.refresh_view)

    # Turn autoplay on or off
    def action_auto(self):
        self.auto = not self.auto

    # Cycle autoplay speed 0.5x -> 1x -> 2x -> 4x
    def action_speed(self):
        speeds = [0.5, 1, 2, 4]
        self.speed = speeds[(speeds.index(self.speed) + 1) % len(speeds)]
        self.timer.stop()
        self.timer = self.set_interval(1.2 / self.speed, self.tick)
        self.notify(f"Speed {self.speed}x")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Watch a match between bots in the terminal")
    parser.add_argument("bots", nargs="*", help="6 bot folders")
    parser.add_argument("--hands", type=int, default=50)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    # Use the bots from the command line or the default ones
    bots = args.bots or [str(ROOT / "bots" / name) for name in DEFAULT_BOTS]
    if len(bots) != 6:
        parser.error(f"tables have 6 bots, got {len(bots)}")
    missing = [bot for bot in bots if not Path(bot).exists()]
    if missing:
        parser.error("these bots dont exist: " + ", ".join(missing))
    PokerTUI(build_snapshots(bots, args.hands, args.seed)).run()
