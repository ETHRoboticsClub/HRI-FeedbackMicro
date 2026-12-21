"""Autoroute the board with Freerouting (headless, offline), then import the result into the .kicad_pcb.

    <KiCad python> scripts/autoroute.py [board]          route the signal nets
    ... --skip ''                                        route everything (power too: not recommended)
    ... --passes 20                                      more passes (slower)
    ... --rip-thin                                       first re-route nets that have too-thin tracks
    ... --optimize                                       also run Freerouting's clean-up stage (+~5 min)

By default it does NOT route the net classes in layout_config.AUTOROUTE_SKIP (power, USB, antenna feed):
route those by hand first, short and wide; the autorouter then does the many thin signal tracks.

Run with the project CLOSED in KiCad. Recommended flow:
  1. route the critical parts by hand first (antenna feed, nRF decoupling + DC/DC, USB pair, boost loop)
  2. select those tracks and lock them (L): Freerouting keeps locked tracks as they are
  3. run this script, open the board, look at the result, then make pcb-check

Existing unlocked tracks may be rerouted. The board before routing is saved in feedback_pcb-backups/.
Freerouting's command-line build is downloaded once from its GitHub release into ~/Library/Caches/freerouting
(runs offline, no telemetry, no Java needed on macOS/Linux).
GND is not drawn as tracks: Freerouting connects GND pads to the GND pours/plane with vias.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import pcbnew

from _common import ensure_dru, cfg, load_board

FR_VERSION = '2.6.0'
FR_RELEASE = f'https://github.com/freerouting/freerouting/releases/download/v{FR_VERSION}/'
FR_CACHE = os.path.expanduser('~/Library/Caches/freerouting')
CLI_BUILDS = {('darwin', 'arm64'): 'macos-arm64', ('darwin', 'x86_64'): 'macos-x64',
              ('linux', 'x86_64'): 'linux-x64', ('linux', 'aarch64'): 'linux-arm64'}



def router_command():
    """Freerouting's native command-line build (no Java needed); the jar + Java 25 as a fallback."""
    build = CLI_BUILDS.get((sys.platform, os.uname().machine))
    if build:
        exe = os.path.join(FR_CACHE, f'freerouting-cli-{FR_VERSION}-{build}', 'freerouting-cli')
        if not os.path.exists(exe):
            print(f'downloading Freerouting {FR_VERSION} command-line build (once, ~23 MB) ...')
            os.makedirs(os.path.dirname(exe), exist_ok=True)
            tgz = exe + '.tar.gz'
            subprocess.run(['curl', '-fsSL', '--retry', '2', '-o', tgz,
                            FR_RELEASE + f'freerouting-cli-{FR_VERSION}-{build}.tar.gz'], check=True)
            subprocess.run(['tar', 'xzf', tgz, '-C', os.path.dirname(exe)], check=True)
            os.remove(tgz)
        return [exe]
    jar = os.path.join(FR_CACHE, f'freerouting-{FR_VERSION}.jar')
    java = shutil.which('java')
    if not java:
        sys.exit('Freerouting needs Java 25+ on this platform: install it and retry')
    if not os.path.exists(jar):
        os.makedirs(FR_CACHE, exist_ok=True)
        subprocess.run(['curl', '-fsSL', '-o', jar, FR_RELEASE + f'freerouting-{FR_VERSION}.jar'], check=True)
    return [java, '-jar', jar]


def stats(b):
    tracks = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
    vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    length = sum(pcbnew.ToMM(t.GetLength()) for t in tracks)
    return len(tracks), len(vias), length


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('board', nargs='?')
    ap.add_argument('--passes', type=int, default=cfg.AUTOROUTE_PASSES)
    ap.add_argument('--skip', default=','.join(cfg.AUTOROUTE_SKIP), help='comma-separated net classes not to route')
    ap.add_argument('--rip-thin', action='store_true', help='first remove the routing of nets that have tracks narrower than their net class')
    ap.add_argument('--optimize', action='store_true', help='run the clean-up stage too (+5 min, small gain)')
    ap.add_argument('--timeout', type=int, default=1800, help='seconds')
    args = ap.parse_args()

    b, standalone = load_board()
    if not standalone:
        sys.exit('run this from a terminal with the project closed (make pcb-route), not from the KiCad console')
    board_path = os.path.abspath(b.GetFileName())
    base = os.path.splitext(board_path)[0]
    if not any(d.GetLayer() == pcbnew.Edge_Cuts for d in b.GetDrawings()):
        sys.exit('no board outline: run make pcb-setup first')

    router = router_command()
    dru = ensure_dru(board_path)

    bak_dir = os.path.join(os.path.dirname(board_path), os.path.basename(base) + '-backups')
    os.makedirs(bak_dir, exist_ok=True)
    bak = os.path.join(bak_dir, time.strftime('before-autoroute-%Y%m%d-%H%M%S.kicad_pcb'))
    shutil.copy2(board_path, bak)

    # tracks narrower than their net class (e.g. power the router squeezed down): remove them so they get re-routed
    if args.rip_thin:
        import fnmatch
        def class_width(net):
            name = net.split('/')[-1]
            for c in cfg.NETCLASSES.values():
                if any(fnmatch.fnmatch(name, p) for p in c.get('nets', [])):
                    return c['track']
            return 0
        # remove the whole net's routing (tracks and vias), not just the thin pieces, so no stubs are left
        # (nets with more than 2 mm of too-thin track in total; shorter necks at small pads are fine)
        from collections import Counter
        thin_mm = Counter()
        for t in b.GetTracks():
            if t.GetClass() == 'PCB_TRACK' and pcbnew.ToMM(t.GetWidth()) < class_width(t.GetNetname()) - 0.01:
                thin_mm[t.GetNetname()] += pcbnew.ToMM(t.GetLength())
        nets = {n for n, mm in thin_mm.items() if mm > 2.0}
        gone = [t for t in b.GetTracks() if t.GetNetname() in nets]
        for t in gone:
            b.Delete(t)
        print(f'--rip-thin: removed the routing of {", ".join(sorted(n.split("/")[-1] for n in nets)) or "nothing"}'
              f' ({len(gone)} tracks/vias) to re-route at full width')

    # keep everything already drawn: lock existing tracks and vias so Freerouting treats them as fixed
    hand = [t for t in b.GetTracks() if not t.IsLocked()]
    for t in hand:
        t.SetLocked(True)
    if hand:
        print(f'locked {len(hand)} existing tracks/vias so the router keeps them')

    n0 = stats(b)
    work = tempfile.mkdtemp(prefix='autoroute-')
    dsn, ses = os.path.join(work, 'board.dsn'), os.path.join(work, 'board.ses')
    if not pcbnew.ExportSpecctraDSN(b, dsn):
        sys.exit('KiCad could not export the Specctra DSN file')
    # In1.Cu is the solid GND plane: mark it as a power layer so Freerouting never routes signals on it
    # (tracks there would cut the plane under the boost converter, USB and module)
    txt = open(dsn).read()
    for lname in getattr(cfg, 'PLANE_LAYERS', ['In1.Cu']):
        txt = re.sub(r'(\(layer ' + re.escape(lname) + r'\s*\(type )signal\)', r'\1power)', txt)
    open(dsn, 'w').write(txt)
    inputs = [dsn, base + '.kicad_pro', board_path, dru]
    cmd = router + ['-de', '+'.join(inputs), '-do', ses,
           '--gui.enabled=false', '--usage_and_diagnostic_data.disable_analytics=true',
           f'--router.autorouter.max_passes={args.passes}',
           '--router.neck_width_um=10000',   # wider than every class = never narrow a track below its class width
           f'--router.optimizer.enabled={"true" if args.optimize else "false"}',
           # Freerouting starts up to 5 extra strategies (x20 passes) when it "stagnates"; it skips them when it
           # stops at the pass limit instead. So make the stagnation limit unreachable: the run ends after N passes.
           f'--router.autorouter.stagnation_pass_limit={args.passes + 100}']
    if args.skip:
        cmd.append(f'--router.autorouter.ignore_net_classes={args.skip}')
    print(f'routing with Freerouting, up to {args.passes} passes of ~20 s, about 4 min (skipping: {args.skip or "nothing"}) ...')
    log = os.path.join(work, 'freerouting.log')
    with open(log, 'w') as lf:
        r = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, timeout=args.timeout, cwd=work)
    tail = open(log).read().splitlines()
    for line in [l for l in tail if 'unrouted' in l.lower() or 'ERROR' in l or 'WARN' in l][-12:]:
        print('  freerouting:', line.strip()[:200])
    if r.returncode != 0 or not os.path.exists(ses):
        print('\n'.join(tail[-20:]))
        sys.exit(f'Freerouting failed (log: {log}); the board was not changed')

    if not pcbnew.ImportSpecctraSES(b, ses):
        sys.exit('KiCad could not import the routing result; the board was not changed')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(board_path, b)
    n1 = stats(b)
    print(f'tracks {n0[0]} -> {n1[0]}, vias {n0[1]} -> {n1[1]}, track length {n0[2]:.0f} -> {n1[2]:.0f} mm')
    print(f'saved {board_path}\nbefore-routing copy: {bak}\nlog: {log}')
    print('next: open the board in KiCad and look at it, then run make pcb-check')


main()
