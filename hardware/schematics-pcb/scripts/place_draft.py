"""Draft placement: puts every part in a sensible spot as a starting point for hand placement.

1. Anchors (connectors, ICs, MOSFETs) go where layout_config.ANCHORS says; connectors facing an edge are
   rotated so their mating side points out of the board.
2. Satellites (decoupling, feedback, crystals, ...) go next to the pad they belong to (SATELLITES).
3. Everything else goes next to the placed part it shares the most signal nets with.
Each part takes the nearest free spot (no courtyard overlap, inside the board, outside the antenna keep-out).

It OVERWRITES positions of all footprints except locked ones (lock a footprint with L in KiCad to keep it).
With --new-only it keeps every part that sits cleanly on the board and only places the rest: parts outside
the outline or overlapping another part (e.g. just added with F8, which drops them in a pile).
Run with the project closed:  make pcb-place   (then make pcb-check)
"""
import math
import sys

import pcbnew

from _common import MM, P, box, cfg, dist, load_board, mouth_dir, overlap, pad, pad_xy, rel, save_board

MARGIN = 0.25          # mm between courtyards
EDGE_IN = 0.4          # mm keep from the board edge (non-edge parts)
NEW_ONLY = '--new-only' in sys.argv
EDGE_DIRS = {'edge-left': (-1, 0), 'edge-right': (1, 0), 'edge-top': (0, -1), 'edge-bottom': (0, 1)}


def short(net):
    return net.split('/')[-1]


class Placer:
    def __init__(self, b):
        self.b = b
        self.fps = {f.GetReference(): f for f in b.GetFootprints()}
        self.placed = {}            # ref -> box
        self.locked = {r for r, f in self.fps.items() if f.IsLocked()}
        if NEW_ONLY:
            # keep parts that sit cleanly on the board; re-place parts that are outside it or overlap others
            # (KiCad's F8 drops new parts in a pile, often on top of the board). Of an overlapping pair, the
            # part that is a SATELLITE/ANCHOR of something else or was added later moves; keep the bigger one.
            boxes = {r: box(f) for r, f in self.fps.items()}
            move = set()
            for r, bx in boxes.items():
                if not (bx[0] >= 0 and bx[1] >= 0 and bx[2] <= cfg.W and bx[3] <= cfg.H):
                    if r not in cfg.ANCHORS or not str(cfg.ANCHORS[r][2]).startswith('edge'):
                        move.add(r)
            refs = sorted(boxes)
            for i, a in enumerate(refs):
                for c in refs[i + 1:]:
                    if a in move or c in move or not overlap(boxes[a], boxes[c]):
                        continue
                    area = lambda r: (boxes[r][2] - boxes[r][0]) * (boxes[r][3] - boxes[r][1])
                    move.add(a if area(a) < area(c) else c)
            # repeat until the kept set is overlap-free
            changed = True
            while changed:
                changed = False
                keep = [r for r in refs if r not in move]
                for i, a in enumerate(keep):
                    for c in keep[i + 1:]:
                        if overlap(boxes[a], boxes[c]):
                            move.add(a if (boxes[a][2] - boxes[a][0]) * (boxes[a][3] - boxes[a][1]) <
                                     (boxes[c][2] - boxes[c][0]) * (boxes[c][3] - boxes[c][1]) else c)
                            changed = True
                            break
                    if changed:
                        break
            for r in self.fps:
                if r not in move:
                    self.locked.add(r)
            print(f'--new-only: keeping {len(self.locked)} parts where they are, placing {len(move)}: {", ".join(sorted(move))}')
        for r in self.locked:
            self.placed[r] = box(self.fps[r], MARGIN / 2)

    # ---- geometry helpers
    def move_center(self, f, x, y):
        bx = box(f)
        cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
        px, py = rel(f.GetPosition())
        f.SetPosition(P(px + x - cx, py + y - cy))

    def free(self, ref, f, edge_ok=False):
        bx = box(f, MARGIN / 2)
        inset = -1.0 if edge_ok else EDGE_IN
        if bx[0] < inset or bx[1] < inset or bx[2] > cfg.W - inset or bx[3] > cfg.H - inset:
            return False
        if ref not in cfg.ANT_PARTS and overlap(bx, cfg.ANT_KEEPOUT):
            return False
        return not any(overlap(bx, o) for r, o in self.placed.items() if r != ref)

    def commit(self, ref):
        self.placed[ref] = box(self.fps[ref], MARGIN / 2)

    # ---- anchors
    def anchor(self, ref, spec):
        f = self.fps.get(ref)
        if f is None or ref in self.locked:
            return
        x, y, how = spec[:3]
        fixed_rot = spec[3] if len(spec) > 3 else None
        if isinstance(how, str):
            d = EDGE_DIRS[how]
            best = fixed_rot or 0
            if ref in cfg.FACING and fixed_rot is None:
                scores = []
                for rot in (0, 90, 180, 270):
                    f.SetOrientationDegrees(rot)
                    m = mouth_dir(f)
                    scores.append((m[0] * d[0] + m[1] * d[1] if m else -9, rot))
                best = max(scores)[1]
            f.SetOrientationDegrees(best)
            self.move_center(f, x if d[0] == 0 else 0, y if d[1] == 0 else 0)
            bx = box(f)
            px, py = rel(f.GetPosition())
            dx = {(-1, 0): -bx[0], (1, 0): cfg.W - bx[2]}.get(d, 0)
            dy = {(0, -1): -bx[1], (0, 1): cfg.H - bx[3]}.get(d, 0)
            f.SetPosition(P(px + dx, py + dy))       # flush with the edge
        else:
            f.SetOrientationDegrees(how)
            self.move_center(f, x, y)
        if not self.free(ref, f, edge_ok=isinstance(how, str)):
            bx = box(f, MARGIN / 2)
            hits = [r for r, o in self.placed.items() if r != ref and overlap(bx, o)]
            where = 'overlaps ' + ', '.join(hits) if hits else 'sticks out of the board or into the antenna keep-out'
            if isinstance(how, str):
                print(f'  ! edge anchor {ref} {where}: adjust ANCHORS in layout_config.py')
            else:
                print(f'  ~ anchor {ref} {where} at its configured spot: moved to the nearest free spot')
                self.near(ref, (x, y), rots=(how,))
                return
        self.commit(ref)

    # ---- nearest free spot, pad-aware
    def near(self, ref, target_xy, pad_numbers=(), goal_xy=None, rots=(0, 90, 180, 270)):
        """Nearest free spot around target_xy. With pad_numbers/goal_xy: among spots up to 1 mm beyond the
        first free ring, pick the one that brings those pads closest to goal_xy."""
        f = self.fps[ref]
        best = None
        for rot in rots:
            f.SetOrientationDegrees(rot)
            hit, first_r = None, None
            for r in [0] + [0.5 * k for k in range(1, 40)]:
                if first_r is not None and (not pad_numbers or r > first_r + 1.0):
                    break
                n = 1 if r == 0 else max(8, int(2 * math.pi * r / 0.6))
                for i in range(n):
                    a = 2 * math.pi * i / n
                    self.move_center(f, target_xy[0] + r * math.cos(a), target_xy[1] + r * math.sin(a))
                    if not self.free(ref, f):
                        continue
                    cost = r
                    if goal_xy and pad_numbers:
                        ps = [pad(f, pn) for pn in pad_numbers if pad(f, pn)]
                        if ps:
                            cost = min(dist(pad_xy(p), goal_xy) for p in ps)
                    if hit is None or cost < hit[0]:
                        hit = (cost, rot, rel(f.GetPosition()))
                    if first_r is None:
                        first_r = r
            if hit and (best is None or hit[0] < best[0]):
                best = hit
        if best is None:
            print(f'  ! no free spot for {ref}: board too full around {target_xy}')
            return False
        f.SetOrientationDegrees(best[1])
        f.SetPosition(P(*best[2]))
        self.commit(ref)
        return True

    def satellite(self, ref, anchor_ref, anchor_pad):
        f, a = self.fps.get(ref), self.fps.get(anchor_ref)
        if f is None or a is None or ref in self.locked or ref in self.placed:
            return
        ap = pad(a, anchor_pad)
        goal = pad_xy(ap)
        ab = box(a)
        c = ((ab[0] + ab[2]) / 2, (ab[1] + ab[3]) / 2)
        dx, dy = goal[0] - c[0], goal[1] - c[1]
        n = math.hypot(dx, dy) or 1
        fb = box(f)
        reach = 1.0 + max(fb[2] - fb[0], fb[3] - fb[1]) / 2
        target = (goal[0] + dx / n * reach, goal[1] + dy / n * reach)
        net = ap.GetNetname()
        mine = [p.GetNumber() for p in f.Pads() if p.GetNetname() == net]
        self.near(ref, target, mine, goal)

    def by_connectivity(self):
        todo = [r for r in self.fps if r not in self.placed]
        while todo:
            scored = []
            for r in todo:
                f = self.fps[r]
                nets = {p.GetNetname() for p in f.Pads()} - {''}
                nets = {n for n in nets if short(n) not in cfg.SPREAD_NETS and not n.startswith('unconnected')}
                links = []
                for pr in self.placed:
                    if pr not in self.fps:
                        continue
                    for p in self.fps[pr].Pads():
                        if p.GetNetname() in nets:
                            links.append((pr, p))
                scored.append((len(links), r, links))
            scored.sort(key=lambda t: -t[0])
            n, r, links = scored[0]
            if n == 0:
                self.near(r, (cfg.W / 2, cfg.H / 2))
            else:
                pr, p = links[0]
                self.satellite(r, pr, p.GetNumber())
                if r not in self.placed:
                    self.near(r, pad_xy(p))
            todo.remove(r)


def main():
    b, standalone = load_board()
    pl = Placer(b)
    for ref, spec in cfg.ANCHORS.items():
        pl.anchor(ref, spec)
    for ref, (a, pn) in cfg.SATELLITES.items():
        pl.satellite(ref, a, pn)
    pl.by_connectivity()
    missing = [r for r in pl.fps if r not in pl.placed]
    print(f'placed {len(pl.placed)} of {len(pl.fps)} footprints' + (f'; NOT placed: {missing}' if missing else ''))
    hidden = [f for f in b.GetFootprints() if not f.Reference().IsVisible()]
    for f in hidden:            # the JLCPCB footprints come with their reference label hidden
        f.Reference().SetVisible(True)
    if hidden:
        print(f'made {len(hidden)} hidden reference labels visible (C2, R5, ...)')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    save_board(b, standalone)


main()
