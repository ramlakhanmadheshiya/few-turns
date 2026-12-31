#!/usr/bin/env python3
"""Few Turns level lab: the rules, an exhaustive solver, and the level generator.

The rules here are the same as game/core/route_sim.gd (tests/levels_test.gd replays
every stored solution in GDScript and checks the tick count matches), so the two
must change together.

    python3 tools/route_lab.py                 draft every chapter into content/levels/
    python3 tools/route_lab.py ch3             draft one chapter (then run --repace)
    python3 tools/route_lab.py --curate        clean up shipped room layouts in place
    python3 tools/route_lab.py --repace        re-lay every chapter on the gentle turn curve
    python3 tools/route_lab.py --table         print every level's turns, board, dots, effort
    python3 tools/route_lab.py --diversify     replace near-identical routes across chapters
    python3 tools/route_lab.py --check-layout  re-solve every room and audit its fixtures

The grid: x to the right, y down. Directions 0 right, 1 down, 2 left, 3 up; turning
clockwise is d + 1.

A run, tick by tick (see `Sim.tick`):
1. every moving orb leaves its cell (a cracked cell it leaves crumbles into a hole);
2. it moves one cell on. Off the board, into a block, a closed gate or a hole: crash.
   Two orbs into the same cell (but an open home), or through each other: crash;
3. a portal sends it to its twin portal, same heading;
4. it takes a dot (numbered dots only in order);
5. home takes it once every dot is taken (until then it rolls over home);
6. it turns: a placed arrow or a sign points it, a spinner points it and then turns
   90 degrees clockwise, a bend (/ or \\) deflects it;
7. a switch flips every gate (open <-> closed).
The run is won when every orb is home, lost on a crash, and lost if the board ever
repeats itself (the orb is going round in circles) or after MAX_TICKS.
"""

import hashlib
import json
import math
import os
import random
import sys
from collections import defaultdict
from itertools import groupby
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "content", "levels")

DX = (1, 0, -1, 0)
DY = (0, 1, 0, -1)
# Bends: 0 is "/", 1 is "\".
BEND = ((3, 2, 1, 0), (1, 0, 3, 2))
MAX_TICKS = 400
BASE_ROOMS = 40
LEVELS_PER_CHAPTER = 50
# No board trimmed by the layout pass ends up narrower than this (a two-cell
# sliver reads as a corridor, not a room). Boards that already are stay as made.
MIN_SIDE = 3

WIN, LOSE, GOING = 1, 2, 0


# --- Rules --------------------------------------------------------------------

class Board:
    """The fixed parts of a level, as flat lookups by cell index."""

    def __init__(self, lv):
        self.w = lv["w"]
        self.h = lv["h"]
        n = self.w * self.h
        self.blocks = bytearray(n)
        for x, y in lv.get("blocks", []):
            self.blocks[y * self.w + x] = 1
        self.signs = {y * self.w + x: d for x, y, d in lv.get("signs", [])}
        self.spinners = {}
        self.spin0 = []
        for i, (x, y, d) in enumerate(lv.get("spinners", [])):
            self.spinners[y * self.w + x] = i
            self.spin0.append(d)
        self.bends = {y * self.w + x: k for x, y, k in lv.get("bends", [])}
        self.switches = {y * self.w + x for x, y in lv.get("switches", [])}
        self.gates = {y * self.w + x: o for x, y, o in lv.get("gates", [])}
        self.portals = {}
        for x1, y1, x2, y2 in lv.get("portals", []):
            a, b = y1 * self.w + x1, y2 * self.w + x2
            self.portals[a] = b
            self.portals[b] = a
        self.cracks = {}
        for i, (x, y) in enumerate(lv.get("cracks", [])):
            self.cracks[y * self.w + x] = i
        self.dots = {}
        self.ordered = False
        for i, d in enumerate(lv.get("dots", [])):
            order = d[2] if len(d) > 2 else 0
            self.dots[d[1] * self.w + d[0]] = (i, order)
            if order:
                self.ordered = True
        self.all_dots = (1 << len(self.dots)) - 1
        hx, hy = lv["home"]
        self.home = hy * self.w + hx
        self.starts = [(s[1] * self.w + s[0], s[2]) for s in lv["starts"]]
        start_cells = {c for c, _ in self.starts}
        # Where the player may put an arrow: plain floor (cracked floor too).
        self.placeable = bytearray(n)
        for c in range(n):
            if (self.blocks[c] or c in self.signs or c in self.spinners or c in self.bends
                    or c in self.switches or c in self.gates or c in self.portals
                    or c in self.dots or c == self.home or c in start_cells):
                continue
            self.placeable[c] = 1


class State:
    __slots__ = ("cells", "dirs", "status", "got", "nxt", "spin", "flip", "holes", "tick")

    def __init__(self, board=None):
        if board is None:
            return
        self.cells = [c for c, _ in board.starts]
        self.dirs = [d for _, d in board.starts]
        self.status = [0] * len(board.starts)  # 0 rolling, 1 home, 2 crashed
        self.got = 0
        self.nxt = 1
        self.spin = list(board.spin0)
        self.flip = 0
        self.holes = 0
        self.tick = 0

    def copy(self):
        s = State()
        s.cells = list(self.cells)
        s.dirs = list(self.dirs)
        s.status = list(self.status)
        s.got = self.got
        s.nxt = self.nxt
        s.spin = list(self.spin)
        s.flip = self.flip
        s.holes = self.holes
        s.tick = self.tick
        return s

    def key(self):
        return (tuple(self.cells), tuple(self.dirs), tuple(self.status), self.got, self.nxt,
                tuple(self.spin), self.flip, self.holes)


def tick(b, s, arrows, events=None):
    """Advances one tick. `arrows` maps cell -> direction (None = no arrow).
    Returns WIN, LOSE or GOING."""
    s.tick += 1
    w = b.w
    movers = [i for i in range(len(s.cells)) if s.status[i] == 0]
    for i in movers:
        k = b.cracks.get(s.cells[i])
        if k is not None and not (s.holes >> k) & 1:
            s.holes |= 1 << k
            if events is not None:
                events.append((s.tick, "crumble", i, s.cells[i]))
    targets = {}
    for i in movers:
        c = s.cells[i]
        x, y = c % w + DX[s.dirs[i]], c // w + DY[s.dirs[i]]
        if x < 0 or y < 0 or x >= w or y >= b.h:
            s.status[i] = 2
            if events is not None:
                events.append((s.tick, "edge", i, c))
            continue
        targets[i] = y * w + x
    if len(targets) > 1:
        ids = list(targets)
        for a in range(len(ids)):
            for bb in range(a + 1, len(ids)):
                i, j = ids[a], ids[bb]
                # Rolling into an open home together is fine; anywhere else it's a crash.
                together = targets[i] == targets[j] and not (targets[i] == b.home and s.got == b.all_dots)
                if together or (targets[i] == s.cells[j] and targets[j] == s.cells[i]):
                    for k in (i, j):
                        s.status[k] = 2
                    if events is not None:
                        events.append((s.tick, "collide", i, targets[i]))
        for i in list(targets):
            if s.status[i] == 2:
                del targets[i]
    for i in movers:
        if i not in targets:
            continue
        c = targets[i]
        blocked = b.blocks[c]
        if not blocked and c in b.gates:
            blocked = not (b.gates[c] ^ s.flip)
        if not blocked and c in b.cracks:
            blocked = (s.holes >> b.cracks[c]) & 1
        if blocked:
            s.status[i] = 2
            if events is not None:
                events.append((s.tick, "crash", i, c))
            continue
        s.cells[i] = c
        if c in b.portals:
            c = b.portals[c]
            s.cells[i] = c
            if events is not None:
                events.append((s.tick, "portal", i, c))
        dot = b.dots.get(c)
        if dot is not None and not (s.got >> dot[0]) & 1:
            if dot[1] == 0 or dot[1] == s.nxt:
                s.got |= 1 << dot[0]
                if dot[1]:
                    s.nxt += 1
                if events is not None:
                    events.append((s.tick, "dot", i, c))
        if c == b.home and s.got == b.all_dots:
            s.status[i] = 1
            if events is not None:
                events.append((s.tick, "home", i, c))
            continue
        a = arrows.get(c)
        if a is not None:
            if events is not None and a != s.dirs[i]:
                events.append((s.tick, "arrow", i, c))
            s.dirs[i] = a
        elif c in b.signs:
            if events is not None and b.signs[c] != s.dirs[i]:
                events.append((s.tick, "sign", i, c))
            s.dirs[i] = b.signs[c]
        elif c in b.spinners:
            k = b.spinners[c]
            s.dirs[i] = s.spin[k]
            s.spin[k] = (s.spin[k] + 1) % 4
            if events is not None:
                events.append((s.tick, "spinner", i, c))
        elif c in b.bends:
            s.dirs[i] = BEND[b.bends[c]][s.dirs[i]]
            if events is not None:
                events.append((s.tick, "bend", i, c))
        if c in b.switches:
            s.flip ^= 1
            if events is not None:
                events.append((s.tick, "switch", i, c))
    if 2 in s.status:
        return LOSE
    if all(st == 1 for st in s.status):
        return WIN
    return GOING


def play(lv, arrows, events=None, trace=None):
    """Runs a level with the player's arrows ({cell: dir}). Returns (result, state)."""
    b = Board(lv)
    s = State(b)
    seen = {s.key()}
    while True:
        r = tick(b, s, arrows, events)
        if trace is not None:
            trace.append(list(s.cells))
        if r != GOING:
            return r, s
        k = s.key()
        if k in seen or s.tick >= MAX_TICKS:
            if events is not None:
                events.append((s.tick, "loop", 0, s.cells[0]))
            return LOSE, s
        seen.add(k)


def arrows_of(lv, solution):
    w = lv["w"]
    return {y * w + x: d for x, y, d in solution}


# --- Solver --------------------------------------------------------------------

class Solver:
    """Finds every set of at most `budget` arrows that wins. An arrow is decided the
    first time an orb rolls onto a free cell (none, or one of four directions), so
    only cells the orb actually visits are ever tried."""

    def __init__(self, lv, budget, cap=40, node_cap=3_000_000):
        self.lv = lv
        self.b = Board(lv)
        self.budget = budget
        self.cap = cap
        self.node_cap = node_cap
        self.nodes = 0
        self.solutions = []
        self.seen = set()
        self.aborted = False

    def run(self):
        self._dfs(State(self.b), {}, 0)
        return self.solutions

    def _dfs(self, s, decided, used):
        b = self.b
        added = []
        try:
            while True:
                if len(self.solutions) >= self.cap or self.nodes > self.node_cap:
                    self.aborted = self.nodes > self.node_cap
                    return
                for i in range(len(s.cells)):
                    c = s.cells[i]
                    if s.status[i] == 0 and b.placeable[c] and c not in decided:
                        self.nodes += 1
                        options = [None]
                        if used < self.budget:
                            here = s.dirs[i]
                            # Turning arrows first, then the arrow that points straight on
                            # (it only matters if an orb comes back this way).
                            options += [d for d in range(4) if d != here] + [here]
                        for opt in options:
                            d2 = dict(decided)
                            d2[c] = opt
                            s2 = s.copy()
                            if opt is not None:
                                s2.dirs[i] = opt
                            self._dfs(s2, d2, used + (opt is not None))
                        return
                k = s.key()
                if k in self.seen:
                    return
                self.seen.add(k)
                added.append(k)
                r = tick(b, s, decided)
                if r == WIN:
                    w = b.w
                    sol = sorted((c % w, c // w, d) for c, d in decided.items() if d is not None)
                    self.solutions.append(sol)
                    return
                if r == LOSE or s.tick >= MAX_TICKS:
                    return
        finally:
            for k in added:
                self.seen.discard(k)


def solve(lv, max_budget=7, cap=40, node_cap=3_000_000):
    """Fewest arrows that win, every solution at that count (up to `cap`), and the
    search effort. Returns None if nothing wins within max_budget."""
    total = 0
    for budget in range(0, max_budget + 1):
        sv = Solver(lv, budget, cap, node_cap)
        sols = sv.run()
        total += sv.nodes
        if sv.aborted:
            return None
        if sols:
            return {"turns": budget, "solutions": sols, "nodes": sv.nodes, "total": total}
    return None


# --- Chapters ------------------------------------------------------------------

# Play order and each chapter's one new idea. Ids stay put if the order changes.
CHAPTERS = [
    {"id": "ch1", "name": "Path", "idea": None},
    {"id": "ch2", "name": "Signs", "idea": "signs"},
    {"id": "ch3", "name": "Bank", "idea": "bends"},
    {"id": "ch4", "name": "Gate", "idea": "gates"},
    {"id": "ch5", "name": "Spin", "idea": "spinners"},
    {"id": "ch6", "name": "Shift", "idea": "portals"},
    {"id": "ch7", "name": "Crumble", "idea": "cracks"},
    {"id": "ch8", "name": "Count", "idea": "ordered"},
    {"id": "ch9", "name": "Pair", "idea": "twin"},
]


# The pacing: the last level (1-based) that gives 1, 2, 3, 4 and 5 arrows; the rest
# of the 50 give six. The first chapter teaches the game, so it stays low longer.
# tests/levels_test.gd holds the same table.
TURN_BANDS = {"ch1": (8, 20, 32, 40, 45)}
DEFAULT_TURN_BANDS = (6, 17, 29, 39, 44)


def turn_goal(n, cid=None):
    """Arrows the player gets on level n (1-based) of chapter `cid`."""
    for turns, last in enumerate(TURN_BANDS.get(cid, DEFAULT_TURN_BANDS), start=1):
        if n <= last:
            return turns
    return 6


def draft_turn_goal(n):
    """The curve the first draft of a chapter is generated on (build_chapter and
    extend_chapter): 1 arrow at level 1, 5 at 40, six after. `--repace` then lays
    the rooms out on `turn_goal`."""
    return 6 if n > BASE_ROOMS else 1 + round((n - 1) * 4 / (BASE_ROOMS - 1))


def draft_number(turns):
    """A draft level number that asks the generator for a room with `turns` arrows."""
    return {1: 3, 2: 10, 3: 20, 4: 30, 5: 38}.get(turns, BASE_ROOMS + 5)


def dot_goal(n, rng):
    if n > BASE_ROOMS:
        return rng.randint(3, 7)
    return max(1, min(6, 1 + (n + rng.randint(0, 6)) // 8))


def board_size(n, rng):
    if n <= 4:
        return rng.choice([(5, 6), (5, 7)])
    if n <= 12:
        return rng.choice([(5, 7), (6, 7), (6, 8)])
    if n <= 26:
        return rng.choice([(6, 8), (7, 8), (6, 9)])
    if n > BASE_ROOMS:
        return rng.choice([(7, 9), (8, 8), (8, 9), (8, 10), (9, 9)])
    return rng.choice([(7, 8), (7, 9)])


# --- Generator -----------------------------------------------------------------

class Walk:
    """Builds a level by rolling an orb across an empty board and laying the level
    down under it: arrows where it turns, dots on its way, features of the chapter,
    and home where it stops. Blocks go in afterwards to rule out shortcuts."""

    def __init__(self, rng, w, h, turns, dots, feats, idea, stride=(1, 1)):
        self.rng = rng
        # The shortest leg before a turn, and before stopping at home.
        self.stride = stride
        self.w, self.h = w, h
        self.turns = turns
        self.dots_goal = dots
        self.feats = feats
        self.idea = idea
        self.lv = {"w": w, "h": h, "blocks": [], "dots": [], "signs": [], "spinners": [],
                   "bends": [], "switches": [], "gates": [], "portals": [], "cracks": []}

    def build(self):
        rng = self.rng
        w, h = self.w, self.h
        for _ in range(60):
            lv = self._try()
            if lv is not None:
                return lv
        return None

    def _try(self):
        rng = self.rng
        w, h = self.w, self.h
        lv = json.loads(json.dumps(self.lv))
        used = {}  # cell -> kind
        sx, sy = rng.randrange(w), rng.randrange(h)
        sd = rng.randrange(4)
        # Point the start into the board with room to roll.
        room = [(sx - 0) if d == 2 else (w - 1 - sx) if d == 0 else (h - 1 - sy) if d == 1 else sy for d in range(4)]
        sd = max(range(4), key=lambda d: room[d] + rng.random() * 2)
        if room[sd] < 2:
            return None
        start = sy * w + sx
        used[start] = "start"
        arrows = {}
        path = []  # (cell, dir_out, tick)
        cell, d = start, sd
        visits = {start: 1}
        arrows_left = self.turns
        feat_turns = 0
        flip = 0
        spins = {}
        twin_idea = self.idea == "twin"
        steps = 0
        seg = 0
        max_steps = w * h * 2
        want_feat = self._feature_plan()
        while steps < max_steps:
            steps += 1
            x, y = cell % w + DX[d], cell // w + DY[d]
            if x < 0 or y < 0 or x >= w or y >= h:
                return None
            nxt = y * w + x
            kind = used.get(nxt)
            if kind in ("start", "home", "dot", "switch", "portal", "gate_closed", "crack"):
                # Don't run over things already laid down (keeps runs readable).
                if kind != "dot" or rng.random() < 0.7:
                    return None
            cell = nxt
            visits[cell] = visits.get(cell, 0) + 1
            seg += 1
            if kind == "arrow":
                d = arrows[cell]
                seg = 0
                path.append((cell, d))
                continue
            if kind == "sign":
                d = next(s[2] for s in lv["signs"] if s[1] * w + s[0] == cell)
                seg = 0
                path.append((cell, d))
                continue
            if kind == "bend":
                k = next(s[2] for s in lv["bends"] if s[1] * w + s[0] == cell)
                d = BEND[k][d]
                seg = 0
                path.append((cell, d))
                continue
            if kind == "spinner":
                d = spins[cell]
                spins[cell] = (d + 1) % 4
                seg = 0
                path.append((cell, d))
                continue
            if kind is not None and kind != "pass":
                return None
            fresh = kind is None
            # Ahead: how far the orb could roll straight on.
            ahead = 0
            ax, ay = x, y
            while True:
                ax, ay = ax + DX[d], ay + DY[d]
                if ax < 0 or ay < 0 or ax >= w or ay >= h:
                    break
                ahead += 1
            must_turn = ahead == 0
            want_turn = seg >= self.stride[0] and (must_turn or rng.random() < 0.2 + 0.11 * seg)
            if fresh and want_turn and (arrows_left > 0 or want_feat):
                turn = rng.choice([1, 3]) if rng.random() < 0.92 else 2
                nd = (d + turn) % 4
                feat = want_feat[0] if want_feat and rng.random() < 0.55 else None
                if feat in ("signs", "spinners") or (feat == "bends" and turn != 2):
                    want_feat.pop(0)
                    used[cell] = feat[:-1]
                    if feat == "signs":
                        lv["signs"].append([x, y, nd])
                    elif feat == "spinners":
                        lv["spinners"].append([x, y, nd])
                        spins[cell] = (nd + 1) % 4
                    else:
                        lv["bends"].append([x, y, 0 if BEND[0][d] == nd else 1])
                    feat_turns += 1
                elif arrows_left > 0:
                    arrows_left -= 1
                    used[cell] = "arrow"
                    arrows[cell] = nd
                else:
                    if must_turn:
                        return None
                    used[cell] = "pass"
                    path.append((cell, d))
                    continue
                d = nd
                seg = 0
                path.append((cell, d))
                continue
            if must_turn:
                return None
            if fresh:
                if want_feat and want_feat[0] == "portals" and seg >= 1 and rng.random() < 0.3:
                    # Jump: this cell and a far free cell become a portal pair.
                    far = [c for c in range(w * h) if c not in used and c != cell
                           and abs(c % w - x) + abs(c // w - y) >= 3]
                    rng.shuffle(far)
                    ok = None
                    for f in far:
                        fx, fy = f % w + DX[d], f // w + DY[d]
                        if 0 <= fx < w and 0 <= fy < h and (fy * w + fx) not in used:
                            ok = f
                            break
                    if ok is not None:
                        want_feat.pop(0)
                        used[cell] = "portal"
                        used[ok] = "portal"
                        lv["portals"].append([x, y, ok % w, ok // w])
                        cell = ok
                        path.append((cell, d))
                        continue
                if want_feat and want_feat[0] == "gates" and rng.random() < 0.35:
                    if not lv["switches"]:
                        want_feat.pop(0)
                        used[cell] = "switch"
                        lv["switches"].append([x, y])
                        flip ^= 1
                        path.append((cell, d))
                        continue
                if "gates" in self.feats and lv["switches"] and flip and rng.random() < 0.3 and len(lv["gates"]) < 3:
                    used[cell] = "gate_closed"
                    lv["gates"].append([x, y, 0])
                    path.append((cell, d))
                    continue
                if want_feat and want_feat[0] == "cracks" and rng.random() < 0.6:
                    used[cell] = "crack"
                    lv["cracks"].append([x, y])
                    if len(lv["cracks"]) >= 3:
                        want_feat.pop(0)
                    path.append((cell, d))
                    continue
                used[cell] = "pass"
            path.append((cell, d))
            done = arrows_left == 0 and not want_feat and seg >= self.stride[1]
            if done and rng.random() < 0.5:
                break
        else:
            return None
        if arrows_left > 0 or want_feat:
            return None
        # Home where the orb stopped, if that cell is plain and visited once.
        if visits.get(cell, 0) != 1 or used.get(cell) != "pass":
            return None
        used[cell] = "home"
        lv["home"] = [cell % w, cell // w]
        # Dots on plain cells the orb rolled over, spread along the run.
        plain = []
        seen_c = set()
        for c, _ in path:
            if used.get(c) == "pass" and c not in seen_c and visits[c] == 1:
                plain.append(c)
                seen_c.add(c)
        if len(plain) < self.dots_goal:
            return None
        picks = sorted(rng.sample(range(len(plain)), self.dots_goal))
        ordered = self.idea == "ordered" or ("ordered" in self.feats and rng.random() < 0.5)
        for n, p in enumerate(picks):
            c = plain[p]
            used[c] = "dot"
            lv["dots"].append([c % w, c // w, n + 1] if ordered else [c % w, c // w])
        lv["starts"] = [[sx, sy, sd]]
        lv["_arrows"] = [[c % w, c // w, a] for c, a in arrows.items()]
        if twin_idea and not self._add_twin(lv, used, arrows, path):
            return None
        lv["_used"] = {str(k): v for k, v in used.items()}
        return lv

    def _feature_plan(self):
        rng = self.rng
        plan = []
        for f in self.feats:
            if f == "signs":
                plan += ["signs"] * rng.randint(1, 2)
            elif f == "bends":
                plan += ["bends"] * rng.randint(1, 3)
            elif f == "spinners":
                plan += ["spinners"] * rng.randint(1, 2)
            elif f in ("portals", "gates", "cracks"):
                plan.append(f)
        rng.shuffle(plan)
        return plan

    def _add_twin(self, lv, used, arrows, path):
        """A second orb that rolls into one of the run's arrows from the side and then
        follows the first orb home, a few ticks behind it."""
        rng = self.rng
        w, h = self.w, self.h
        times = {}
        for t, (c, _) in enumerate(path, start=1):
            times.setdefault(c, t)
        options = []
        for c, a in arrows.items():
            for d in range(4):
                if d == a:
                    continue
                # Walk back from c against direction d to find a start.
                x, y = c % w, c // w
                for dist in range(1, max(w, h)):
                    x, y = x - DX[d], y - DY[d]
                    if x < 0 or y < 0 or x >= w or y >= h:
                        break
                    cc = y * w + x
                    if cc in used:
                        break
                    if dist >= 2 and dist > times.get(c, 0):
                        options.append((cc, d, dist))
        if not options:
            return False
        cc, d, dist = rng.choice(options)
        used[cc] = "start"
        lv["starts"].append([cc % w, cc // w, d])
        return True


def add_blocks(lv, rng, density):
    """Blocks on cells the intended run never touches."""
    w, h = lv["w"], lv["h"]
    used = {int(k) for k in lv["_used"]}
    free = [c for c in range(w * h) if c not in used]
    rng.shuffle(free)
    n = int(len(free) * density)
    for c in free[:n]:
        lv["blocks"].append([c % w, c // w])


def add_decoys(lv, rng, feats):
    w, h = lv["w"], lv["h"]
    used = {int(k) for k in lv["_used"]} | {b[1] * w + b[0] for b in lv["blocks"]}
    free = [c for c in range(w * h) if c not in used]
    rng.shuffle(free)

    def take():
        c = free.pop()
        lv["_used"][str(c)] = "decoy"
        return c % w, c // w

    if "signs" in feats and free and rng.random() < 0.7:
        x, y = take()
        lv["signs"].append([x, y, rng.randrange(4)])
    if "bends" in feats and free and rng.random() < 0.7:
        x, y = take()
        lv["bends"].append([x, y, rng.randrange(2)])
    if "spinners" in feats and free and rng.random() < 0.4:
        x, y = take()
        lv["spinners"].append([x, y, rng.randrange(4)])
    if "gates" in feats and lv["switches"] and free and rng.random() < 0.7:
        # An open gate that the switch will close behind you.
        x, y = take()
        lv["gates"].append([x, y, 1])
    if "cracks" in feats and free:
        for _ in range(rng.randint(1, 3)):
            if free:
                x, y = take()
                lv["cracks"].append([x, y])


def run_cells(lv, solution):
    """Every cell the winning run touches."""
    trace = []
    play(lv, arrows_of(lv, solution), trace=trace)
    cells = {c for c, _ in Board(lv).starts}
    for t in trace:
        cells.update(t)
    return cells


def tighten(lv, rng, goal, max_blocks, keep=2):
    """Blocks shortcuts: while a cheaper or a different solution exists, put a block
    on a cell only that solution uses. Returns the final solve result (or None)."""
    w = lv["w"]
    intended = run_cells(lv, lv["_arrows"])
    for _ in range(14):
        res = solve(lv, max_budget=goal, cap=12, node_cap=600_000)
        if res is None:
            return None
        if res["turns"] == goal and len(res["solutions"]) <= keep:
            return res
        if len(lv["blocks"]) >= max_blocks:
            return res
        # Pick an unwanted solution and block a cell only it visits.
        others = [s for s in res["solutions"] if sorted(map(tuple, s)) != sorted(map(tuple, lv["_arrows"]))]
        if not others:
            return res
        sol = rng.choice(others[:4])
        cells = run_cells(lv, sol) - intended
        b = Board(lv)
        cells = [c for c in cells if b.placeable[c] and c not in b.cracks]
        if not cells:
            return res
        c = rng.choice(cells)
        lv["blocks"].append([c % w, c // w])
    return solve(lv, max_budget=goal, cap=12, node_cap=600_000)


def features_used(lv, solution):
    """Which ideas the winning run actually uses."""
    ev = []
    play(lv, arrows_of(lv, solution), events=ev)
    kinds = {e[1] for e in ev}
    out = set()
    if "sign" in kinds:
        out.add("signs")
    if "bend" in kinds:
        out.add("bends")
    if "spinner" in kinds:
        out.add("spinners")
    if "portal" in kinds:
        out.add("portals")
    gate_cells = {g[1] * lv["w"] + g[0] for g in lv.get("gates", [])}
    if "switch" in kinds and gate_cells & run_cells(lv, solution):
        out.add("gates")
    if "crumble" in kinds and lv.get("cracks"):
        out.add("cracks")
    if any(len(d) > 2 for d in lv["dots"]) and len(lv["dots"]) >= 2:
        out.add("ordered")
    if len(lv["starts"]) > 1:
        out.add("twin")
    return out, ev


def signature(lv, solution):
    """Shape of the winning run: the sequence of turns (L, R, B) and what made them."""
    ev = []
    trace = []
    play(lv, arrows_of(lv, solution), events=ev, trace=trace)
    sig = ""
    for e in ev:
        if e[1] in ("arrow", "sign", "spinner", "bend"):
            sig += e[1][0].upper()
    return sig + "|%dx%d|%d" % (lv["w"], lv["h"], len(lv["dots"]))


def make_candidate(args):
    """One room, or None. args: (chapter, level number, seed), optionally followed by
    a (w, h) board, or by a brief that states the room outright instead of deriving
    it from the level number: {"turns", "size", "dots", "mix", "decoys", "density",
    "max_blocks", "keep", "stride"} (see `slot_brief`)."""
    chapter, n, seed, *sizes = args
    brief = sizes.pop(0) if sizes and isinstance(sizes[0], dict) else None
    rng = random.Random(seed)
    idea = chapter["idea"]
    order = [c["idea"] for c in CHAPTERS]
    earlier = [f for f in order[1:order.index(idea)]] if idea else []
    feats = [idea] if idea and idea not in ("ordered", "twin") else []
    if idea in ("ordered", "twin"):
        feats.append(idea)
    # From about level 16, mix in one earlier idea now and then.
    mix = brief["mix"] if brief else n >= 16 or (sizes and idea == "ordered")
    if mix and earlier and rng.random() < 0.55:
        extra = rng.choice([f for f in earlier if f not in ("twin",)])
        if extra not in feats:
            feats.append(extra)
    if brief:
        goal = brief["turns"]
        w, h = brief["size"]
        dots = max(2 if idea == "ordered" else 1, brief["dots"])
    else:
        goal = draft_turn_goal(n)
        w, h = sizes[0] if sizes else board_size(n, rng)
        dots = max(2 if idea == "ordered" else 1, dot_goal(n, rng))
    walk = Walk(rng, w, h, goal, dots, [f for f in feats if f not in ("ordered", "twin")], idea,
                (brief or {}).get("stride", (1, 1)))
    walk.feats = feats
    lv = walk.build()
    if lv is None:
        return None
    if not brief or brief.get("decoys", True):
        add_decoys(lv, rng, feats)
    add_blocks(lv, rng, rng.uniform(*(brief or {}).get("density", (0.08, 0.22))))
    # The intended run must still win (decoys and blocks sit off it).
    r, _ = play(lv, arrows_of(lv, lv["_arrows"]))
    if r != WIN:
        return None
    max_blocks = (brief or {}).get("max_blocks", int(w * h * 0.3))
    res = tighten(lv, rng, goal, max_blocks, (brief or {}).get("keep", 2))
    if res is None or res["turns"] != goal:
        return None
    sol = res["solutions"][0]
    used, ev = features_used(lv, sol)
    if idea and idea not in used:
        return None
    ticks = max(e[0] for e in ev)
    out = {k: v for k, v in lv.items() if not k.startswith("_") and v != []}
    out["turns"] = goal
    out["solution"] = [list(s) for s in sol]
    out["solutions"] = len(res["solutions"])
    out["ticks"] = ticks
    out["nodes"] = res["total"]
    out["sig"] = signature(lv, sol)
    if n > BASE_ROOMS and not brief:
        out["waypoints"] = sorted({e[0] for e in ev if e[1] in {"arrow", "portal", "bend", "spinner", "sign"}} | {ticks})
    out["uses"] = sorted(used)
    # Effort: a bigger search and a more unique answer read as harder.
    out["effort"] = effort_of(res["total"], len(lv["dots"]), ticks, len(res["solutions"]))
    return out


def effort_of(nodes, dots, ticks, solutions):
    """A bigger search, more dots, a longer run and a more unique answer read as harder."""
    return round(math.log10(1 + nodes) + 0.15 * dots + 0.02 * ticks - 0.35 * math.log2(solutions), 4)


# Hand-made opening rooms: each shows its chapter's idea as plainly as possible.
# (The others are the generator's gentlest room.) The solver still checks them.
INTROS = {
    # A sign turns the orb up; you add the turn into home.
    "ch2": {"w": 5, "h": 7, "starts": [[0, 6, 0]], "signs": [[2, 6, 3]], "dots": [[2, 4]], "home": [4, 2]},
    # A bend banks the orb up; the second bend is where it goes if you do nothing.
    "ch3": {"w": 5, "h": 7, "starts": [[0, 5, 0]], "bends": [[2, 5, 0], [2, 1, 1]], "dots": [[1, 5]], "home": [4, 3]},
    # The spinner sends the orb up, then turns: on the way back it sends it right.
    "ch5": {"w": 5, "h": 7, "starts": [[0, 3, 0]], "spinners": [[2, 3, 3]], "dots": [[2, 1]], "home": [4, 3]},
    # In one portal, out the other, still heading up.
    "ch6": {"w": 5, "h": 7, "starts": [[0, 6, 3]], "portals": [[0, 3, 4, 5]], "dots": [[0, 4]], "home": [2, 2]},
    # Dot 2 comes first but only counts after dot 1; home opens after both.
    "ch8": {"w": 5, "h": 7, "starts": [[2, 0, 1]], "dots": [[2, 2, 2], [2, 4, 1]], "home": [2, 1], "blocks": [[2, 6]]},
}


def finish_intro(cid):
    lv = json.loads(json.dumps(INTROS[cid]))
    res = solve(lv, max_budget=2, cap=8)
    if res is None or res["turns"] != 1 or len(res["solutions"]) != 1:
        raise SystemExit("%s: the opening room should need exactly one arrow, one way (%s)" % (cid, res))
    sol = res["solutions"][0]
    used, ev = features_used(lv, sol)
    out = dict(lv)
    out["turns"] = 1
    out["solution"] = [list(x) for x in sol]
    out["solutions"] = 1
    out["ticks"] = max(e[0] for e in ev)
    out["nodes"] = res["total"]
    out["sig"] = signature(lv, sol)
    out["uses"] = sorted(used)
    out["effort"] = 0.0
    return out


def build_chapter(ch, seed_base, pool):
    print("%s %s" % (ch["id"], ch["name"]), flush=True)
    levels = []
    by_goal = {}
    for n in range(1, BASE_ROOMS + 1):
        by_goal.setdefault(draft_turn_goal(n), []).append(n)
    picked = {}
    for goal, slots in sorted(by_goal.items()):
        want = len(slots) * 9 + 12
        cands = []
        seed = seed_base + goal * 100000
        tries = 0
        while len(cands) < want and tries < 40:
            tries += 1
            jobs = [(ch, slots[min(len(slots) - 1, (i % len(slots)))], seed + i) for i in range(160)]
            seed += 160
            for c in pool.imap_unordered(make_candidate, jobs, chunksize=4):
                if c is not None and c["solutions"] <= 3:
                    cands.append(c)
            print("  %d turns: %d candidates" % (goal, len(cands)), flush=True)
        # Unique answers first, then by effort; spread picks over the upper range.
        cands.sort(key=lambda c: c["effort"])
        unique = {}
        for c in cands:
            unique.setdefault(json.dumps({k: c[k] for k in ("w", "h", "starts", "home")}), c)
        cands = sorted(unique.values(), key=lambda c: c["effort"])
        m = len(cands)
        if m < len(slots):
            raise SystemExit("%s: only %d candidates for %d-turn levels" % (ch["id"], m, goal))
        lo = 0 if slots[0] == 1 else int(m * 0.15)
        k = len(slots)
        # Evenly spread over the upper range, so effort rises level by level; a pick
        # that repeats its neighbour's shape slides up to the next candidate.
        marks = [lo + int(round(j * (m - 1 - lo) / max(1, k - 1))) for j in range(k)]
        if slots[0] == 1:
            marks[0] = 0
        chosen = []
        prev_sig = picked[slots[0] - 1]["sig"] if slots[0] > 1 else None
        for j, mark in enumerate(marks):
            limit = marks[j + 1] if j + 1 < k else m
            i = max(mark, (cands.index(chosen[-1]) + 1) if chosen else mark)
            while i < limit - 1 and cands[i]["sig"] == prev_sig:
                i += 1
            if cands[i]["sig"] == prev_sig:
                # No room above: look back down, still above the previous pick.
                floor = cands.index(chosen[-1]) + 1 if chosen else 0
                for i2 in range(i - 1, floor - 1, -1):
                    if cands[i2]["sig"] != prev_sig:
                        i = i2
                        break
            if i >= m:
                raise SystemExit("%s: ran out of candidates at level %d" % (ch["id"], slots[j]))
            chosen.append(cands[i])
            prev_sig = cands[i]["sig"]
        for n, c in zip(slots, chosen):
            picked[n] = c
    if ch["id"] in INTROS:
        picked[1] = finish_intro(ch["id"])
    for n in range(1, BASE_ROOMS + 1):
        lv = dict(picked[n])
        lv["id"] = "%s_%02d" % (ch["id"], n)
        lv["number"] = n
        lv["difficulty"] = round(lv["turns"] + min(0.999, max(0.0, lv["effort"] / 12.0)), 4)
        if n == 1:
            lv["intro"] = True
        levels.append(lv)
    # Strictly rising difficulty inside each turn count (level 1 aside).
    for i in range(2, len(levels)):
        if levels[i]["difficulty"] <= levels[i - 1]["difficulty"]:
            levels[i]["difficulty"] = round(levels[i - 1]["difficulty"] + 0.0001, 4)
    return {"id": ch["id"], "name": ch["name"], "levels": levels}


def write_chapter(data):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, data["id"] + ".json")
    with open(path + ".tmp", "w") as f:
        f.write("{\"id\":%s,\"name\":%s,\"levels\":[\n" % (json.dumps(data["id"]), json.dumps(data["name"])))
        f.write(",\n".join(json.dumps(lv, separators=(",", ":")) for lv in data["levels"]))
        f.write("\n]}\n")
    os.replace(path + ".tmp", path)
    print("wrote", os.path.relpath(path, ROOT), flush=True)


def route_shape(lv):
    """Compare paths independent of their location, rotation, and reflection."""
    trace = [[start[1] * lv["w"] + start[0] for start in lv["starts"]]]
    play(lv, arrows_of(lv, lv["solution"]), trace=trace)
    origin_y, origin_x = divmod(trace[0][0], lv["w"])
    points = [(x - origin_x, y - origin_y) for row in trace for cell in row
              for y, x in [divmod(cell, lv["w"])]]
    return min(tuple((a * x, b * y) for x, y in axes)
               for axes in (points, [(y, x) for x, y in points])
               for a in (-1, 1) for b in (-1, 1))


def extend_chapter(ch, data, pool):
    """Add six-turn challenges without changing existing rooms or save IDs."""
    rooms = data["levels"][:BASE_ROOMS]
    if len(rooms) != BASE_ROOMS or any(room["turns"] != draft_turn_goal(n) for n, room in enumerate(rooms, 1)):
        raise SystemExit(f'{ch["id"]}: --extend works on a draft chapter; this one is already on '
                         "the pacing curve (draft it again, then --repace)")
    shapes = {route_shape(room) for room in rooms}
    candidates = []
    need = LEVELS_PER_CHAPTER - BASE_ROOMS
    first_seed = 51000041 + 100003 * CHAPTERS.index(ch)
    for batch in range(18):
        jobs = [(ch, BASE_ROOMS + 1 + i % need, first_seed + 96 * batch + i)
                for i in range(96)]
        for room in pool.imap(make_candidate, jobs, chunksize=2):
            if room is None or room["solutions"] != 1:
                continue
            shape = route_shape(room)
            if shape not in shapes:
                shapes.add(shape)
                beats = room.pop("waypoints")
                gaps = [b - a for a, b in zip([0] + beats, beats)]
                room["sig"] += "|" + ".".join(str(gap) for gap in gaps)
                candidates.append(room)
        print(f'{ch["id"]}: {len(candidates)} distinct challenges', flush=True)
        if len(candidates) >= 23 and len({room["sig"] for room in candidates}) >= need + 3:
            break
    candidates.sort(key=lambda room: room["effort"])
    selected = []
    previous = rooms[-1]
    used = set()
    for i in range(need):
        mark = min(len(candidates) - (need - i) - 2, round(len(candidates) * i / need))
        mark = max(0, mark)
        eligible = [room for room in candidates[mark:]
                    if room["sig"] not in used and room["sig"] != previous["sig"]
                    and (i == 0 or room["effort"] > previous["effort"])]
        if not eligible:
            eligible = [room for room in candidates
                        if room["sig"] not in used and room["sig"] != previous["sig"]
                        and (i == 0 or room["effort"] > previous["effort"])]
        if not eligible:
            raise ValueError(f'{ch["id"]}: not enough varied six-turn challenges')
        previous = eligible[-1] if i == need - 1 else eligible[0]
        selected.append(previous)
        used.add(previous["sig"])
    for number, room in enumerate(selected, BASE_ROOMS + 1):
        room["id"] = f'{ch["id"]}_{number:02d}'
        room["number"] = number
        room["difficulty"] = round(room["turns"] + room["effort"] / 12.0, 4)
        rooms.append(room)
    return {**data, "levels": rooms}


def repair_chapter(ch, data, pool):
    """Replace rooms whose winning route repeats another room in the chapter."""
    rooms = data["levels"]
    shapes = set()
    occupied = {route_shape(room) for room in rooms}
    for i, old in enumerate(rooms):
        shape = route_shape(old)
        if shape not in shapes:
            shapes.add(shape)
            continue
        if old["turns"] >= 6:
            raise ValueError(f'{old["id"]}: rebuild the six-turn challenges')
        target = old["effort"]
        seed = 7600061 + 100003 * CHAPTERS.index(ch) + 1009 * i
        neighbors = {room["sig"] for room in rooms[max(0, i - 1):i + 2]}
        best = None
        for batch in range(5):
            jobs = [(ch, draft_number(old["turns"]), seed + 72 * batch + n) for n in range(72)]
            for candidate in pool.imap(make_candidate, jobs, chunksize=3):
                if not candidate or candidate["solutions"] > 3 or candidate["sig"] in neighbors:
                    continue
                if route_shape(candidate) in occupied:
                    continue
                if best is None or abs(candidate["effort"] - target) < abs(best["effort"] - target):
                    best = candidate
            if best is not None and abs(best["effort"] - target) < 0.22:
                break
        if best is None:
            raise ValueError(f'{old["id"]}: could not replace the repeated route')
        best.update({key: old[key] for key in ("id", "number", "difficulty")})
        occupied.add(route_shape(best))
        rooms[i] = best
        print(f'{old["id"]}: replaced a repeated route', flush=True)
    return data


# These are the only fixture types the generator can place off the intended
# route as decoration. Start, home, dots, portals and switches define the room.
REMOVABLE_FIXTURES = ("signs", "bends", "spinners", "gates", "cracks", "blocks")
COORDINATE_LISTS = ("starts", "dots", "signs", "bends", "spinners", "switches",
                    "gates", "cracks", "blocks", "solution")


def solution_set(result, turns, offset=(0, 0)):
    if result is None or result["turns"] != turns:
        return None
    dx, dy = offset
    return {tuple(sorted((x + dx, y + dy, direction) for x, y, direction in route))
            for route in result["solutions"]}


def room_bounds(room, solutions):
    """Minimum box containing the playable routes and every fixture in the room."""
    width = room["w"]
    cells = set()
    for route in solutions:
        cells.update(divmod(cell, width)[::-1] for cell in run_cells(room, route))
    cells.add(tuple(room["home"]))
    for key in COORDINATE_LISTS:
        cells.update(tuple(item[:2]) for item in room.get(key, []))
    for portal in room.get("portals", []):
        cells.update((tuple(portal[:2]), tuple(portal[2:4])))
    xs, ys = zip(*cells)
    return min(xs), min(ys), max(xs), max(ys)


def trim_bounds(room, solutions):
    """The box the layout pass trims a board to: `room_bounds`, widened to MIN_SIDE
    cells a side where the board has the room."""
    x, y, right, bottom = room_bounds(room, solutions)

    def widen(low, high, size):
        while high - low + 1 < MIN_SIDE and (low > 0 or high < size - 1):
            if high < size - 1 and size - 1 - high >= low:
                high += 1
            else:
                low -= 1
        return low, high

    x, right = widen(x, right, room["w"])
    y, bottom = widen(y, bottom, room["h"])
    return x, y, right, bottom


def crop_room(room, bounds):
    x, y, right, bottom = bounds
    result = {**room, "w": right - x + 1, "h": bottom - y + 1}
    result["home"] = [room["home"][0] - x, room["home"][1] - y]
    for key in COORDINATE_LISTS:
        if key in result:
            result[key] = [[a - x, b - y, *extra] for a, b, *extra in room[key]]
    if "portals" in room:
        result["portals"] = [[a - x, b - y, c - x, d - y] for a, b, c, d in room["portals"]]
    return result


def spare_fixtures(room, solutions):
    visited = set().union(*(run_cells(room, route) for route in solutions))
    intro = INTROS.get(room["id"].rsplit("_", 1)[0], {}) if room.get("intro") else {}
    width = room["w"]
    for key in REMOVABLE_FIXTURES:
        # The authored second bend in Bank's tutorial demonstrates the wrong turn.
        # The tutorial shapes are compared before any cropping so they stay intact.
        if key != "blocks" and key in intro:
            continue
        for index, tile in enumerate(room.get(key, [])):
            if tile[0] + width * tile[1] not in visited:
                yield key, index


def without_fixture(room, key, index):
    tiles = room[key]
    return {**room, key: tiles[:index] + tiles[index + 1:]}


def curate_room(original):
    """Remove scenery that doesn't change the set of minimum-arrow solutions."""
    room = original
    turns = room["turns"]
    result = solve(room, max_budget=turns, cap=4)
    routes = solution_set(result, turns)
    if routes is None or len(routes) > 3:
        raise ValueError(f'{room["id"]}: unexpected minimum-arrow routes')
    removed = {key: 0 for key in REMOVABLE_FIXTURES}
    trims = 0
    def accept(candidate):
        nonlocal room, result, routes, trims
        bounds = trim_bounds(candidate, routes)
        dx, dy, right, bottom = bounds
        if bounds != (0, 0, candidate["w"] - 1, candidate["h"] - 1):
            trimmed = crop_room(candidate, bounds)
            solved = solve(trimmed, max_budget=turns, cap=len(routes) + 1)
            if solution_set(solved, turns, (dx, dy)) == routes:
                room, result = trimmed, solved
                routes = solution_set(solved, turns)
                trims += 1
                return True
        solved = solve(candidate, max_budget=turns, cap=len(routes) + 1)
        if solution_set(solved, turns) == routes:
            room, result = candidate, solved
            return True
        return False

    while True:
        fixtures = list(spare_fixtures(room, routes))
        if fixtures:
            # Try the whole group first. Decorative walls often vanish together,
            # and testing on the compact board avoids searching its empty margins.
            bulk = room
            for key, index in reversed(fixtures):
                bulk = without_fixture(bulk, key, index)
            if accept(bulk):
                for key, _ in fixtures:
                    removed[key] += 1
                continue
        accepted = False
        for key, index in reversed(fixtures):
            # A crop changes coordinates but keeps the order of every fixture list.
            if accept(without_fixture(room, key, index)):
                removed[key] += 1
                accepted = True
        if accepted:
            continue
        bounds = trim_bounds(room, routes)
        if bounds != (0, 0, room["w"] - 1, room["h"] - 1):
            old_trims = trims
            accept(room)
            if trims != old_trims:
                continue
        break
    room = {key: value for key, value in room.items() if value != []}
    room["nodes"] = result["total"]
    room["effort"] = effort_of(result["total"], len(room["dots"]), room["ticks"], len(routes))
    shape = route_shape(room)
    if shape != route_shape(original):
        raise ValueError(f'{room["id"]}: the intended route changed')
    room["sig"] = hashlib.blake2s(repr(shape).encode(), digest_size=8).hexdigest()
    return room, removed, trims


def describe_curation(data, audited):
    walls = sum(removed["blocks"] for _, removed, _ in audited)
    other = sum(sum(removed.values()) - removed["blocks"] for _, removed, _ in audited)
    trimmed = sum(trims > 0 for _, _, trims in audited)
    changed = sum(bool(sum(removed.values()) or trims) for _, removed, trims in audited)
    print(f'{data["id"]}: {changed} refined rooms, {walls} blocks and {other} extra fixtures removed, {trimmed} tighter boards',
          flush=True)
    return {**data, "levels": [room for room, _, _ in audited]}


def curate_chapter(data, pool):
    return describe_curation(data, list(pool.imap(curate_room, data["levels"], chunksize=2)))


def curate_campaign(pool, want):
    chapters = {}
    jobs = []
    for ch in CHAPTERS:
        if want and ch["id"] not in want:
            continue
        with open(os.path.join(OUT_DIR, ch["id"] + ".json")) as source:
            chapters[ch["id"]] = json.load(source)
        jobs.extend(chapters[ch["id"]]["levels"])
    jobs.sort(key=lambda room: (room["turns"], room["effort"]), reverse=True)
    audited = {cid: [] for cid in chapters}
    for entry in pool.imap_unordered(curate_room, jobs, chunksize=1):
        cid = entry[0]["id"].rsplit("_", 1)[0]
        results = audited[cid]
        results.append(entry)
        if len(results) == len(chapters[cid]["levels"]):
            results.sort(key=lambda result: result[0]["number"])
            write_chapter(describe_curation(chapters[cid], results))


def route_rhythm(room):
    """Direction pattern and straight-leg lengths of the canonical winning route."""
    shape = route_shape(room)
    steps = ((bx - ax, by - ay) for (ax, ay), (bx, by) in zip(shape, shape[1:]))
    legs = [(direction, sum(1 for _ in group)) for direction, group in groupby(steps)]
    return tuple(direction for direction, _ in legs), tuple(length for _, length in legs)


def layout_shape(room):
    """Compare board furniture, including directions, under all grid symmetries."""
    variants = []
    fixtures = ("starts", "dots", "signs", "bends", "spinners", "switches", "gates", "cracks", "blocks")
    vectors = list(zip(DX, DY))
    for swap in (False, True):
        width, height = (room["h"], room["w"]) if swap else (room["w"], room["h"])
        for sx in (-1, 1):
            for sy in (-1, 1):
                def point(x, y):
                    x, y = (y, x) if swap else (x, y)
                    return x if sx > 0 else width - 1 - x, y if sy > 0 else height - 1 - y

                def direction(d):
                    x, y = vectors[d][::-1] if swap else vectors[d]
                    return vectors.index((x * sx, y * sy))

                def tile(key, x, y, *data):
                    if key in ("starts", "signs", "spinners"):
                        data = [direction(data[0])]
                    elif key == "bends":
                        out = direction(BEND[data[0]][0])
                        data = [0 if BEND[0][direction(0)] == out else 1]
                    return (*point(x, y), *data)

                groups = tuple(tuple(sorted(tile(key, *item) for item in room.get(key, [])))
                               for key in fixtures)
                portals = tuple(sorted(tuple(sorted((point(x, y), point(a, b))))
                                       for x, y, a, b in room.get("portals", [])))
                variants.append((width, height, point(*room["home"]), groups, portals))
    return min(variants)


def similar_room(rhythm, routes):
    directions, lengths = rhythm
    for other_lengths, room_id in routes[directions]:
        if sum(abs(a - b) for a, b in zip(lengths, other_lengths)) <= 1:
            return room_id
    return ""


def read_campaign():
    campaign = {}
    for chapter in CHAPTERS:
        with open(os.path.join(OUT_DIR, chapter["id"] + ".json")) as source:
            campaign[chapter["id"]] = json.load(source)
    return campaign


def diversify_campaign(pool):
    campaign = read_campaign()
    routes = defaultdict(list)
    repeats = []
    changed = set()
    # Protect openings that introduce a new mechanic, then keep the first
    # occurrence of each route and replace its near copies.
    ordered = [(chapter, room) for chapter in CHAPTERS
               for room in campaign[chapter["id"]]["levels"]]
    ordered.sort(key=lambda item: not item[1].get("intro", False))
    for chapter, room in ordered:
        rhythm = route_rhythm(room)
        similar = similar_room(rhythm, routes)
        if similar and not room.get("intro", False):
            repeats.append((chapter, room, similar))
            continue
        if similar:
            raise ValueError(f'{room["id"]}: tutorial is too close to {similar}')
        routes[rhythm[0]].append((rhythm[1], room["id"]))
    print(f"{len(repeats)} repeated or near-identical routes to replace", flush=True)
    for chapter, old, similar in repeats:
        number = old["number"]
        seed = 921713 + 110003 * CHAPTERS.index(chapter) + number * 509
        replacement = None
        for batch in range(12):
            dimensions = ((6, 8), (7, 9), (8, 7), (8, 9), (9, 8), (9, 10))
            jobs = [(chapter, draft_number(old["turns"]), seed + 72 * batch + i,
                     dimensions[(batch + i // 12) % len(dimensions)]) for i in range(72)]
            candidates = []
            for candidate in pool.imap(make_candidate, jobs, chunksize=3):
                if not candidate or candidate["solutions"] > (1 if old["turns"] >= 6 else 3):
                    continue
                candidate.pop("waypoints", None)
                rhythm = route_rhythm(candidate)
                if not similar_room(rhythm, routes):
                    candidates.append((candidate, rhythm))
            candidates.sort(key=lambda pair: abs(pair[0]["effort"] - old["effort"]))
            for candidate, rhythm in candidates:
                candidate.update({key: old[key] for key in ("id", "number", "difficulty")})
                try:
                    candidate, _, _ = curate_room(candidate)
                except ValueError:
                    continue
                if check_curated_room(candidate):
                    continue
                replacement = candidate
                routes[rhythm[0]].append((rhythm[1], candidate["id"]))
                break
            if replacement:
                break
        if not replacement:
            raise ValueError(f'{old["id"]}: no distinct replacement for route shared with {similar}')
        campaign[chapter["id"]]["levels"][number - 1] = replacement
        changed.add(chapter["id"])
        print(f'{old["id"]}: replaced route similar to {similar}', flush=True)
    for cid in sorted(changed):
        write_chapter(campaign[cid])


# --- Pacing --------------------------------------------------------------------
# `--repace` lays every chapter out on `turn_goal`: it keeps the opening room, keeps
# the stored rooms that fit, makes the extra low-turn rooms the gentle curve needs,
# and orders each turn count from its gentlest room to its hardest.

IDEA_TILES = {"signs": ("signs",), "bends": ("bends",), "spinners": ("spinners",),
              "gates": ("switches", "gates"), "portals": ("portals",), "cracks": ("cracks",)}


def ideas_on(room):
    """Every idea that is on the board, whether the winning run uses it or not."""
    found = {idea for idea, keys in IDEA_TILES.items() if any(room.get(key) for key in keys)}
    if any(len(dot) > 2 for dot in room["dots"]):
        found.add("ordered")
    if len(room["starts"]) > 1:
        found.add("twin")
    return found


def band_levels(cid):
    """{turns: [level numbers]} for a chapter."""
    bands = defaultdict(list)
    for n in range(1, LEVELS_PER_CHAPTER + 1):
        bands[turn_goal(n, cid)].append(n)
    return bands


def band_place(cid, n):
    """Level n's turns, and how far through that turn count it sits (0 to 1)."""
    turns = turn_goal(n, cid)
    levels = band_levels(cid)[turns]
    return turns, (n - levels[0]) / max(1, len(levels) - 1)


def chapter_idea(cid):
    return next(ch["idea"] for ch in CHAPTERS if ch["id"] == cid)


def slot_limits(cid, n):
    """The most a room may hold at level n while the player is still learning: board
    area, longest and shortest side, dots, blocks, and the narrowest board allowed.
    Rooms with four turns or more have no limits (None)."""
    turns, f = band_place(cid, n)
    if turns == 1:
        two_dots = f >= 0.5 or chapter_idea(cid) == "ordered"
        return {"area": round(16 + 14 * f), "side": 5 if f < 0.5 else 6, "short": 5, "narrow": MIN_SIDE,
                "dots": 2 if two_dots else 1, "blocks": 1}
    if turns == 2:
        early = f < 0.5
        return {"area": round(20 + 22 * f), "side": 6 if early else 7, "short": 6, "narrow": MIN_SIDE,
                "dots": 2 if early else 3, "blocks": 1 if early else 2}
    if turns == 3:
        return {"area": round(32 + 31 * f), "side": 9, "short": 7, "narrow": 1, "dots": 4, "blocks": 3}
    return None


def fits(room, limits):
    if limits is None:
        return True
    w, h = room["w"], room["h"]
    return (w * h <= limits["area"] and max(w, h) <= limits["side"]
            and limits["narrow"] <= min(w, h) <= limits["short"]
            and len(room["dots"]) <= limits["dots"] and len(room.get("blocks", [])) <= limits["blocks"])


def slot_target(cid, n):
    """What level n is aiming for: (effort, board area, dots). Each rises through its
    turn count, so boards and dot counts grow with the level number."""
    turns, f = band_place(cid, n)
    if turns == 1:
        return 0.9 + 1.1 * f, 9 + 15 * f, 1 + f
    if turns == 2:
        return 1.5 + 1.5 * f, 14 + 20 * f, 1.5 + 1.5 * f
    return 2.4 + 1.8 * f, 20 + 26 * f, 3 + f


def slot_brief(cid, n, rng):
    """What to ask the generator for at level n (one, two or three turns)."""
    turns, f = band_place(cid, n)
    if turns == 1:
        sizes = ([(3, 4), (4, 3), (4, 4), (3, 5), (5, 3)] if f < 0.34
                 else [(4, 4), (4, 5), (5, 4), (5, 5)] if f < 0.67
                 else [(4, 5), (5, 4), (5, 5), (5, 6), (6, 5)])
        return {"turns": 1, "size": rng.choice(sizes), "dots": 1 if f < 0.5 else rng.choice([1, 2]),
                "mix": False, "decoys": False, "density": (0.0, 0.06), "max_blocks": 1, "keep": 3,
                "stride": (rng.randint(1, 4), rng.randint(1, 4))}
    if turns == 2 and f < 0.5:
        return {"turns": 2, "size": rng.choice([(4, 4), (4, 5), (5, 4), (5, 5), (5, 6), (6, 5)]),
                "dots": rng.choice([1, 2]), "mix": False, "decoys": False, "density": (0.0, 0.08),
                "max_blocks": 1, "keep": 3, "stride": (rng.randint(1, 2), rng.randint(1, 2))}
    if turns == 2:
        return {"turns": 2, "size": rng.choice([(5, 5), (5, 6), (6, 5), (6, 6), (6, 7), (7, 6)]),
                "dots": rng.choice([2, 3]), "mix": False, "decoys": True, "density": (0.03, 0.14),
                "max_blocks": 2, "keep": 3}
    sizes = [(5, 6), (6, 5), (6, 6), (6, 7), (7, 6)] if f < 0.5 else [(6, 6), (6, 7), (7, 6), (7, 7), (6, 8), (8, 6)]
    return {"turns": 3, "size": rng.choice(sizes), "dots": 3 if f < 0.3 else rng.choice([3, 4]),
            "mix": True, "decoys": True, "max_blocks": 3}


def make_paced(args):
    """A generated room, laid out and audited exactly like a shipped one, or None.
    args: (chapter, level number, seed, brief or None for a draft-curve room)."""
    chapter, n, seed, brief = args
    room = make_candidate((chapter, n, seed, brief) if brief else (chapter, n, seed))
    if room is None or room["solutions"] > (1 if room["turns"] >= 6 else 3):
        return None
    room.pop("waypoints", None)
    room["id"] = chapter["id"] + "_00"
    room["number"] = n
    try:
        room, _, _ = curate_room(room)
    except ValueError:
        return None
    return None if check_curated_room(room) else room


def widen_room(room):
    """A stored room narrower than MIN_SIDE with a spare row or column of floor added,
    if it still plays the same way (same turns, at most three answers); else None."""
    while min(room["w"], room["h"]) < MIN_SIDE:
        w, h = room["w"], room["h"]
        grown = None
        for bounds in ([(0, 0, w, h - 1), (-1, 0, w - 1, h - 1)] if w < MIN_SIDE
                       else [(0, 0, w - 1, h), (0, -1, w - 1, h - 1)]):
            wider = crop_room(room, bounds)
            result = solve(wider, max_budget=room["turns"], cap=12)
            if result is None or result["turns"] != room["turns"] or len(result["solutions"]) > 3:
                continue
            wider["solutions"] = len(result["solutions"])
            wider["nodes"] = result["total"]
            wider["effort"] = effort_of(result["total"], len(wider["dots"]), wider["ticks"], wider["solutions"])
            if not check_curated_room(wider):
                grown = wider
                break
        if grown is None:
            return None
        room = grown
    return room


def traits(room):
    """A room's winning route and layout, as compared for sameness (kept on the room
    under "_traits" while the pacing pass runs)."""
    if "_traits" not in room:
        directions, lengths = route_rhythm(room)
        room["_traits"] = {"shape": route_shape(room), "layout": layout_shape(room),
                           "directions": directions, "lengths": lengths}
    return room["_traits"]


def routes_compared(cid, turns, other_cid, other_turns):
    """Whether two rooms' winning routes must differ. Inside a chapter, always. Across
    chapters, from two turns up: a one-arrow room can only be an L, and there are not
    enough different Ls for every chapter to have its own (the layouts still differ)."""
    return cid == other_cid or (turns >= 2 and other_turns >= 2)


class Sameness:
    """The rooms already in the campaign, and whether a new one repeats any of them."""

    def __init__(self):
        self.layouts = {}
        self.shapes = defaultdict(list)
        self.routes = defaultdict(list)

    def add(self, room, cid):
        t = traits(room)
        self.layouts[t["layout"]] = room["id"]
        self.shapes[t["shape"]].append((room["id"], cid, room["turns"]))
        self.routes[t["directions"]].append((t["lengths"], room["id"], cid, room["turns"]))

    def clash(self, room, cid):
        """The id of a room this one copies or nearly copies, or ""."""
        t = traits(room)
        if t["layout"] in self.layouts:
            return self.layouts[t["layout"]]
        for other, other_cid, turns in self.shapes[t["shape"]]:
            if routes_compared(cid, room["turns"], other_cid, turns):
                return other
        for lengths, other, other_cid, turns in self.routes[t["directions"]]:
            if (routes_compared(cid, room["turns"], other_cid, turns)
                    and sum(abs(a - b) for a, b in zip(t["lengths"], lengths)) <= 1):
                return other
        return ""


def alike(a, b):
    """Two rooms of one chapter that play the same, or nearly the same, route."""
    ta, tb = traits(a), traits(b)
    return (ta["layout"] == tb["layout"] or ta["shape"] == tb["shape"]
            or (ta["directions"] == tb["directions"]
                and sum(abs(x - y) for x, y in zip(ta["lengths"], tb["lengths"])) <= 1))


def fill_band(cid, levels, rooms):
    """Picks one room per level from `rooms`, gentlest first, so effort never falls,
    every room fits its level's limits and sits near its target, and no two picks play
    alike. Stored rooms are preferred over new ones. Returns the picks, or None.
    (A bounded search: the first full set it finds is good, later ones are better.)"""
    rooms = sorted(rooms, key=lambda room: (room["effort"], room["sig"]))
    limits = [slot_limits(cid, n) for n in levels]
    targets = [slot_target(cid, n) for n in levels]
    inf = float("inf")

    def cost(room, j):
        if not fits(room, limits[j]):
            return inf
        effort, area, dots = targets[j]
        return (abs(room["effort"] - effort) + 0.04 * abs(room["w"] * room["h"] - area)
                + 0.25 * abs(len(room["dots"]) - dots) - (0.0 if room.get("_new") else 0.8))

    costs = [[cost(room, j) for room in rooms] for j in range(len(levels))]
    if any(min(row, default=inf) == inf for row in costs):
        return None
    # The least the levels from j on can still cost, to cut the search short.
    least = [0.0] * (len(levels) + 1)
    for j in range(len(levels) - 1, -1, -1):
        least[j] = least[j + 1] + min(costs[j])
    clashes = {}

    def clash(a, b):
        if (a, b) not in clashes:
            clashes[(a, b)] = alike(rooms[a], rooms[b])
        return clashes[(a, b)]

    best = [inf, None]
    budget = [60000]

    def search(j, first, chosen, total):
        if j == len(levels):
            best[:] = [total, list(chosen)]
            return
        # Rooms are in effort order, so taking them left to right keeps effort rising.
        last = len(rooms) - (len(levels) - j)
        options = sorted((costs[j][i], i) for i in range(first, last + 1) if costs[j][i] < inf)
        tried = 0
        for price, i in options:
            if budget[0] <= 0 or tried >= 6 or total + price + least[j + 1] >= best[0]:
                break
            if any(clash(k, i) for k in chosen):
                continue
            budget[0] -= 1
            tried += 1
            chosen.append(i)
            search(j + 1, i + 1, chosen, total + price)
            chosen.pop()

    search(0, 0, [], 0.0)
    return [rooms[i] for i in best[1]] if best[1] else None


def spread(rooms, count):
    """`count` rooms from a list sorted by effort: evenly spread, ending on the hardest."""
    last = len(rooms) - 1
    return [rooms[round(j * last / max(1, count - 1))] for j in range(count)]


def repace_campaign(pool, want):
    campaign = read_campaign()
    doing = [ch for ch in CHAPTERS if not want or ch["id"] in want]
    fixed = {}   # rooms that stay whatever happens: untouched chapters, opening rooms, 4+ turns
    stored = {}  # per chapter and turn count (1 to 3): stored rooms that could stay
    short = {}   # per chapter: turn counts of four or more with too few stored rooms
    for ch in CHAPTERS:
        cid = ch["id"]
        rooms = campaign[cid]["levels"]
        if ch not in doing:
            fixed[cid] = rooms
            continue
        if not rooms[0].get("intro"):
            raise SystemExit(f"{cid}: level 1 should be the opening room")
        bands = band_levels(cid)
        fixed[cid] = [rooms[0]]
        stored[cid] = {}
        short[cid] = {}
        for turns in sorted(bands):
            have = sorted((room for room in rooms[1:] if room["turns"] == turns),
                          key=lambda room: (room["effort"], room["sig"]))
            if turns >= 4:
                count = len(bands[turns])
                if len(have) < count:
                    short[cid][turns] = have
                else:
                    # Surplus: keep a spread of the six-turn rooms, the gentler others.
                    fixed[cid] += spread(have, count) if turns == 6 else have[:count]
                continue
            keep = []
            for room in have:
                if turns <= 2 and ideas_on(room) - {ch["idea"]}:
                    continue  # earlier ideas come back from three turns on
                if turns <= 2 and min(room["w"], room["h"]) < MIN_SIDE:
                    room = widen_room(room)
                    if room is None:
                        continue
                if any(fits(room, slot_limits(cid, n)) for n in bands[turns]):
                    keep.append(room)
            stored[cid][turns] = keep

    def known(cid, turns):
        """Everything a new room for this chapter and turn count must differ from."""
        same = Sameness()
        for other, rooms in fixed.items():
            for room in rooms:
                same.add(room, other)
        for other, by_turns in stored.items():
            for t, rooms in by_turns.items():
                if (other, t) != (cid, turns):
                    for room in rooms:
                        same.add(room, other)
        return same

    for ch in doing:
        cid = ch["id"]
        index = CHAPTERS.index(ch)
        bands = band_levels(cid)
        report = []
        for turns in sorted(bands):
            levels = [n for n in bands[turns] if n > 1]
            easy = turns <= 3
            have = stored[cid][turns] if easy else short[cid].get(turns)
            if have is None:
                continue
            same = known(cid, turns)
            fresh = []
            per_shape = defaultdict(int)
            seed = 8300009 + 100003 * index + 10007 * turns
            picks = None
            for batch in range(60):
                picks = fill_band(cid, levels, have + fresh) if easy else None
                if not easy and len(have) + len(fresh) >= len(levels):
                    rooms = sorted(have + fresh, key=lambda room: (room["effort"], room["sig"]))
                    picks = spread(rooms, len(levels)) if turns == 6 else rooms[:len(levels)]
                if picks and (not easy or len(have) >= len(levels) or len(fresh) >= 4 * len(levels) or batch >= 8):
                    break
                jobs = []
                for i in range(160):
                    n = levels[i % len(levels)]
                    job_seed = seed + 160 * batch + i
                    brief = slot_brief(cid, n, random.Random(job_seed * 7919 + 13)) if easy else None
                    jobs.append((ch, n if easy else draft_number(turns), job_seed, brief))
                for room in pool.imap(make_paced, jobs, chunksize=4):
                    if room is None or same.clash(room, cid):
                        continue
                    if not any(fits(room, slot_limits(cid, n)) for n in levels):
                        continue
                    shape = traits(room)["shape"]
                    if per_shape[shape] >= 3 or any(traits(room)["layout"] == traits(other)["layout"]
                                                     for other in have + fresh):
                        continue
                    per_shape[shape] += 1
                    room["_new"] = True
                    fresh.append(room)
                print(f"  {cid}, {turns} turns: {len(have)} stored, {len(fresh)} new candidates", flush=True)
            if not picks:
                raise SystemExit(f"{cid}: could not fill the {turns}-turn levels")
            was = sum(1 for room in campaign[cid]["levels"][1:] if room["turns"] == turns)
            made = sum(1 for room in picks if room.get("_new"))
            report.append(f"{turns} turns: {len(picks) - made} kept, {made} new, {was - len(picks) + made} dropped")
            # From here on these are part of the campaign for everything made after.
            if easy:
                stored[cid][turns] = picks
            else:
                fixed[cid] += picks
        rooms = fixed[cid] + [room for turns in stored[cid] for room in stored[cid][turns]]
        rooms = [rooms[0]] + sorted(rooms[1:], key=lambda room: (room["turns"], room["effort"], room["sig"]))
        levels = []
        for number, room in enumerate(rooms, start=1):
            room = {key: value for key, value in room.items()
                    if not key.startswith("_") and key not in ("id", "number", "difficulty", "intro")}
            if room["turns"] != turn_goal(number, cid):
                raise SystemExit(f"{cid}: level {number} came out with {room['turns']} turns")
            room["id"] = "%s_%02d" % (cid, number)
            room["number"] = number
            room["difficulty"] = round(room["turns"] + min(0.999, max(0.0, room["effort"] / 12.0)), 4)
            if number == 1:
                # The opening room stays exactly as it is.
                room["difficulty"] = rooms[0]["difficulty"]
                room["intro"] = True
            elif room["difficulty"] <= levels[-1]["difficulty"]:
                room["difficulty"] = round(levels[-1]["difficulty"] + 0.0001, 4)
            if levels and room["sig"] == levels[-1]["sig"]:
                raise SystemExit(f"{cid}: levels {number - 1} and {number} play the same shape")
            levels.append(room)
        if len(levels) != LEVELS_PER_CHAPTER:
            raise SystemExit(f"{cid}: {len(levels)} levels")
        print(f"{cid}: " + "; ".join(report), flush=True)
        write_chapter({**campaign[cid], "levels": levels})


def print_table(want):
    """Every level's turns, board, dots, blocks, answers and effort, to eyeball the ramp."""
    campaign = read_campaign()
    for ch in CHAPTERS:
        if want and ch["id"] not in want:
            continue
        print(f'{ch["id"]} {ch["name"]}')
        print("  lv turns board dots blocks ways effort  diff    ideas")
        for room in campaign[ch["id"]]["levels"]:
            print("  %2d   %d   %dx%d   %d     %d     %d   %5.2f  %.4f  %s" % (
                room["number"], room["turns"], room["w"], room["h"], len(room["dots"]),
                len(room.get("blocks", [])), room["solutions"], room["effort"], room["difficulty"],
                ",".join(sorted(ideas_on(room)))))


def check_pacing(cid, rooms):
    """The curve: turns per level, a gentle start, and rooms that get harder."""
    problems = []
    idea = chapter_idea(cid)
    if not rooms[0].get("intro") or rooms[0]["turns"] != 1:
        problems.append(f"{cid}: level 1 should be the one-turn opening room")
    for number, room in enumerate(rooms, start=1):
        rid = room["id"]
        turns = turn_goal(number, cid)
        if room["id"] != "%s_%02d" % (cid, number) or room["number"] != number:
            problems.append(f"{rid}: is not numbered as level {number}")
        if room["turns"] != turns:
            problems.append(f'{rid}: gives {room["turns"]} turns, the curve says {turns}')
        if number == 1:
            continue
        before = rooms[number - 2]
        if room["difficulty"] <= before["difficulty"]:
            problems.append(f"{rid}: is not harder than the level before")
        if number > 2 and room["turns"] == before["turns"] and room["effort"] < before["effort"]:
            problems.append(f"{rid}: took less effort than the level before")
        if not fits(room, slot_limits(cid, number)):
            problems.append(f'{rid}: too much for level {number} ({room["w"]}x{room["h"]}, '
                            f'{len(room["dots"])} dots, {len(room.get("blocks", []))} blocks)')
        if turns <= 2 and ideas_on(room) - {idea}:
            problems.append(f"{rid}: brings back an earlier idea before the three-turn levels")
        if turns <= 2 and room["solutions"] > 3 or turns >= 6 and room["solutions"] != 1:
            problems.append(f"{rid}: has {room['solutions']} answers")
    return problems


def check_room(lv, check_layout=False):
    r, state = play(lv, arrows_of(lv, lv["solution"]))
    res = solve(lv, max_budget=lv["turns"], cap=12)
    if r != WIN or state.tick != lv["ticks"]:
        return f'{lv["id"]}: stored route or ticks differ'
    if res is None or res["turns"] != lv["turns"]:
        return f'{lv["id"]}: could not confirm minimum turn count'
    if lv["turns"] >= 6 and len(res["solutions"]) != 1:
        return f'{lv["id"]}: challenge expected exactly one solution'
    if len(res["solutions"]) != lv["solutions"]:
        return f'{lv["id"]}: recorded solution count differs'
    if check_layout:
        return check_fixtures(lv, solution_set(res, lv["turns"]))
    return ""


def check_fixtures(lv, routes):
    turns = lv["turns"]
    bounds = trim_bounds(lv, routes)
    if bounds != (0, 0, lv["w"] - 1, lv["h"] - 1):
        return f'{lv["id"]}: unused board edges'
    for key, index in spare_fixtures(lv, routes):
        result = solve(without_fixture(lv, key, index), max_budget=turns, cap=len(routes) + 1)
        if result is None:
            return f'{lv["id"]}: could not prove why {key} fixture {index + 1} is needed'
        if solution_set(result, turns) == routes:
            return f'{lv["id"]}: spare {key} fixture {index + 1}'
    return ""


def check_curated_room(lv):
    return check_room(lv, check_layout=True)


def check_all(pool, want, check_layout=False):
    bad = 0
    count = 0
    check = check_curated_room if check_layout else check_room
    same = Sameness()
    campaign = read_campaign()
    for ch in CHAPTERS:
        if want and ch["id"] not in want:
            continue
        rooms = campaign[ch["id"]]["levels"]
        for problem in check_pacing(ch["id"], rooms):
            print("BAD", problem, flush=True)
            bad += 1
        for room in rooms:
            # No copied layouts anywhere; no repeated or near-identical winning routes
            # (see `routes_compared` for the one-arrow rooms of different chapters).
            copied = same.clash(room, ch["id"])
            if copied:
                print(f'BAD {room["id"]}: layout or route too similar to {copied}', flush=True)
                bad += 1
            same.add(room, ch["id"])
        shapes = {route_shape(room) for room in rooms}
        if len(rooms) != LEVELS_PER_CHAPTER or len(shapes) != len(rooms):
            print(f'BAD {ch["id"]}: {len(rooms)} rooms, {len(shapes)} distinct routes', flush=True)
            bad += 1
        for problem in pool.imap(check, rooms, chunksize=2):
            if problem:
                print("BAD", problem, flush=True)
                bad += 1
        count += len(rooms)
        print(f'{ch["id"]}: checked {len(rooms)} minimum turn counts', flush=True)
    print(f"checked {count} rooms, {bad} problems", flush=True)
    return int(bad > 0)


def main(argv):
    want = [a for a in argv if a.startswith("ch")]
    with Pool(max(1, min(8, (os.cpu_count() or 2) - 1))) as pool:
        if "--check" in argv or "--check-layout" in argv:
            raise SystemExit(check_all(pool, want, "--check-layout" in argv))
        if "--table" in argv:
            print_table(want)
            return
        if "--repace" in argv:
            repace_campaign(pool, want)
            return
        if "--diversify" in argv:
            diversify_campaign(pool)
            return
        if "--curate" in argv:
            curate_campaign(pool, want)
            return
        for i, ch in enumerate(CHAPTERS):
            if want and ch["id"] not in want:
                continue
            if "--extend" in argv or "--repair" in argv:
                with open(os.path.join(OUT_DIR, ch["id"] + ".json")) as source:
                    data = json.load(source)
            else:
                data = repair_chapter(ch, build_chapter(ch, 1000003 * (i + 1), pool), pool)
            if "--repair" in argv:
                write_chapter(curate_chapter(repair_chapter(ch, data, pool), pool))
            else:
                write_chapter(curate_chapter(extend_chapter(ch, data, pool), pool))


if __name__ == "__main__":
    main(sys.argv[1:])
