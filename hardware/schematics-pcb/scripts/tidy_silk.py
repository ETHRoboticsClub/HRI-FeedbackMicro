"""Move reference labels (silkscreen) to a free spot next to their part, so they don't overlap pads or other silk.

Each label gets JLCPCB's minimum readable size (0.8 mm high, 0.15 mm stroke) and is tried above, below, left and
right of its part (then rotated 90 degrees, then inside large parts). A label with no free spot is hidden on the
silkscreen (it stays in KiCad's Fab layer / Find). Locked footprints are not moved; only their labels.

Run from the repo root with the project closed in KiCad:
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \
        hardware/schematics-pcb/scripts/tidy_silk.py [board.kicad_pcb]
"""
import pcbnew

from _common import MM, TOMM, cfg, load_board, save_board

TEXT_H, TEXT_W, STROKE = 0.8, 0.8, 0.15     # JLCPCB: >= 0.8 mm high, >= 0.15 mm line
GAP = 0.15                                   # label to pad/silk/edge
EDGE = 0.3                                   # label to board edge


def rect(bb, grow=0.0):
    return (TOMM(bb.GetX()) - grow, TOMM(bb.GetY()) - grow,
            TOMM(bb.GetX() + bb.GetWidth()) + grow, TOMM(bb.GetY() + bb.GetHeight()) + grow)


def hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def silk_segments(shape):
    """Boxes along a silkscreen shape (thin per-edge boxes, so labels may sit inside an outline)."""
    w = TOMM(shape.GetWidth()) / 2 + GAP
    st = shape.GetShape()
    if st == pcbnew.SHAPE_T_SEGMENT:
        pts = [(shape.GetStart(), shape.GetEnd())]
    elif st in (pcbnew.SHAPE_T_RECT, pcbnew.SHAPE_T_POLY):
        c = [shape.GetCorners()[i] for i in range(len(shape.GetCorners()))] if st == pcbnew.SHAPE_T_RECT else \
            [shape.GetPolyShape().COutline(0).CPoint(i) for i in range(shape.GetPolyShape().COutline(0).PointCount())]
        pts = list(zip(c, c[1:] + c[:1]))
        if st == pcbnew.SHAPE_T_POLY and shape.IsSolidFill():
            return [rect(shape.GetBoundingBox(), GAP)]
    else:                                                     # circles, arcs, curves: whole box
        return [rect(shape.GetBoundingBox(), GAP)]
    out = []
    for a, b in pts:
        x0, x1 = sorted((TOMM(a.x), TOMM(b.x)))
        y0, y1 = sorted((TOMM(a.y), TOMM(b.y)))
        out.append((x0 - w, y0 - w, x1 + w, y1 + w))
    return out


PRIORITY = ('U', 'J', 'SW', 'S', 'Q', 'D', 'F', 'L', 'TP', 'C', 'R')   # who gets the free spots first
REACH = 2.0                                  # how far from its part a label may go (mm)
STEP = 0.2


def prefix(ref):
    return ref.rstrip('0123456789')


def main():
    b, standalone = load_board()
    ox, oy = cfg.ORIGIN
    edge = (ox + EDGE, oy + EDGE, ox + cfg.W - EDGE, oy + cfg.H - EDGE)
    fps = list(b.GetFootprints())

    blocked = []                                              # pads (mask openings) and footprint silk graphics
    for f in fps:
        for p in f.Pads():
            blocked.append(rect(p.GetBoundingBox(), GAP))
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS and g.Type() == pcbnew.PCB_SHAPE_T:
                blocked += silk_segments(g)

    def rank(f):
        pf = prefix(f.GetReference())
        return (PRIORITY.index(pf) if pf in PRIORITY else len(PRIORITY), f.GetReference())

    placed, hidden, far = [], [], []
    for f in sorted(fps, key=rank):
        t = f.Reference()
        if t.GetLayer() != pcbnew.F_SilkS:
            continue
        t.SetTextSize(pcbnew.VECTOR2I(MM(TEXT_W), MM(TEXT_H)))
        t.SetTextThickness(MM(STROKE))
        t.SetKeepUpright(True)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)       # position = centre of the label
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetVisible(True)
        fb = rect(f.GetBoundingBox(False))                    # part body without its texts
        cx, cy = (fb[0] + fb[2]) / 2, (fb[1] + fb[3]) / 2
        dims = {}
        for rot in (0, 90):
            t.SetTextAngleDegrees(rot)
            t.SetPosition(pcbnew.VECTOR2I(MM(cx), MM(cy)))
            tb = rect(t.GetBoundingBox())
            dims[rot] = (tb[2] - tb[0], tb[3] - tb[1])
        area = (fb[0] - REACH - 3, fb[1] - REACH - 3, fb[2] + REACH + 3, fb[3] + REACH + 3)
        near = [o for o in blocked + placed if hit(o, area)]
        best = None
        for rot in (0, 90):
            w, h = dims[rot]
            nx = int((fb[2] - fb[0] + 2 * REACH + w) / STEP) + 1
            ny = int((fb[3] - fb[1] + 2 * REACH + h) / STEP) + 1
            for i in range(nx):
                x = fb[0] - REACH - w / 2 + i * STEP
                for j in range(ny):
                    y = fb[1] - REACH - h / 2 + j * STEP
                    tb = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                    if not (edge[0] <= tb[0] and tb[2] <= edge[2] and edge[1] <= tb[1] and tb[3] <= edge[3]):
                        continue
                    # distance from the label to the part's body (0 = touching or inside)
                    d = max(fb[0] - tb[2], tb[0] - fb[2], fb[1] - tb[3], tb[1] - fb[3], 0)
                    if d > REACH:
                        continue
                    inside = d == 0 and hit(tb, fb)
                    score = d + (0.3 if rot else 0) + (0 if not inside else 0.1) + 0.01 * abs(y - cy) / 10
                    if best is not None and score >= best[0]:
                        continue
                    if any(hit(tb, o) for o in near):
                        continue
                    best = (score, x, y, rot, tb, d)
        if best is None:
            t.SetVisible(False)
            hidden.append(f.GetReference())
            continue
        _, x, y, rot, tb, d = best
        t.SetTextAngleDegrees(rot)
        t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        placed.append((tb[0] - GAP, tb[1] - GAP, tb[2] + GAP, tb[3] + GAP))
        if d > 1.0:
            far.append(f.GetReference())
    print(f'labels placed: {len(placed)}, hidden (no free spot, still in Fab/Find): {len(hidden)}')
    if hidden:
        print('  hidden:', ', '.join(hidden))
    if far:
        print('  placed > 1 mm from their part (check they read clearly):', ', '.join(far))
    save_board(b, standalone)


if __name__ == '__main__':
    main()
