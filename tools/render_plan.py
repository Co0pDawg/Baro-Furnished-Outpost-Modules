"""Draw a labelled floor plan of each furnished module.

usage: render_plan.py --game <Barotrauma install folder> --out <folder> [--only <key>]

Bare pieces are grey, added pieces, added and rerouted wires green, doors, hatches, stairs
and ladders red, reserved floor space blue.  One PNG per module goes into the
``--out`` folder, which should be outside the repository.  The plans are
drawn from the in-memory build, so a table that fails a check still draws.
``--only`` draws one table, by its ``key``; ``--layouts`` reads the tables
from another folder (such as drafts from ``tools/draft_layout.py``).
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from collections.abc import Sequence
from pathlib import Path

import build_modules as bm
from PIL import Image, ImageDraw

logger = logging.getLogger(__name__)

MARGIN = 60
GREY = (130, 130, 130)
GREEN = (0, 140, 0)
RED = (220, 0, 0)
BLUE = (0, 70, 230)
HULL_FILL = (236, 241, 255)
SOLID_FILL = (205, 205, 205)
SKIP_PATTERN = re.compile(r"wall|decal|^opbg|back|cable|pipe|duct|^fina|shell|label$")


def render(module: bm.BuiltModule, bare: bm.SubDoc, game: bm.GameData, out: Path) -> Path:
    """Draw one module and return the PNG path."""
    furn = bm.parse_sub(module.text)
    hulls = [e.rect for e in furn.entities if e.kind == "Hull" and e.rect]
    x0 = min(h.x for h in hulls) - MARGIN
    x1 = max(h.right for h in hulls) + MARGIN
    y0 = min(h.bottom for h in hulls) - MARGIN
    y1 = max(h.top for h in hulls) + MARGIN
    image = Image.new("RGB", (x1 - x0, y1 - y0), "white")
    draw = ImageDraw.Draw(image)

    def box(
        r: bm.Rect, outline: tuple[int, int, int], label: str = "", fill: object = None
    ) -> None:
        corners = (r.x - x0, y1 - r.top, r.right - x0, y1 - r.bottom)
        draw.rectangle(corners, outline=outline, fill=fill, width=2)  # type: ignore[arg-type]
        if label:
            draw.text((corners[0] + 3, corners[1] + 2), label, fill=outline)

    for h in hulls:
        box(h, (0, 0, 0), fill=HULL_FILL)
    for e in bare.entities:
        r = e.rect
        if r is None or e.kind != "Structure" or e.ident not in game.solid_structures:
            continue
        box(r, GREY, fill=SOLID_FILL)
    for e in bare.entities:
        r = e.rect
        if r is None or e.kind not in ("Item", "Structure") or e.is_wire():
            continue
        if e.ident in game.solid_structures or SKIP_PATTERN.search(e.ident):
            continue
        box(r, GREY, e.ident[:18])
    for b in bm.blockers(furn, game):
        box(b.rect, RED, f"{b.kind} {b.entity_id}")
    added = {a.entity_id: a for a in module.added}
    by_id = furn.by_id()
    wires = [by_id[i] for i, a in added.items() if a.is_wire]
    wires += [by_id[r.wire_id] for r in module.layout.reroutes]
    for e in wires:
        nodes = re.search(r'nodes="([^"]*)"', e.text)
        if nodes:
            pts = [float(v) for v in nodes.group(1).split(";")]
            xy = [(pts[i] - x0, y1 - pts[i + 1]) for i in range(0, len(pts), 2)]
            draw.line(xy, fill=GREEN, width=2)
    for entity_id, a in added.items():
        e = by_id[entity_id]
        if a.is_wire:
            continue
        if e.rect is not None:
            short = e.ident.replace("opdeco_", "").replace("op_", "")
            if short.startswith("labelscaptureitletter"):
                short = short[-1]
            box(e.rect, GREEN, short[:18])
    for area in module.layout.reserved:
        box(area.rect, BLUE, area.label)
    title = f"{module.layout.display_name} ({bare.name}): {len(added)} added, price {module.price}"
    draw.text((8, 8), title, fill=(0, 0, 0))
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{module.layout.key}.png"
    image.save(path)
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """Render every placement table, or the one ``--only`` names."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", required=True, type=Path, help="Barotrauma install folder")
    parser.add_argument("--out", required=True, type=Path, help="folder for the PNG files")
    parser.add_argument("--only", help="key of the one table to draw")
    parser.add_argument("--layouts", type=Path, default=bm.LAYOUT_DIR, help="table folder")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        game = bm.load_game(args.game)
        layouts = [lay for lay in bm.load_layouts(args.layouts) if args.only in (None, lay.key)]
        if not layouts:
            raise bm.BuildError(f"no placement table with key {args.only}")
        for lay in layouts:
            bare_text = bm.read_sub(args.game / lay.bare_file)
            sources = {k: bm.read_sub(args.game / v) for k, v in lay.sources.items()}
            module = bm.furnish(lay, bare_text, sources, game)
            logger.info("wrote %s", render(module, bm.parse_sub(bare_text), game, args.out))
    except bm.BuildError as err:
        logger.error("render failed: %s", err)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
