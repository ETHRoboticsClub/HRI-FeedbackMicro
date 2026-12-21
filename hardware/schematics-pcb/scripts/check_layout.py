"""Layout checker: KiCad DRC + schematic parity + board-specific rules for this design.

    make pcb-check          (or <KiCad python> scripts/check_layout.py [board.kicad_pcb])

Prints SHOW-STOPPERS (must fix before ordering), WARNINGS (look at them) and INFO.
Exit code 1 if there are show-stoppers. Works on the saved file: save in KiCad first.
"""
import collections
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import pcbnew

from _common import MM, TOMM, box, cfg, dist, fp, load_board, mouth_dir, overlap, pad, pad_xy, rel

KICAD_CLI = os.environ.get('KICAD_CLI', '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')

STOP_TYPES = {
    'missing_footprint', 'extra_footprint', 'duplicate_footprints', 'net_conflict', 'courtyards_overlap',
    'clearance', 'shorting_items', 'tracks_crossing', 'hole_clearance', 'hole_to_hole', 'copper_edge_clearance',
    'invalid_outline', 'items_not_allowed', 'annular_width', 'drill_out_of_range', 'via_diameter', 'track_width',
    'pth_inside_courtyard', 'npth_inside_courtyard', 'edge_clearance', 'footprint_symbol_mismatch',
    'zones_intersect', 'connection_width', 'via_dangling', 'track_dangling',
}
ROUTING_TYPES = {'unconnected_items'}

stops, warns, infos = [], [], []


def stop(msg):
    stops.append(msg)


def warn(msg):
    warns.append(msg)


def info(msg):
    infos.append(msg)


def short(net):
    return net.split('/')[-1]


# ------------------------------------------------------------------ KiCad DRC + parity
def run_drc(board_path):
    out = os.path.join(tempfile.mkdtemp(), 'drc.json')
    r = subprocess.run([KICAD_CLI, 'pcb', 'drc', '--schematic-parity', '--severity-all', '--format', 'json',
                        '-o', out, board_path], capture_output=True, text=True)
    if not os.path.exists(out):
        warn('KiCad DRC did not run: ' + (r.stderr or r.stdout).strip()[-300:])
        return
    d = json.load(open(out))
    groups = collections.defaultdict(list)
    for key in ('violations', 'schematic_parity', 'unconnected_items'):
        for v in d.get(key, []):
            groups[v['type']].append(v)
    for t, vs in sorted(groups.items()):
        examples = '; '.join(
            (v['description'] + ': ' + ' / '.join(i['description'][:60] for i in v.get('items', [])[:2]))[:150]
            for v in vs[:4])
        line = f'DRC {t} x{len(vs)}  e.g. {examples}'
        known = [ref for (kt, ref) in cfg.KNOWN_FOOTPRINT_ISSUES if kt == t]
        if known and all(any(all(re.search(rf'\bof {re.escape(ref)}\b', i['description']) for i in v.get('items', []))
                             for ref in known) for v in vs):
            warn(line + '  [known: inherent to the footprint]')
            continue
        if t in STOP_TYPES:
            stop(line)
        elif t in ROUTING_TYPES:
            info(f'not routed yet: {len(vs)} connections (DRC unconnected_items)')
        else:
            warn(line)


# ------------------------------------------------------------------ pins vs pads
def check_pins(b, board_path):
    sch = os.path.splitext(board_path)[0] + '.kicad_sch'
    if not os.path.exists(sch):
        return
    out = os.path.join(tempfile.mkdtemp(), 'net.xml')
    subprocess.run([KICAD_CLI, 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', out, sch], capture_output=True)
    if not os.path.exists(out):
        return
    r = ET.parse(out).getroot()
    for n in r.iter('net'):
        for nd in n.iter('node'):
            f = fp(b, nd.get('ref'))
            if f is not None and pad(f, nd.get('pin')) is None:
                stop(f"{nd.get('ref')}: symbol pin {nd.get('pin')} (net {short(n.get('name'))}) has no pad in footprint "
                     f"{f.GetFPIDAsString()}: wrong footprint or pin numbering")


# ------------------------------------------------------------------ board-specific rules
def edge_distance(bx):
    return min(bx[0], bx[1], cfg.W - bx[2], cfg.H - bx[3])


def check_outline(b):
    edges = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    if not edges:
        stop('no board outline (Edge.Cuts): run make pcb-setup or draw one')
        return False
    bb = b.GetBoardEdgesBoundingBox()
    w, h = TOMM(bb.GetWidth()), TOMM(bb.GetHeight())
    x0, y0 = rel(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop()))
    if abs(w - cfg.W) > 0.5 or abs(h - cfg.H) > 0.5 or abs(x0) > 0.5 or abs(y0) > 0.5:
        warn(f'outline is {w:.1f} x {h:.1f} mm at ({x0:.1f}, {y0:.1f}) but layout_config says {cfg.W} x {cfg.H} at (0, 0): '
             'update W/H/ORIGIN so the checks below use the real outline')
    info(f'board {w:.1f} x {h:.1f} mm, {b.GetCopperLayerCount()} copper layers, {len(b.GetFootprints())} footprints')
    return True


def check_inside(b):
    for f in b.GetFootprints():
        ref = f.GetReference()
        bx = box(f)
        over = -min(bx[0], bx[1], cfg.W - bx[2], cfg.H - bx[3])
        if over > 0.05 and ref not in cfg.FACING and over > 0.6:
            stop(f'{ref} sticks {over:.1f} mm out of the board')
        elif over > 1.5:
            warn(f'{ref} overhangs the edge by {over:.1f} mm (check against the connector drawing)')


def check_proximity(b):
    for ref, aref, apad, maxd, why in cfg.PROXIMITY:
        f, a = fp(b, ref), fp(b, aref)
        if f is None or a is None:
            continue
        ap = pad(a, apad)
        if ap is None:
            continue
        net = ap.GetNetname()
        mine = [p for p in f.Pads() if p.GetNetname() == net] or list(f.Pads())
        d = min(dist(pad_xy(p), pad_xy(ap)) for p in mine)
        if d > maxd * 2:
            stop(f'{ref} is {d:.1f} mm from {aref} pad {apad} (limit {maxd} mm): {why}')
        elif d > maxd:
            warn(f'{ref} is {d:.1f} mm from {aref} pad {apad} (limit {maxd} mm): {why}')


def check_edges(b):
    for ref in cfg.EDGE_PARTS:
        f = fp(b, ref)
        if f is None:
            continue
        d = edge_distance(box(f))
        if d > 1.0:
            warn(f'{ref} is {d:.1f} mm from the board edge: connectors/antenna belong on the edge')
    for ref in cfg.FACING:
        f = fp(b, ref)
        if f is None:
            continue
        m = mouth_dir(f)
        bx = box(f)
        sides = {(-1, 0): bx[0], (1, 0): cfg.W - bx[2], (0, -1): bx[1], (0, 1): cfg.H - bx[3]}
        near = min(sides, key=sides.get)
        if m and m[0] * near[0] + m[1] * near[1] < 0.7:
            stop(f'{ref}: the plug side faces into the board, not out of the nearest edge: rotate it')


def check_antenna(b):
    """Antenna part (module with PCB antenna, or chip antenna) on the edge, keep-out clear of copper/parts/metal."""
    ref = getattr(cfg, 'ANTENNA_PART', 'AE1')
    a = fp(b, ref)
    if a is None:
        return
    abx = box(a)
    if edge_distance(abx) > 1.0:
        stop(f'{ref} is {edge_distance(abx):.1f} mm from the edge: the antenna end must sit on the board edge')
    kx = cfg.ANT_KEEPOUT
    zones = list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]
    if not any(z.GetIsRuleArea() and overlap(box_of_zone(z), kx) for z in zones):
        stop('no keep-out (rule area) at the antenna: run make pcb-setup or draw one (no pour, no vias, all layers)')
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        hit = False
        for layer in z.GetLayerSet().CuStack():
            for i in range(5):
                for j in range(3):
                    x = kx[0] + (kx[2] - kx[0]) * (i + 0.5) / 5
                    y = kx[1] + (kx[3] - kx[1]) * (j + 0.5) / 3
                    p = pcbnew.VECTOR2I(MM(cfg.ORIGIN[0] + x), MM(cfg.ORIGIN[1] + y))
                    if z.HitTestFilledArea(layer, p):
                        stop(f'copper pour {z.GetZoneName() or z.GetNetname()} on {b.GetLayerName(layer)} in the antenna keep-out')
                        hit = True
                        break
                if hit:
                    break
            if hit:
                break
    for f in b.GetFootprints():
        r = f.GetReference()
        if r not in cfg.ANT_PARTS and overlap(box(f), kx):
            stop(f'{r} sits in the antenna keep-out')
    for t in b.GetTracks():
        x, y = rel(t.GetPosition())
        if kx[0] < x < kx[2] and kx[1] < y < kx[3]:
            stop(f'track/via on {short(t.GetNetname())} in the antenna keep-out')
            break
    for mref in cfg.METAL_PARTS:
        f = fp(b, mref)
        if f is None:
            continue
        fbx = box(f)
        gap = max(fbx[0] - kx[2], kx[0] - fbx[2], fbx[1] - kx[3], kx[1] - fbx[3], 0)
        if gap < getattr(cfg, 'METAL_MIN_MM', 10):
            warn(f'{mref} (metal/large) is {gap:.1f} mm from the antenna keep-out; keep >= {getattr(cfg, "METAL_MIN_MM", 10):g} mm or expect detuning')
    u, ae = fp(b, 'U10'), fp(b, 'AE1')
    if u is not None and ae is not None and pad(u, '31'):
        d = dist(pad_xy(pad(u, '31')), pad_xy(pad(ae, '1')))
        (warn if d > 15 else info)(f'RF feed U10 ANT -> AE1 is ~{d:.1f} mm straight-line (keep it short, 50 ohm, no vias)')


def box_of_zone(z):
    bb = z.GetBoundingBox()
    x0, y0 = rel(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop()))
    x1, y1 = rel(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
    return (x0, y0, x1, y1)


def check_routing(b):
    tracks = [t for t in b.GetTracks()]
    if not tracks:
        info('no tracks yet: routing checks (widths, USB pair, RF vias, EP vias) skipped')
        return
    nc = {}
    for name, c in cfg.NETCLASSES.items():
        for pat in c.get('nets', []):
            nc[pat] = (name, c['track'])
    import fnmatch

    def cls(net):
        for pat, v in nc.items():
            if fnmatch.fnmatch(short(net), pat):
                return v
        return ('Default', cfg.NETCLASSES['Default']['track'])

    thin = collections.defaultdict(float)
    lengths = collections.defaultdict(float)
    for t in tracks:
        net = t.GetNetname()
        if t.Type() == pcbnew.PCB_VIA_T:
            if short(net).startswith('ANT_'):
                stop(f'via on RF net {short(net)}: route the antenna feed on the top layer only')
            continue
        name, want = cls(net)
        L = TOMM(t.GetLength())
        lengths[short(net)] += L
        w = TOMM(t.GetWidth())
        if name in ('HighCurrent', 'Power') and w < want * 0.8 - 1e-6:
            thin[(short(net), name, want, w)] += L
    for (net, name, want, w), L in sorted(thin.items()):
        if L <= 2.0:   # a short neck where a wide track enters a small pad is normal
            warn(f'{net} ({name}): {L:.1f} mm of track at {w:.2f} mm, class width {want} mm '
                 '(OK if it is where the track enters a small pad)')
        else:
            (stop if name == 'HighCurrent' and w < 0.5 else warn)(
                f'{net} ({name}): {L:.1f} mm of track at {w:.2f} mm, class width {want} mm')
    if lengths.get('USB_DP') and lengths.get('USB_DM'):
        dl = abs(lengths['USB_DP'] - lengths['USB_DM'])
        (warn if dl > 1.0 else info)(f'USB D+/D- lengths {lengths["USB_DP"]:.1f} / {lengths["USB_DM"]:.1f} mm (diff {dl:.1f})')
    rf = lengths.get('ANT_FEED', 0) + lengths.get('ANT_OUT', 0)
    if rf > 20:
        warn(f'RF feed is {rf:.1f} mm of track: keep it short')
    for ref, (pn, need, what) in getattr(cfg, 'THERMAL_PADS', {}).items():
        f = fp(b, ref)
        ep = pad(f, pn) if f else None
        if ep is None:
            continue
        vias = [t for t in tracks if t.Type() == pcbnew.PCB_VIA_T and ep.HitTest(t.GetPosition())]
        if len(vias) < need:
            warn(f'{ref} {what}: exposed pad has {len(vias)} vias to GND, use >= {need} (0.3 mm drill)')


def check_misc(b):
    for lname in getattr(cfg, 'PLANE_LAYERS', ['In1.Cu']):
        lid = b.GetLayerID(lname)
        mm = collections.Counter()
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_TRACE_T and t.GetLayer() == lid and short(t.GetNetname()) != 'GND':
                mm[short(t.GetNetname())] += TOMM(t.GetLength())
        if mm:
            top = ', '.join(f'{n} {v:.0f} mm' for n, v in mm.most_common(4))
            (stop if sum(mm.values()) > 10 else warn)(
                f'{sum(mm.values()):.0f} mm of signal tracks on the GND plane layer {lname} ({top}): move them to In2.Cu/F.Cu/B.Cu')
    for ref, h in cfg.TALL_PARTS.items():
        if fp(b, ref) is not None:
            info(f'{ref} is ~{h} mm tall: check the enclosure')
    placed = {f.GetReference(): box(f) for f in b.GetFootprints()}
    for ref, bx in placed.items():
        if ref.startswith('TP'):
            covered = [r for r, o in placed.items() if r != ref and overlap(bx, o)]
            if covered:
                warn(f'{ref} test point is covered by {covered}')
    dnp = [f.GetReference() for f in b.GetFootprints() if f.IsDNP()]
    if dnp:
        info('DNP (not assembled): ' + ', '.join(sorted(dnp)))
    if any(not z.IsFilled() for z in b.Zones() if not z.GetIsRuleArea()):
        info('zones not filled: press B in KiCad (or let DRC refill) before checking clearances')
    stack = cfg.COPPER_LAYERS
    if b.GetCopperLayerCount() != stack:
        warn(f'board has {b.GetCopperLayerCount()} copper layers, layout_config says {stack}')


def main():
    b, _ = load_board()
    path = b.GetFileName()
    print(f'checking {path}\n')
    run_drc(path)
    check_pins(b, path)
    if check_outline(b):
        check_inside(b)
        check_edges(b)
        check_antenna(b)
    check_proximity(b)
    check_routing(b)
    check_misc(b)
    for title, items in (('SHOW-STOPPERS', stops), ('WARNINGS', warns), ('INFO', infos)):
        print(f'== {title} ({len(items)})')
        for m in items:
            print('  - ' + m)
        print()
    print('RESULT:', 'NOT READY' if stops else 'no show-stoppers found by the script (still review by eye)')
    sys.exit(1 if stops else 0)


main()
