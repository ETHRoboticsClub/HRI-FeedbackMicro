"""Helpers shared by the layout scripts (run with KiCad's bundled Python, which has pcbnew)."""
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout_config as cfg  # noqa: E402

DEFAULT_BOARD = os.path.normpath(os.path.join(HERE, '..', 'feedback_pcb.kicad_pcb'))
MM = pcbnew.FromMM
TOMM = pcbnew.ToMM


def load_board():
    """(board, standalone). Standalone: path from argv or the project's board. In KiCad's scripting console: the open board."""
    args = [a for a in sys.argv[1:] if a.endswith('.kicad_pcb')]
    if args:
        return pcbnew.LoadBoard(args[0]), True
    try:
        b = pcbnew.GetBoard()
    except Exception:
        b = None
    if b is not None and b.GetFileName():
        return b, False
    return pcbnew.LoadBoard(DEFAULT_BOARD), True


def save_board(b, standalone):
    if standalone:
        pcbnew.SaveBoard(b.GetFileName(), b)
        print('saved', b.GetFileName())
    else:
        pcbnew.Refresh()
        print('done: check the result, then save (Ctrl/Cmd+S)')


def P(x, y):
    """Board-relative mm -> KiCad internal units on the page."""
    return pcbnew.VECTOR2I(MM(cfg.ORIGIN[0] + x), MM(cfg.ORIGIN[1] + y))


def rel(v):
    """KiCad position -> board-relative mm."""
    return TOMM(v.x) - cfg.ORIGIN[0], TOMM(v.y) - cfg.ORIGIN[1]


def fp(b, ref):
    return b.FindFootprintByReference(ref)


def pad(f, number):
    for p in f.Pads():
        if p.GetNumber() == number:
            return p
    return None


def box(f, margin=0.0):
    """Footprint extent (courtyard if present, else pads+graphics) as board-relative (x0, y0, x1, y1)."""
    bb = None
    try:
        f.BuildCourtyardCaches()
        cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
        if cy.OutlineCount():
            bb = cy.BBox()
    except Exception:
        bb = None
    if bb is None or bb.GetWidth() == 0:
        bb = f.GetBoundingBox(False)
    for p in f.Pads():          # some vendor courtyards are smaller than the pads: include them
        bb.Merge(p.GetBoundingBox())
    x0, y0 = rel(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop()))
    x1, y1 = rel(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
    return (x0 - margin, y0 - margin, x1 + margin, y1 + margin)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def pad_xy(p):
    return rel(p.GetPosition())


def mouth_dir(f):
    """Unit vector from the contact pads toward the mating side (USB-C, horizontal JST)."""
    c = rel(f.GetPosition())
    pads = [p for p in f.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.GetNumber() not in ('MP', '')]
    if not pads:
        return None
    sx = sum(pad_xy(p)[0] for p in pads) / len(pads)
    sy = sum(pad_xy(p)[1] for p in pads) / len(pads)
    dx, dy = c[0] - sx, c[1] - sy
    n = math.hypot(dx, dy) or 1
    return dx / n, dy / n


# ---------------------------------------------------------------- custom design rules (<board>.kicad_dru)
DRU_BEGIN = '# --- layout scripts: begin ---'
DRU_END = '# --- layout scripts: end ---'


def dru_rules():
    rules = ['(rule "RF feed: top layer only, no vias"\n'
             '\t(condition "A.hasNetclass(\'RF\')")\n'
             '\t(constraint via_count (max 0)))',
             # thermal spokes on QFN/LGA pins and connector pins are often starved by the neighbouring pins:
             # connect them solid (reflow-assembled, so no hand-soldering heat problem)
             '(rule "IC and connector pads: solid connection to the GND pours"\n'
             '\t(condition "A.Type == \'Pad\' && (A.memberOfFootprint(\'U*\') || A.memberOfFootprint(\'J*\'))")\n'
             '\t(constraint zone_connection solid))']
    for kind, ref in sorted(getattr(cfg, 'KNOWN_FOOTPRINT_ISSUES', ())):
        if kind == 'hole_clearance':
            rules.append(f'(rule "{ref}: vendor footprint has its holes close to its own pads"\n'
                         f'\t(condition "A.memberOfFootprint(\'{ref}\') && B.memberOfFootprint(\'{ref}\')")\n'
                         f'\t(constraint hole_clearance (min 0.15mm)))')
    return DRU_BEGIN + '\n' + '\n'.join(rules) + '\n' + DRU_END + '\n'


def ensure_dru(board_path):
    """Write the scripts' rules into <board>.kicad_dru (between the markers; hand-written rules are kept).
    Note: one invalid rule makes KiCad ignore the whole file, so test changes with kicad-cli pcb drc."""
    dru = os.path.splitext(board_path)[0] + '.kicad_dru'
    text = open(dru).read() if os.path.exists(dru) else '(version 1)\n'
    if DRU_BEGIN in text:
        a, b = text.index(DRU_BEGIN), text.index(DRU_END) + len(DRU_END) + 1
        text = text[:a] + text[b:]
    if '(version' not in text:
        text = '(version 1)\n' + text
    open(dru, 'w').write(text.rstrip('\n') + '\n' + dru_rules())
    return dru
