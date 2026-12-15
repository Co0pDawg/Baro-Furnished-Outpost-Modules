"""Rebuild the furnished modules from the installed game and check the mod folder.

usage: verify_modules.py --game <Barotrauma install folder> [--mod <mod folder>]

The rebuild must match the committed files (the ``.sub`` files by their
decompressed content, since gzip output differs between zlib builds, and the
rest byte for byte).  ``check_filelist`` must pass on the committed
``filelist.xml``, the README module table must equal the one
``tools/module_table.py`` writes, and every module check in
``build_modules.CHECKS`` (root, names, solid, bare_kept, ids, detachable,
allowed, floor, clearance, hardpoints, posters, wires, powered, hallway_pins,
prefab) must pass on the committed files.  Exits 1 on any failure.
"""

from __future__ import annotations

import argparse
import gzip
import logging
import sys
import xml.etree.ElementTree as ET
import zlib
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import build_modules as bm  # noqa: E402
import module_table  # noqa: E402

logger = logging.getLogger(__name__)


def same_content(rel: Path, on_disk: bytes, built: bytes) -> bool:
    """Return True if a committed file matches the fresh build.

    ``.sub`` files compare decompressed, because gzip output depends on the
    zlib build; other files compare byte for byte.  A ``.sub`` that is not
    valid gzip differs.
    """
    if rel.suffix != ".sub":
        return on_disk == built
    try:
        return gzip.decompress(on_disk) == gzip.decompress(built)
    except (OSError, EOFError, zlib.error):
        return False


def verify(game_dir: Path, mod_dir: Path, readme: Path = module_table.README) -> list[str]:
    """Return every difference and check failure between the install and the mod folder.

    ``readme`` is the README whose module table must be up to date.
    """
    layouts = bm.load_layouts()
    game = bm.load_game(game_dir)
    errors: list[str] = []
    try:
        result = bm.build(game_dir, layouts, game)
    except bm.BuildError as err:
        return [f"rebuild: {err}"]
    for rel, data in result.files.items():
        path = mod_dir / rel
        if not path.is_file():
            errors.append(f"{rel.as_posix()} is missing")
        elif not same_content(rel, path.read_bytes(), data):
            errors.append(f"{rel.as_posix()} differs from a fresh build")
    filelist = mod_dir / bm.FILELIST
    if not filelist.is_file():
        errors.append("filelist.xml is missing")
    else:
        errors += [
            f"filelist: {e}"
            for e in bm.check_filelist(filelist.read_text("utf-8"), layouts, game.game_version)
        ]
    if module_table.stale(readme, result.modules, game):
        errors.append(f"{readme.name} module table is stale: run tools/module_table.py")
    if errors:
        return errors
    prefab_root = ET.fromstring((mod_dir / bm.PREFAB_OUTPUT).read_text("utf-8"))
    texts = ET.fromstring((mod_dir / bm.TEXT_OUTPUT).read_text("utf-8"))
    for ctx in result.contexts:
        with gzip.open(mod_dir / "Map" / ctx.layout.output, "rb") as f:
            on_disk = bm.parse_sub(f.read().decode("utf-8"))
        disk_ctx = bm.ModuleContext(ctx.layout, ctx.bare, on_disk, game, prefab_root, texts)
        errors += bm.run_checks(disk_ctx)
    for m in result.modules:
        for line in bm.describe(m, game):
            logger.info("%s", line)
    return errors


def main(argv: Sequence[str] | None = None) -> int:
    """Verify the mod folder against the installed game."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", required=True, type=Path, help="Barotrauma install folder")
    parser.add_argument("--mod", type=Path, default=bm.MOD_DIR, help="mod folder to check")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        errors = verify(args.game, args.mod)
    except bm.BuildError as err:
        errors = [str(err)]
    for line in errors:
        logger.error("FAIL %s", line)
    logger.info("%s", "verify failed" if errors else "verify passed")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
