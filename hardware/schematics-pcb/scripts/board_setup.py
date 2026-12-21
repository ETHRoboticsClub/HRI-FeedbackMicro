"""Board setup: outline, 4 copper layers, design rules, net classes, GND pours, antenna keep-out, mounting holes.

Run with the project CLOSED in KiCad (it edits the .kicad_pcb and .kicad_pro):
    make pcb-setup
or  <KiCad python> scripts/board_setup.py [board.kicad_pcb]

Safe to re-run: it replaces the outline and the zones it made earlier (names starting with "auto_").
"""
import json
import os

import pcbnew

from _common import MM, P, cfg, ensure_dru, load_board, save_board


def outline(b):
    for d in list(b.GetDrawings()):
        if d.GetLayer() == pcbnew.Edge_Cuts:
            b.Delete(d)
    w, h, r = cfg.W, cfg.H, cfg.CORNER_R
    segs = [((r, 0), (w - r, 0)), ((w, r), (w, h - r)), ((w - r, h), (r, h)), ((0, h - r), (0, r))]
    arcs = [((w - r, 0), (w, r), (w - r, r)), ((w, h - r), (w - r, h), (w - r, h - r)),
            ((r, h), (0, h - r), (r, h - r)), ((0, r), (r, 0), (r, r))]
    for a, c in segs:
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a)); s.SetEnd(P(*c))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        b.Add(s)
    for a, c, ctr in arcs:
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        import math
        mx = ctr[0] + r * math.cos(math.atan2((a[1] + c[1]) / 2 - ctr[1], (a[0] + c[0]) / 2 - ctr[0]))
        my = ctr[1] + r * math.sin(math.atan2((a[1] + c[1]) / 2 - ctr[1], (a[0] + c[0]) / 2 - ctr[0]))
        s.SetArcGeometry(P(*a), P(mx, my), P(*c))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        b.Add(s)
    print(f'outline {cfg.W} x {cfg.H} mm, r={cfg.CORNER_R}')


def layers(b):
    b.SetCopperLayerCount(cfg.COPPER_LAYERS)
    print('copper layers', b.GetCopperLayerCount())


def rules(b):
    ds = b.GetDesignSettings()
    r = cfg.RULES
    for attr, val in [('m_MinClearance', r['min_clearance']), ('m_TrackMinWidth', r['min_track']),
                      ('m_ViasMinSize', r['min_via']), ('m_MinThroughDrill', r['min_drill']),
                      ('m_CopperEdgeClearance', r['copper_edge']), ('m_HoleClearance', r['hole_clearance'])]:
        if hasattr(ds, attr):
            setattr(ds, attr, MM(val))
        else:
            print('  (rule not settable from Python here, set it in Board Setup):', attr)
    # small 0402 GND pads between tracks often get only one thermal spoke to the pour: accept 1
    if hasattr(ds, 'm_MinResolvedSpokes'):
        ds.m_MinResolvedSpokes = r.get('min_spokes', 1)


def netclasses(board_path):
    pro = os.path.splitext(board_path)[0] + '.kicad_pro'
    d = json.load(open(pro))
    ns = d['net_settings']
    base = next(c for c in ns['classes'] if c['name'] == 'Default')
    classes, patterns = [], []
    for prio, (name, c) in enumerate(cfg.NETCLASSES.items()):
        k = dict(base)
        k.update(name=name, track_width=c['track'], clearance=c['clearance'], via_diameter=c['via'], via_drill=c['drill'])
        if 'diff_width' in c:
            k.update(diff_pair_width=c['diff_width'], diff_pair_gap=c['diff_gap'])
        k['priority'] = 2147483647 if name == 'Default' else prio
        classes.append(k)
        # local nets are named /<sheet>/<net>: match on the end of the name
        patterns += [{'netclass': name, 'pattern': p if p.startswith('*') else '*' + p} for p in c.get('nets', [])]
    ns['classes'] = classes
    ns['netclass_patterns'] = patterns
    json.dump(d, open(pro, 'w'), indent=2)
    open(pro, 'a').write('\n')
    print('net classes:', ', '.join(cfg.NETCLASSES))


def zones(b):
    for z in list(b.Zones()):
        if z.GetZoneName().startswith('auto_'):
            b.Delete(z)
    gnd = b.FindNet('GND')
    inset = 0.3
    rect = [(inset, inset), (cfg.W - inset, inset), (cfg.W - inset, cfg.H - inset), (inset, cfg.H - inset)]
    pour_layers = [pcbnew.F_Cu, pcbnew.B_Cu] + ([pcbnew.In1_Cu] if cfg.COPPER_LAYERS >= 4 else [])
    for layer in pour_layers:
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        if gnd:
            z.SetNet(gnd)
        o = z.Outline(); o.NewOutline()
        for x, y in rect:
            p = P(x, y); o.Append(p.x, p.y)
        z.SetZoneName('auto_GND_' + b.GetLayerName(layer).replace('.', '_'))
        z.SetLocalClearance(MM(0.2))
        z.SetMinThickness(MM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetAssignedPriority(0)
        b.Add(z)
    # antenna keep-out: no pour, no vias on any copper layer (pads and the feed track are allowed)
    x0, y0, x1, y1 = cfg.ANT_KEEPOUT
    k = pcbnew.ZONE(b)
    k.SetIsRuleArea(True)
    k.SetLayerSet(pcbnew.LSET.AllCuMask())
    for name, val in [('SetDoNotAllowZoneFills', True), ('SetDoNotAllowCopperPour', True), ('SetDoNotAllowVias', True),
                      ('SetDoNotAllowTracks', False), ('SetDoNotAllowPads', False), ('SetDoNotAllowFootprints', False)]:
        if hasattr(k, name):
            getattr(k, name)(val)
    o = k.Outline(); o.NewOutline()
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        p = P(x, y); o.Append(p.x, p.y)
    k.SetZoneName('auto_ANT_KEEPOUT')
    b.Add(k)
    print('zones: GND pours on', [b.GetLayerName(l) for l in pour_layers], '+ antenna keep-out')


def holes(b):
    for f in list(b.GetFootprints()):
        if f.GetReference().startswith('H') and f.GetFPIDAsString().startswith('MountingHole:'):
            b.Delete(f)
    lib = os.path.join(os.environ.get('KICAD10_FOOTPRINT_DIR', '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'),
                       'MountingHole.pretty')
    for i, (x, y) in enumerate(cfg.MOUNTING_HOLES):
        f = pcbnew.FootprintLoad(lib, 'MountingHole_2.2mm_M2')
        f.SetReference(f'H{i + 1}'); f.SetPosition(P(x, y))
        b.Add(f)
    if cfg.MOUNTING_HOLES:
        print('mounting holes', len(cfg.MOUNTING_HOLES))


def main():
    b, standalone = load_board()
    outline(b); layers(b); rules(b); zones(b); holes(b)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    save_board(b, standalone)
    print('custom rules:', ensure_dru(b.GetFileName()))
    if standalone:   # after saving: SaveBoard rewrites the .kicad_pro
        netclasses(b.GetFileName())
    else:
        print('net classes: not written from inside KiCad; run this script standalone with the project closed')


main()
