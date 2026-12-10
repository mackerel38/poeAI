#!/usr/bin/env python3
"""Poe-AI USI engine (pure-Python, no cshogi).

Human-move-prediction models (policy + value) wrapped with optional MCTS.
Two axes of realism:
  Level = search simulations (Lv1: raw policy, Lv2: 40, Lv3: 160,
          Lv4: 640, Lv5: 2560 sims)
  Band  = which rating band's model plays (learned from Lishogi games)
Requires: numpy, onnxruntime, shogi (python-shogi).
Model files live in ./models/ next to this file (or the executable):
  model_main.onnx (R1600+), model_E.onnx (~1400), model_A.onnx (1400-1600),
  model_B.onnx (1600-1800), model_C.onnx (1800-2000), model_D.onnx (2000+)
"""
import sys, os, time, math
import numpy as np
import shogi

HERE = os.path.dirname(os.path.abspath(__file__))
LEVEL_SIMS = {1: 0, 2: 40, 3: 160, 4: 640, 5: 2560}
LEVEL_TIME_CAP = {1: 1.0, 2: 3.0, 3: 6.0, 4: 15.0, 5: 45.0}
BATCH = 16
CPUCT = 1.5

# (USI combo label, model file) in display order
BANDS = [
    ("1600+", "model_main.onnx"),
    ("~1400", "model_E.onnx"),
    ("1400-1600", "model_A.onnx"),
    ("1600-1800", "model_B.onnx"),
    ("1800-2000", "model_C.onnx"),
    ("2000+", "model_D.onnx"),
]
BAND_FILES = dict(BANDS)
DEFAULT_BAND = "1600+"


def model_dirs():
    dirs = []
    if getattr(sys, "frozen", False):
        dirs.append(os.path.dirname(sys.executable))
    dirs.append(HERE)
    mp = getattr(sys, "_MEIPASS", None)
    if mp:
        dirs.append(mp)
    dirs.append(os.getcwd())
    out = []
    for d in dirs:
        out.append(os.path.join(d, "models"))
        out.append(d)
    return out


def resolve_model(filename):
    for d in model_dirs():
        p = os.path.join(d, filename)
        if os.path.exists(p):
            return p
    return os.path.join(HERE, "models", filename)


# ====DLFEATURES====
FEATURES1_NUM = 62
FEATURES2_NUM = 57
FEATURES_NUM = 119
MOVE_LABEL_NUM = 2187

# python-shogi -> cshogi piece type
_PT_MAP = (0, 1, 2, 3, 4, 7, 5, 6, 8, 9, 10, 11, 12, 13, 14)

PAWN = 1
LANCE = 2
KNIGHT = 3
SILVER = 4
BISHOP = 5
ROOK = 6
GOLD = 7
KING = 8
PRO_PAWN = 9
PRO_LANCE = 10
PRO_KNIGHT = 11
PRO_SILVER = 12
HORSE = 13
DRAGON = 14

_SQ_MAP = tuple(
    (int(name[0]) - 1) * 9 + ord(name[1]) - ord("a")
    for name in shogi.SQUARE_NAMES
)
_SQ_MAP_ROTATED = tuple(80 - sq for sq in _SQ_MAP)
_SQ_MAPS = (_SQ_MAP, _SQ_MAP_ROTATED)
_SQUARE_BITS = tuple(1 << sq for sq in range(81))

_HAND_FEATURES = (
    (shogi.PAWN, 0, 8),
    (shogi.LANCE, 8, 4),
    (shogi.KNIGHT, 12, 4),
    (shogi.SILVER, 16, 4),
    (shogi.GOLD, 20, 4),
    (shogi.BISHOP, 24, 2),
    (shogi.ROOK, 26, 2),
)

_DROP_DIRECTION = {
    shogi.PAWN: 20,
    shogi.LANCE: 21,
    shogi.KNIGHT: 22,
    shogi.SILVER: 23,
    shogi.BISHOP: 24,
    shogi.ROOK: 25,
    shogi.GOLD: 26,
}

_ORTHOGONAL = (
    (0, -1),
    (0, 1),
    (-1, 0),
    (1, 0),
)
_DIAGONAL = (
    (-1, -1),
    (-1, 1),
    (1, -1),
    (1, 1),
)
_KING_STEPS = (
    (0, -1),
    (-1, -1),
    (1, -1),
    (-1, 0),
    (1, 0),
    (0, 1),
    (-1, 1),
    (1, 1),
)
_GOLD_STEPS = (
    (0, -1),
    (-1, -1),
    (1, -1),
    (-1, 0),
    (1, 0),
    (0, 1),
)
_SILVER_STEPS = (
    (0, -1),
    (-1, -1),
    (1, -1),
    (-1, 1),
    (1, 1),
)

_STEP_DIRS = {
    PAWN: ((0, -1),),
    KNIGHT: ((-1, -2), (1, -2)),
    SILVER: _SILVER_STEPS,
    GOLD: _GOLD_STEPS,
    KING: _KING_STEPS,
    PRO_PAWN: _GOLD_STEPS,
    PRO_LANCE: _GOLD_STEPS,
    PRO_KNIGHT: _GOLD_STEPS,
    PRO_SILVER: _GOLD_STEPS,
    HORSE: _ORTHOGONAL,
    DRAGON: _DIAGONAL,
}
_SLIDE_DIRS = {
    LANCE: ((0, -1),),
    BISHOP: _DIAGONAL,
    ROOK: _ORTHOGONAL,
    HORSE: _DIAGONAL,
    DRAGON: _ORTHOGONAL,
}


def _step_mask(sq: int, directions: tuple) -> int:
    x, y = divmod(sq, 9)
    mask = 0
    for dx, dy in directions:
        nx = x + dx
        ny = y + dy
        if 0 <= nx < 9 and 0 <= ny < 9:
            mask |= 1 << (nx * 9 + ny)
    return mask


def _ray_mask(sq: int, dx: int, dy: int) -> int:
    x, y = divmod(sq, 9)
    mask = 0
    nx = x + dx
    ny = y + dy
    while 0 <= nx < 9 and 0 <= ny < 9:
        mask |= 1 << (nx * 9 + ny)
        nx += dx
        ny += dy
    return mask


_RAY_MASKS = {
    (dx, dy): tuple(_ray_mask(sq, dx, dy) for sq in range(81))
    for dx, dy in _KING_STEPS
}


def _build_attack_tables() -> tuple:
    tables = []
    for color in range(2):
        sign = 1 if color == 0 else -1
        color_table = []
        for pt in range(15):
            step_dirs = tuple(
                (dx * sign, dy * sign) for dx, dy in _STEP_DIRS.get(pt, ())
            )
            slide_dirs = tuple(
                (dx * sign, dy * sign) for dx, dy in _SLIDE_DIRS.get(pt, ())
            )
            piece_table = []
            for sq in range(81):
                steps = _step_mask(sq, step_dirs)
                rays = tuple(
                    (
                        _RAY_MASKS[(dx, dy)][sq],
                        dx * 9 + dy > 0,
                        _RAY_MASKS[(dx, dy)],
                    )
                    for dx, dy in slide_dirs
                )
                piece_table.append((steps, rays))
            color_table.append(tuple(piece_table))
        tables.append(tuple(color_table))
    return tuple(tables)


_ATTACK_TABLES = _build_attack_tables()


def _attacks_from(
    pt: int,
    color: int,
    sq: int,
    occupied: int,
) -> int:
    attacks, rays = _ATTACK_TABLES[color][pt][sq]
    for ray, increasing, ray_table in rays:
        blockers = ray & occupied
        if blockers:
            if increasing:
                blocker = (blockers & -blockers).bit_length() - 1
            else:
                blocker = blockers.bit_length() - 1
            ray ^= ray_table[blocker]
        attacks |= ray
    return attacks


def make_input_features(board: shogi.Board) -> np.ndarray:
    turn = int(board.turn)
    sq_map = _SQ_MAPS[turn]
    planes = [[0] * 31 for _ in range(2)]
    occupied = 0
    pieces = []
    for src_sq in range(81):
        piece = board.piece_at(src_sq)
        if piece is None:
            continue
        sq = sq_map[src_sq]
        color = int(piece.color) ^ turn
        pt = _PT_MAP[piece.piece_type]
        bit = _SQUARE_BITS[sq]
        occupied |= bit
        planes[color][pt - 1] |= bit
        pieces.append((pt, color, sq))
    for pt, color, sq in pieces:
        attacks = _attacks_from(pt, color, sq, occupied)
        p = planes[color]
        p[14 + pt - 1] |= attacks
        p[30] |= p[29] & attacks
        p[29] |= p[28] & attacks
        p[28] |= attacks
    features = np.zeros((FEATURES_NUM, 81), dtype=np.float32)
    packed = b"".join(
        mask.to_bytes(11, byteorder="little")
        for color_planes in planes
        for mask in color_planes
    )
    packed_array = np.frombuffer(
        packed, dtype=np.uint8
    ).reshape(FEATURES1_NUM, 11)
    features[:FEATURES1_NUM] = np.unpackbits(
        packed_array,
        axis=1,
        count=81,
        bitorder="little",
    )
    for color in range(2):
        color2 = color ^ turn
        base = FEATURES1_NUM + 28 * color2
        hand = board.pieces_in_hand[color]
        for pt, offset, cap in _HAND_FEATURES:
            count = min(int(hand.get(pt, 0)), cap)
            features[
                base + offset : base + offset + count
            ] = 1.0
    if board.is_check():
        features[118] = 1.0
    return features.reshape(119, 9, 9)


def _move_direction(dir_x: int, dir_y: int) -> int:
    if dir_y < 0 and dir_x == 0:
        return 0  # UP
    if dir_y == -2 and dir_x == -1:
        return 8  # UP2_LEFT
    if dir_y == -2 and dir_x == 1:
        return 9  # UP2_RIGHT
    if dir_y < 0 and dir_x < 0:
        return 1  # UP_LEFT
    if dir_y < 0 and dir_x > 0:
        return 2  # UP_RIGHT
    if dir_y == 0 and dir_x < 0:
        return 3  # LEFT
    if dir_y == 0 and dir_x > 0:
        return 4  # RIGHT
    if dir_y > 0 and dir_x == 0:
        return 5  # DOWN
    if dir_y > 0 and dir_x < 0:
        return 6  # DOWN_LEFT
    if dir_y > 0 and dir_x > 0:
        return 7  # DOWN_RIGHT
    raise ValueError(f"Invalid direction: ({dir_x}, {dir_y})")


def make_move_label(move: shogi.Move, color: int) -> int:
    turn = int(color)
    sq_map = _SQ_MAPS[turn]
    to_sq = sq_map[move.to_square]
    if move.drop_piece_type is not None:
        direction = _DROP_DIRECTION[move.drop_piece_type]
        return 81 * direction + to_sq
    if move.from_square is None:
        raise ValueError("Invalid move: from_square is None")
    from_sq = sq_map[move.from_square]
    to_x, to_y = divmod(to_sq, 9)
    from_x, from_y = divmod(from_sq, 9)
    direction = _move_direction(from_x - to_x, to_y - from_y)
    if move.promotion:
        direction += 10
    return 81 * direction + to_sq


class Net:
    def __init__(self, path):
        import onnxruntime as ort
        opts = ort.SessionOptions()
        self.sess = ort.InferenceSession(path, sess_options=opts,
                                         providers=["CPUExecutionProvider"])
        self.in_name = self.sess.get_inputs()[0].name

    def eval_batch(self, boards):
        n = len(boards)
        x = np.stack([make_input_features(b) for b in boards])
        pol, val = self.sess.run(None, {self.in_name: x})
        out = []
        for i, b in enumerate(boards):
            lg = pol[i]
            d = {}
            moves = list(b.legal_moves)
            if moves:
                labs = np.array([make_move_label(m, b.turn) for m in moves])
                z = lg[labs] - lg[labs].max()
                p = np.exp(z)
                p /= p.sum()
                for m, pp in zip(moves, p):
                    d[m] = float(pp)
            out.append(d)
        return out, [float(v[0]) for v in val]


class Node:
    __slots__ = ("prior", "children", "n", "w", "vloss")

    def __init__(self, prior):
        self.prior = prior
        self.children = {}
        self.n = 0
        self.w = 0.0
        self.vloss = 0


def value_to_cp(v):
    """Value head output [-1, 1] (side-to-move expected outcome) -> USI cp,
    inverting ShogiHome's win-rate sigmoid with the default coefficient 600
    (winrate = 1 / (1 + exp(-cp / 600))), so the GUI's expected-win-rate tab
    shows the model's own win probability."""
    p = (max(-1.0, min(1.0, v)) + 1.0) / 2.0
    p = max(0.001, min(0.999, p))
    return int(round(600.0 * math.log(p / (1.0 - p))))


class Engine:
    def __init__(self):
        self.nets = {}
        self.band = DEFAULT_BAND
        self.level = 3
        self.sampling = True
        self.rate_score = False
        self.value_score = True
        self.board = shogi.Board()

    def net(self):
        if self.band not in self.nets:
            self.nets[self.band] = Net(resolve_model(BAND_FILES[self.band]))
        return self.nets[self.band]

    def search(self, sims, deadline):
        net = self.net()
        root_board = self.board
        priors, values = net.eval_batch([root_board])
        if not priors[0]:
            return {}
        root = Node(priors[0])
        root.n, root.w = 1, values[0]
        done = 1
        while done < sims and time.time() < deadline:
            leaves = []
            while len(leaves) < BATCH and done + len(leaves) < sims:
                b = shogi.Board(root_board.sfen())
                node, nodes = root, [root]
                while node.children:
                    total = sum(c.n + c.vloss for c in node.children.values())
                    best_mv, best_s, best_ch = None, -1e18, None
                    for mv, ch in node.children.items():
                        nn = ch.n + ch.vloss
                        q = -(ch.w / ch.n) if ch.n else 0.0
                        u = CPUCT * node.prior[mv] * math.sqrt(max(total, 1)) / (1 + nn)
                        if q + u > best_s:
                            best_s, best_mv, best_ch = q + u, mv, ch
                    b.push(best_mv)
                    node = best_ch
                    node.vloss += 1
                    nodes.append(node)
                    if b.is_game_over():
                        break
                leaves.append((nodes, b))
            prs, vls = net.eval_batch([b for _, b in leaves])
            for (nodes, b), pr, vl in zip(leaves, prs, vls):
                leaf = nodes[-1]
                if b.is_game_over():
                    v = -1.0
                else:
                    v = vl
                    if pr and not leaf.children:
                        leaf.prior = pr
                        leaf.children = {mv: Node({}) for mv in pr}
                sign = 1.0
                for nd in reversed(nodes):
                    if nd.vloss:
                        nd.vloss -= 1
                    nd.n += 1
                    nd.w += sign * v
                    sign = -sign
                done += 1
        return {mv: ch.n for mv, ch in root.children.items()}

    def find_mate1(self):
        b = self.board
        for mv in list(b.legal_moves):
            b.push(mv)
            mated = not list(b.legal_moves)
            b.pop()
            if mated:
                return mv
        return None

    def bestmove(self):
        legal = list(self.board.legal_moves)
        if not legal:
            return "resign"
        mate = self.find_mate1()
        if mate is not None:
            if self.value_score and not self.rate_score:
                print("info depth 1 seldepth 1 score mate 1 nodes 1 "
                      f"pv {mate.usi()}", flush=True)
            return mate.usi()
        net = self.net()
        priors, values = net.eval_batch([self.board])
        pr, root_value = priors[0], values[0]
        if self.rate_score:
            ranked = sorted(pr.items(), key=lambda kv: -kv[1])
            for k, (m, p) in enumerate(ranked[:5], 1):
                print(f"info depth 1 seldepth 1 multipv {k} score cp "
                      f"{int(round(p * 1000))} nodes 1 pv {m.usi()}",
                      flush=True)
            return ranked[0][0].usi()
        sims = LEVEL_SIMS[self.level]
        if sims == 0:
            moves = list(pr.keys())
            ps = np.array([pr[m] for m in moves])
            if self.sampling:
                mv = moves[int(np.random.choice(len(moves), p=ps / ps.sum()))]
            else:
                mv = moves[int(np.argmax(ps))]
        else:
            deadline = time.time() + LEVEL_TIME_CAP[self.level]
            visits = self.search(sims, deadline)
            if not visits:
                return legal[0].usi()
            moves = list(visits.keys())
            ns = np.array([visits[m] for m in moves], dtype=np.float64)
            if self.sampling and self.level <= 3:
                mv = moves[int(np.random.choice(len(moves), p=ns / ns.sum()))]
            else:
                mv = moves[int(np.argmax(ns))]
        if self.value_score:
            print(f"info depth 1 seldepth 1 score cp {value_to_cp(root_value)} "
                  f"nodes 1 pv {mv.usi()}", flush=True)
        return mv.usi()

    def run(self):
        while True:
            line = sys.stdin.readline()
            if not line:
                break
            parts = line.strip().split()
            if not parts:
                continue
            cmd = parts[0]
            if cmd == "usi":
                print("id name Poe-AI v4.1.3", flush=True)
                print("id author mackerel38", flush=True)
                print("option name Level type combo default 3 var 1 var 2 var 3 var 4 var 5", flush=True)
                band_vars = " ".join(f"var {label}" for label, _ in BANDS)
                print(f"option name Band type combo default {DEFAULT_BAND} {band_vars}", flush=True)
                print("option name Sampling type check default true", flush=True)
                print("option name ValueScore type check default true", flush=True)
                print("option name RateScore type check default false", flush=True)
                print("usiok", flush=True)
            elif cmd == "setoption":
                try:
                    ni = parts.index("name")
                    vi = parts.index("value")
                    name = " ".join(parts[ni + 1:vi])
                    value = " ".join(parts[vi + 1:])
                except ValueError:
                    name, value = " ".join(parts[2:]), ""
                if name == "Level":
                    try:
                        self.level = max(1, min(5, int(value)))
                    except ValueError:
                        pass
                elif name == "Band":
                    if value in BAND_FILES:
                        self.band = value
                elif name == "Sampling":
                    self.sampling = value.lower() == "true"
                elif name == "RateScore":
                    self.rate_score = value.lower() == "true"
                elif name == "ValueScore":
                    self.value_score = value.lower() == "true"
                # ModelPath is intentionally not supported: model files are
                # resolved relative to the engine, never via GUI-stored paths.
            elif cmd == "isready":
                self.net()
                print("readyok", flush=True)
            elif cmd == "usinewgame":
                pass
            elif cmd == "position":
                self.set_position(parts[1:])
            elif cmd == "go":
                print(f"bestmove {self.bestmove()}", flush=True)
            elif cmd == "quit":
                break

    def set_position(self, args):
        if not args:
            return
        if args[0] == "startpos":
            self.board = shogi.Board()
            rest = args[1:]
        elif args[0] == "sfen":
            try:
                mi = args.index("moves")
                sfen = " ".join(args[1:mi])
                rest = args[mi:]
            except ValueError:
                sfen = " ".join(args[1:])
                rest = []
            self.board = shogi.Board(sfen)
        else:
            return
        if rest and rest[0] == "moves":
            for u in rest[1:]:
                self.board.push_usi(u)


if __name__ == "__main__":
    np.random.seed(int(time.time()) % 100000)
    Engine().run()
