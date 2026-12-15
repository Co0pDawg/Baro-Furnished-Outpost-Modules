"""Draft a placement table for a bare module from its vanilla twin.

usage: draft_layout.py --game <Barotrauma install folder> --bare <path> --source <path>
                       [--dx N --dy N] --key <key> --prefab <id> --out <file>
                       [--force]

``--bare`` and ``--source`` are ``.sub`` paths relative to the install, as the
tables give them.  The draft keeps every piece of the source that the bare
module does not already have at the same place (after moving by dx, dy) and
that the allow-list allows, from one layer only (layers are alternatives,
such as Coalition and Separatists versions of a spot; event layers are left out).  It guesses each
piece's mount from whether it stands on something, sets ``empty`` on
containers and ``drop_layer`` on layered pieces, and moves every piece that
fails a placement check to a
"left out" comment block, so the draft builds and passes every check as it
is.  The catalogue workstations of the source are printed with their rects,
for a ``reserved`` area; they are not added to the draft.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import build_modules as bm

logger = logging.getLogger(__name__)

SOURCE_KEY = "src"
WORKSTATION_PATTERN = re.compile(r"workstation|trainingstation|terminal")
MAX_ROUNDS = 30
NOT_ALLOWED = "not allowed"


@dataclass(frozen=True)
class Kept:
    """A source piece the draft adds."""

    source_id: int
    ident: str
    mount: str
    empty: bool
    drop_layer: bool


@dataclass(frozen=True)
class LeftOut:
    """A source piece the draft leaves out, and why."""

    source_id: int
    ident: str
    reason: str


@dataclass(frozen=True)
class Workstation:
    """A workstation of the source that a catalogue sells, at its moved rect."""

    source_id: int
    ident: str
    rect: bm.Rect


@dataclass(frozen=True)
class Draft:
    """A drafted placement table."""

    header: Mapping[str, str]
    source_file: str
    dx: int
    dy: int
    kept: tuple[Kept, ...]
    left_out: tuple[LeftOut, ...]
    workstations: tuple[Workstation, ...]

    def data(self) -> dict[str, object]:
        """Return the table as ``tomllib`` would load it."""
        return {
            **self.header,
            "sources": {SOURCE_KEY: self.source_file},
            "pieces": [_piece_data(k, self.dx, self.dy) for k in self.kept],
        }

    def toml(self) -> str:
        """Return the table as TOML, in the style of ``tools/layouts``."""
        lines = [
            f"# Placement table: {self.header['display_name']} (draft).",
            f"# Drafted by tools/draft_layout.py from {self.source_file}"
            f" (dx {self.dx}, dy {self.dy}); tune it by hand.",
        ]
        if self.workstations:
            lines.append("# Catalogue workstations in the source (keep their floor clear):")
            lines += [
                f'#   {w.ident} {w.source_id}: reserved rect "{w.rect.text()}"'
                for w in self.workstations
            ]
        lines += [f"# {line}" for line in left_out_lines(self.left_out)]
        for name in ("key", "display_name", "description", "summary"):
            lines.append(f"{name} = {json.dumps(self.header[name])}")
        for name in ("bare_file", "bare_prefab", "output"):
            lines.append(f"{name} = {json.dumps(self.header[name])}")
        lines += ["", f"sources = {{ {SOURCE_KEY} = {json.dumps(self.source_file)} }}", ""]
        lines.append("pieces = [")
        for k in self.kept:
            extra = "".join(
                f", {flag} = true"
                for flag, on in (("empty", k.empty), ("drop_layer", k.drop_layer))
                if on
            )
            lines.append(
                f'  {{ source = "{SOURCE_KEY}", id = {k.source_id}, dx = {self.dx}, '
                f'dy = {self.dy}, mount = "{k.mount}"{extra} }},  # {k.ident}'
            )
        lines.append("]")
        return "\n".join(lines) + "\n"


def left_out_lines(left_out: Sequence[LeftOut]) -> list[str]:
    """Return the "left out" comment lines: not-allowed pieces by identifier, then the rest."""
    if not left_out:
        return []
    lines = ["Left out:"]
    by_ident: dict[str, list[int]] = defaultdict(list)
    for x in left_out:
        if x.reason == NOT_ALLOWED:
            by_ident[x.ident].append(x.source_id)
    if by_ident:
        lines.append(f"  {NOT_ALLOWED}:")
        lines += [f"    {i} {sorted(ids)}" for i, ids in sorted(by_ident.items())]
    lines += [f"  {x.ident} {x.source_id}: {x.reason}" for x in left_out if x.reason != NOT_ALLOWED]
    return lines


def _piece_data(k: Kept, dx: int, dy: int) -> dict[str, object]:
    out: dict[str, object] = {
        "source": SOURCE_KEY,
        "id": k.source_id,
        "dx": dx,
        "dy": dy,
        "mount": k.mount,
    }
    if k.empty:
        out["empty"] = True
    if k.drop_layer:
        out["drop_layer"] = True
    return out


def layer_of(e: bm.Entity) -> str:
    """Return the layer a source piece is saved on, or "" for none."""
    return next((v for k, v in e.attrs.items() if k.lower() == "layer"), "")


def _wired(e: bm.Entity) -> bool:
    return "<link " in e.text or "linked" in e.attrs


def _is_poster(ident: str) -> bool:
    return "poster" in ident


def draft(
    bare_text: str,
    source_text: str,
    game: bm.GameData,
    header: Mapping[str, str],
    source_file: str,
    dx: int = 0,
    dy: int = 0,
) -> Draft:
    """Return the drafted table for a bare module and its vanilla twin.

    ``header`` holds the table's key, display_name, description, summary,
    bare_file, bare_prefab and output.  Raises BuildError if the draft still
    fails a check that no single piece causes.
    """
    bare = bm.parse_sub(bare_text)
    src = bm.parse_sub(source_text)
    at_place = Counter((e.ident, e.rect) for e in bare.entities if e.rect is not None)
    inside: dict[int, int] = {}
    for e in src.entities:
        for m in re.finditer(r'contained="([^"]*)"', e.text):
            for i in re.findall(r"\d+", m.group(1)):
                inside[int(i)] = e.id or 0
    farming = game.category(header["bare_prefab"]) == bm.FARMING_CATEGORY
    bounds, _ = bm.entity_bounds(bare)
    hulls = [h for h in bare.entities if h.kind == "Hull" and h.rect]
    posters = Counter(e.ident for e in bare.entities if _is_poster(e.ident) and e.rect)
    poster_rooms = Counter(
        (e.ident, bm._room_of(e.rect, hulls))
        for e in bare.entities
        if _is_poster(e.ident) and e.rect
    )
    left: list[LeftOut] = []
    stations: list[Workstation] = []
    allowed: list[tuple[bm.Entity, bm.Rect]] = []
    for e in src.entities:
        r = e.rect
        if e.kind not in ("Item", "Structure") or r is None or e.id is None or e.is_wire():
            continue
        moved = r.moved(dx, dy)
        if at_place[(e.ident, moved)] > 0:
            at_place[(e.ident, moved)] -= 1
            continue
        if e.ident in game.catalog and WORKSTATION_PATTERN.search(e.ident):
            stations.append(Workstation(e.id, e.ident, moved))
        reason = _first_reason(e, moved, game, farming, inside, bounds)
        if reason is not None:
            left.append(LeftOut(e.id, e.ident, reason))
        else:
            allowed.append((e, moved))
    # Layers are alternatives (Coalition or Separatists), and drop_layer shows a
    # piece always: keep one layer, the one with the most allowed pieces, so two
    # alternatives never show together.
    layers = Counter(layer_of(e) for e, _ in allowed if layer_of(e))
    chosen = min(layers.items(), key=lambda kv: (-kv[1], kv[0]))[0] if layers else ""
    candidates: list[tuple[bm.Entity, bm.Rect]] = []
    for e, moved in allowed:
        assert e.id is not None
        reason = None
        if layer_of(e) not in ("", chosen):
            reason = f"other layer {layer_of(e)}"
        elif _is_poster(e.ident):
            room = bm._room_of(moved, hulls)
            if posters[e.ident] >= 2:
                reason = "third poster"
            elif poster_rooms[(e.ident, room)] >= 1:
                reason = "same poster twice in one room"
            else:
                posters[e.ident] += 1
                poster_rooms[(e.ident, room)] += 1
        if reason is not None:
            left.append(LeftOut(e.id, e.ident, reason))
        else:
            candidates.append((e, moved))
    kept = _guess(candidates, bare, src, game, dx, dy, header, left)
    for _ in range(MAX_ROUNDS):
        failing = _failing(kept, bare_text, source_text, game, header, source_file, dx, dy)
        if not failing:
            return Draft(header, source_file, dx, dy, tuple(kept), tuple(left), tuple(stations))
        left += [
            LeftOut(k.source_id, k.ident, failing[k.source_id])
            for k in kept
            if k.source_id in failing
        ]
        kept = [k for k in kept if k.source_id not in failing]
    raise bm.BuildError(f"{header['key']}: draft did not settle in {MAX_ROUNDS} rounds")


def _first_reason(
    e: bm.Entity,
    moved: bm.Rect,
    game: bm.GameData,
    farming: bool,
    inside: Mapping[int, int],
    bounds: bm.Rect,
) -> str | None:
    if e.ident in bm.FARMING_ONLY and not farming:
        return "farming modules only"
    if not bm.is_allowed(e.ident, e.kind):
        return NOT_ALLOWED
    if e.id is not None and e.id in inside:
        return f"inside item {inside[e.id]}"
    if _wired(e):
        return "wired"
    if layer_of(e).strip().lower() not in bm.FACTION_LAYERS | {""}:
        return f"event layer {layer_of(e)}"
    if e.kind == "Structure" and e.ident in game.solid_structures:
        return "physics body"
    if not (
        bounds.x <= moved.x
        and moved.right <= bounds.right
        and bounds.bottom <= moved.bottom
        and moved.top <= bounds.top
    ):
        return "outside the module bounds"
    return None


def _guess(
    candidates: Sequence[tuple[bm.Entity, bm.Rect]],
    bare: bm.SubDoc,
    src: bm.SubDoc,
    game: bm.GameData,
    dx: int,
    dy: int,
    header: Mapping[str, str],
    left: list[LeftOut],
) -> list[Kept]:
    """Return the candidates with a guessed mount; drop those the generator refuses.

    A piece is mounted on the floor if it stands on a bare floor, table, shelf
    or box, or on another such piece, or if the catalogue attaches it to the
    floor; otherwise on the wall.  A painted backdrop is always on the wall.
    Refused pieces go to ``left``.
    """
    lay = bm.parse_layout({**header, "sources": {SOURCE_KEY: ""}}, f"{header['key']} draft")
    supports = bm.support_rects(bare, game)
    floor: set[int] = set()
    changed = True
    while changed:
        changed = False
        base = supports + [r for e, r in candidates if e.id in floor]
        for e, r in candidates:
            if e.id not in floor and any(stands_on_other(r, s) for s in base):
                assert e.id is not None
                floor.add(e.id)
                changed = True
    out: list[Kept] = []
    for e, _ in candidates:
        assert e.id is not None
        entry = game.catalog.get(e.ident)
        on_floor = e.id in floor and not bm.BACKDROP_PATTERN.search(e.ident)
        mount = "floor" if on_floor or (entry and entry.attaches_to_floor) else "wall"
        empty = e.ident in bm.EMPTY_LOCKERS or bool(re.search(r'contained="[^"]*\d', e.text))
        empty = empty or "<Planter " in e.text
        drop_layer = any(k.lower() == "layer" for k in e.attrs)
        kept = Kept(e.id, e.ident, mount, empty, drop_layer)
        spec = bm.PieceSpec(
            key=str(e.id),
            mount=mount,
            source=SOURCE_KEY,
            source_id=e.id,
            dx=dx,
            dy=dy,
            empty=empty,
            drop_layer=drop_layer,
        )
        try:  # what the generator itself refuses, such as a sold item without Tags
            bm._piece_text(spec, 1, {SOURCE_KEY: src}, {}, lay, game)
        except bm.BuildError as err:
            left.append(LeftOut(e.id, e.ident, str(err).split(": ", 1)[-1]))
            continue
        out.append(kept)
    return out


def stands_on_other(r: bm.Rect, s: bm.Rect) -> bool:
    """Return True if ``r`` stands on ``s`` and is not ``s`` itself."""
    return r != s and bm.stands_on(r, s)


def _failing(
    kept: Sequence[Kept],
    bare_text: str,
    source_text: str,
    game: bm.GameData,
    header: Mapping[str, str],
    source_file: str,
    dx: int,
    dy: int,
) -> dict[int, str]:
    """Return the source IDs of the kept pieces that fail, with the reason."""
    data = {
        **header,
        "sources": {SOURCE_KEY: source_file},
        "pieces": [_piece_data(k, dx, dy) for k in kept],
    }
    lay = bm.parse_layout(data, f"{header['key']} draft")
    module = bm.furnish(lay, bare_text, {SOURCE_KEY: source_text}, game)
    ctx = bm.ModuleContext(
        lay,
        bm.parse_sub(bare_text),
        bm.parse_sub(module.text),
        game,
        ET.fromstring(bm.prefab_xml([module], game)),
        ET.fromstring(bm.text_xml([lay])),
    )
    by_new = {a.entity_id: k for a, k in zip(module.added, kept, strict=True)}
    idents = {e.id: e.ident for e in ctx.added}
    out: dict[int, str] = {}
    stray = []
    for err in bm.run_checks(ctx):
        msg = err.split(": ", 2)[2]
        hit = next((k for i, k in by_new.items() if msg.startswith(f"{idents.get(i)} {i} ")), None)
        if hit is None:
            stray.append(err)
            continue
        out.setdefault(hit.source_id, _reason(msg))
    if stray:
        raise bm.BuildError("draft fails checks no piece causes:\n  " + "\n  ".join(stray))
    return out


def _reason(msg: str) -> str:
    blocks = re.search(r"blocks (\w+ \d+)", msg)
    if blocks:
        return f"blocks {blocks.group(1)}"
    for needle, reason in (
        ("does not stand on anything", "off the floor"),
        ("leaves the hulls", "outside the hulls"),
        ("does not fit inside one room", "backdrop wider than one room"),
    ):
        if needle in msg:
            return reason
    return msg.split(" ", 2)[2] if msg.count(" ") >= 2 else msg


def header_for(
    game: bm.GameData, key: str, prefab: str, bare_file: str, source_file: str
) -> dict[str, str]:
    """Return the table header a draft starts with; the texts are placeholders to tune."""
    name = bm.expected_display_name(prefab, game)
    bare_name = game.module_names[prefab.lower()]
    stem = Path(bare_file).stem
    twin = Path(source_file).stem
    return {
        "key": key,
        "display_name": name,
        "description": (
            f"The {bare_name.lower()} with furniture from the vanilla {twin} already in place."
            " Furniture sold in the catalogues can be picked up again."
        ),
        "summary": f"furniture from the vanilla {twin}",
        "bare_file": bare_file,
        "bare_prefab": prefab.lower(),
        "output": f"Furnished_{stem.removeprefix('Empty')}.sub",
    }


def _relative(game: Path, path: Path) -> str:
    if path.is_absolute():
        try:
            return path.resolve().relative_to(game.resolve()).as_posix()
        except ValueError as err:
            raise bm.BuildError(f"{path} is not inside the install {game}") from err
    return path.as_posix()


def main(argv: Sequence[str] | None = None) -> int:
    """Write a drafted placement table and report what it kept and left out."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", required=True, type=Path, help="Barotrauma install folder")
    parser.add_argument("--bare", required=True, type=Path, help="bare module .sub")
    parser.add_argument("--source", required=True, type=Path, help="vanilla twin .sub")
    parser.add_argument("--dx", type=int, default=0, help="move source pieces right by N")
    parser.add_argument("--dy", type=int, default=0, help="move source pieces up by N")
    parser.add_argument("--key", required=True, help="table key")
    parser.add_argument("--prefab", required=True, help="bare module prefab identifier")
    parser.add_argument("--out", required=True, type=Path, help="TOML file to write")
    parser.add_argument("--force", action="store_true", help="replace an existing --out")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.out.exists() and not args.force:
        logger.error("draft failed: %s exists; pass --force to replace it", args.out)
        return 1
    try:
        game = bm.load_game(args.game)
        bare_file = _relative(args.game, args.bare)
        source_file = _relative(args.game, args.source)
        header = header_for(game, args.key, args.prefab, bare_file, source_file)
        result = draft(
            bm.read_sub(args.game / bare_file),
            bm.read_sub(args.game / source_file),
            game,
            header,
            source_file,
            args.dx,
            args.dy,
        )
    except bm.BuildError as err:
        logger.error("draft failed: %s", err)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(result.toml(), encoding="utf-8", newline="\n")
    report(result)
    logger.info("wrote %s", args.out)
    return 0


def report(result: Draft) -> None:
    """Log the kept and left-out counts and the workstations."""
    logger.info(
        "%s: %d pieces kept, %d left out",
        result.header["key"],
        len(result.kept),
        len(result.left_out),
    )
    for w in result.workstations:
        logger.info("workstation %s %d at rect %s", w.ident, w.source_id, w.rect.text())


if __name__ == "__main__":
    sys.exit(main())
