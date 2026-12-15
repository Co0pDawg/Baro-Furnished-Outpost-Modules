"""Tests against the installed game: the real build, the committed files, and real mutants.

Set FOM_GAME to the Barotrauma install folder (with Home & Harbor) to run them.
They skip only when FOM_GAME is unset; set to a folder without the game or the
DLC, every test fails.
"""

from __future__ import annotations

import os
import re
import shutil
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import build_modules as bm
import pytest
import verify_modules

GAME_ENV = "FOM_GAME"
_game_dir = os.environ.get(GAME_ENV, "")

pytestmark = pytest.mark.skipif(
    not _game_dir,
    reason=f"game tests need {GAME_ENV} set to a Barotrauma install with Home & Harbor",
)


@pytest.fixture(scope="module", autouse=True)
def game_dir() -> Path:
    path = Path(_game_dir)
    try:
        bm.require_install(path)
    except bm.BuildError as err:
        pytest.fail(f"{GAME_ENV} is set but unusable: {err}")
    return path


@pytest.fixture(scope="module")
def result(game_dir: Path) -> bm.BuildResult:
    return bm.build(game_dir, bm.load_layouts())


def _ctx(result: bm.BuildResult, key: str) -> bm.ModuleContext:
    return next(c for c in result.contexts if c.layout.key == key)


def _with_text(ctx: bm.ModuleContext, text: str) -> bm.ModuleContext:
    return replace(ctx, furnished=bm.parse_sub(text))


def _failed(ctx: bm.ModuleContext, check: str) -> list[str]:
    prefix = f"{ctx.layout.key}: {check}: "
    return [e for e in bm.run_checks(ctx) if e.startswith(prefix)]


def _edit_entity(ctx: bm.ModuleContext, entity: bm.Entity, new: str) -> bm.ModuleContext:
    text = ctx.furnished.text
    return _with_text(ctx, text[: entity.start] + new + text[entity.end :])


# Every placement table gets the generic tests, so a new table needs no edit here.
KEYS = [lay.key for lay in bm.load_layouts()]


def test_build_twice_is_identical_and_matches_the_mod_folder(
    game_dir: Path, result: bm.BuildResult
) -> None:
    again = bm.build(game_dir, bm.load_layouts())
    assert again.files == result.files
    for rel, data in result.files.items():
        assert verify_modules.same_content(rel, (bm.MOD_DIR / rel).read_bytes(), data), rel


def test_verifier_passes_on_the_mod_folder(game_dir: Path) -> None:
    assert verify_modules.verify(game_dir, bm.MOD_DIR) == []


def test_verifier_fails_on_a_stale_readme_table(game_dir: Path, tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    text = (bm.REPO_ROOT / "README.md").read_text("utf-8")
    readme.write_text(text.replace(" | 500 | ", " | 501 | ", 1), "utf-8")
    assert verify_modules.verify(game_dir, bm.MOD_DIR, readme) == [
        "README.md module table is stale: run tools/module_table.py"
    ]


def test_verifier_fails_on_an_edited_mod_folder(game_dir: Path, tmp_path: Path) -> None:
    mod = tmp_path / "mod"
    shutil.copytree(bm.MOD_DIR, mod)
    prefabs = mod / bm.PREFAB_OUTPUT
    prefabs.write_text(prefabs.read_text("utf-8").replace('price="', 'price="1'), "utf-8")
    assert verify_modules.main(["--game", str(game_dir), "--mod", str(mod)]) == 1


@pytest.mark.parametrize("key", KEYS)
def test_real_module_passes_every_check(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    assert bm.run_checks(ctx) == []
    assert ctx.furnished.root_tag == ctx.bare.root_tag
    assert ctx.furnished.name


@pytest.mark.parametrize("key", KEYS)
def test_mutant_root_name(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    root = ctx.furnished.root_tag
    renamed = root.replace(f'name="{ctx.furnished.name}"', 'name="Furnished module"', 1)
    assert _failed(_with_text(ctx, ctx.furnished.text.replace(root, renamed, 1)), "root")


@pytest.mark.parametrize("key", KEYS)
def test_mutant_drop_bare_entity(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    assert _failed(_edit_entity(ctx, ctx.furnished.entities[3], ""), "bare_kept")


@pytest.mark.parametrize("key", KEYS)
def test_mutant_without_detachable(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    piece = next((e for e in ctx.added if bm.DETACHABLE in e.attrs.get("Tags", "")), None)
    if piece is None:
        pytest.skip(f"{key} adds no catalogue item")
    tags = piece.attrs["Tags"]
    plain = ",".join(t for t in tags.split(",") if t != bm.DETACHABLE)
    mutant = _edit_entity(ctx, piece, piece.text.replace(f'Tags="{tags}"', f'Tags="{plain}"', 1))
    assert _failed(mutant, "detachable")


@pytest.mark.parametrize("key", KEYS)
def test_mutant_diving_suit(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    piece = ctx.added[0]
    suit = re.sub(r'identifier="[^"]*"', 'identifier="divingsuit"', piece.text, count=1)
    assert _failed(_edit_entity(ctx, piece, suit), "allowed")


@pytest.mark.parametrize("key", KEYS)
def test_mutant_price_off_by_one(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    root = ET.fromstring(ET.tostring(ctx.prefab_root))
    entry = next(e for e in root if e.get("identifier") == ctx.layout.identifier)
    entry.set("price", str(int(entry.get("price", "0")) + 1))
    assert _failed(replace(ctx, prefab_root=root), "prefab")


@pytest.mark.parametrize("key", KEYS)
def test_mutant_duplicate_id(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    piece = ctx.added[-1]
    taken = ctx.added[0].id
    mutant = _edit_entity(ctx, piece, piece.text.replace(f'ID="{piece.id}"', f'ID="{taken}"', 1))
    assert _failed(mutant, "ids")


def test_mutant_piece_on_staircase(result: bm.BuildResult) -> None:
    tried = 0
    for ctx in result.contexts:
        stairs = [b for b in bm.blockers(ctx.furnished, ctx.game) if b.kind == "stairs"]
        floor = [e for e, mount in ctx.specs() if mount == "floor" and e.rect]
        if not stairs or not floor:
            continue
        s, piece = stairs[0].rect, floor[0]
        assert piece.rect is not None
        x = s.x + (s.w - piece.rect.w) // 2
        moved = bm.Rect(x, s.bottom + s.h // 2 + piece.rect.h, piece.rect.w, piece.rect.h)
        text = piece.text.replace(f'rect="{piece.rect.text()}"', f'rect="{moved.text()}"', 1)
        assert any(
            "blocks stairs" in e for e in _failed(_edit_entity(ctx, piece, text), "clearance")
        )
        tried += 1
    assert tried >= 2


def test_basin_planters_are_wired_to_module_power(result: bm.BuildResult) -> None:
    ctx = _ctx(result, "basin02")
    planters = [e for e in ctx.added if e.ident == "hydroponicplanter"]
    assert len(planters) == 3
    assert all(
        re.search(r'<input name="power">\s*<link w="\d+" i="1" />', p.text) for p in planters
    )
    (jb,) = [e for e in ctx.added if "junctionbox" in e.ident]
    for planter in planters:
        link = re.search(r'<input name="power">\s*<link w="(\d+)" i="1" />', planter.text)
        assert link is not None
        assert f'<link w="{link.group(1)}" i="0" />' in jb.text


def test_basin_junction_box_cannot_be_picked_up(result: bm.BuildResult) -> None:
    ctx = _ctx(result, "basin02")
    (jb,) = [e for e in ctx.added if e.ident == "junctionbox"]
    assert jb.attrs["Tags"] == "light,junctionbox"
    assert [p.key for p in ctx.layout.pieces if p.fixed] == ["jb"]
    mutant = _edit_entity(
        ctx,
        jb,
        jb.text.replace('Tags="light,junctionbox"', 'Tags="light,junctionbox,detachable"', 1),
    )
    assert _failed(mutant, "detachable") == [
        f"basin02: detachable: junctionbox {jb.id} is fixed but carries 'detachable'"
    ]


def test_no_added_junction_box_can_be_picked_up(result: bm.BuildResult) -> None:
    boxes = [(c, e) for c in result.contexts for e in c.added if e.ident == "junctionbox"]
    assert {c.layout.key for c, _ in boxes} == {k for k in KEYS if k.startswith(("basin", "farm"))}
    for ctx, jb in boxes:
        assert jb.attrs["Tags"] == "light,junctionbox"
        loose = jb.text.replace('"light,junctionbox"', '"light,junctionbox,detachable"', 1)
        assert any(
            f"junctionbox {jb.id} can be picked up" in e
            for e in _failed(_edit_entity(ctx, jb, loose), "powered")
        )


def test_basin_locker_is_empty(result: bm.BuildResult) -> None:
    ctx = _ctx(result, "basin02")
    (locker,) = [e for e in ctx.added if e.ident in bm.EMPTY_LOCKERS]
    assert 'contained=""' in locker.text
    assert 'AutoFill="False"' in locker.text


@pytest.mark.parametrize("key", KEYS)
def test_no_added_container_spawns_loot(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    for e in ctx.added:
        assert 'AutoFill="True"' not in e.text
        tags = {t.strip().lower() for t in e.attrs.get("Tags", "").split(",")}
        assert bm.LOOT_TAG not in tags
        if "<ItemContainer " in e.text:
            assert not tags & ctx.game.loot_tags(e.ident), e.ident


@pytest.mark.parametrize("key", KEYS)
def test_real_module_is_named_after_its_bare_module(result: bm.BuildResult, key: str) -> None:
    ctx = _ctx(result, key)
    assert ctx.layout.display_name.startswith("Furnished ")
    assert ctx.layout.display_name == bm.expected_display_name(ctx.layout.bare_prefab, ctx.game)


def test_game_reads_container_tags_and_module_names(result: bm.BuildResult) -> None:
    game = result.contexts[0].game
    assert {"outpostsupplycab", "medcab", "crewcab", "outpoststoragecab"} <= game.container_tags
    assert game.module_names["crewmodule03"] == "Crew Module"
    assert game.module_names["farmingmodule02"] == "Farming Module"
    assert game.module_names["nightclubmodule"] == "Nightclub Module"


def test_mutant_locker_with_contents(result: bm.BuildResult) -> None:
    ctx = _ctx(result, "basin02")
    (locker,) = [e for e in ctx.added if e.ident in bm.EMPTY_LOCKERS]
    full = locker.text.replace('contained=""', f'contained="{ctx.added[0].id}"', 1)
    assert any("has contents" in e for e in _failed(_edit_entity(ctx, locker, full), "allowed"))


def test_filelist_registers_no_module(result: bm.BuildResult) -> None:
    text = (bm.MOD_DIR / bm.FILELIST).read_text("utf-8")
    game = result.contexts[0].game
    assert bm.check_filelist(text, [c.layout for c in result.contexts], game.game_version) == []
    assert "<OutpostModule " not in text


def test_basin_keeps_box_5_power_pins_free(result: bm.BuildResult) -> None:
    ctx = _ctx(result, "basin02")
    assert [e.id for e in bm._door_linked(ctx.bare)] == [5]
    bare_box, box = ctx.bare.by_id()[5], ctx.furnished.by_id()[5]
    assert box.text.count("<link ") == bare_box.text.count("<link ") == 2
    (jb,) = [e for e in ctx.added if e.ident == "junctionbox"]
    assert jb.text.count("<link ") == 5
    assert '<link w="184" i="1" />' in jb.text


def test_mutant_planter_wire_on_box_5(result: bm.BuildResult) -> None:
    ctx = _ctx(result, "basin02")
    box = ctx.furnished.by_id()[5]
    wire = next(e.id for e, m in ctx.specs() if m == "wire")
    extra = box.text.replace(
        '<output name="power">', f'<output name="power">\r\n        <link w="{wire}" i="0" />', 1
    )
    assert _failed(_edit_entity(ctx, box, extra), "hallway_pins")


def test_mutant_piece_on_reserved_floor(result: bm.BuildResult) -> None:
    ctx = _ctx(result, "basin02")
    (area,) = ctx.layout.reserved
    piece = next(e for e, m in ctx.specs() if m == "floor" and e.rect)
    assert piece.rect is not None
    moved = bm.Rect(area.rect.x + 20, area.rect.bottom + piece.rect.h, piece.rect.w, piece.rect.h)
    text = piece.text.replace(f'rect="{piece.rect.text()}"', f'rect="{moved.text()}"', 1)
    failures = _failed(_edit_entity(ctx, piece, text), "clearance")
    assert any("overlaps the reserved farmer's workstation" in e for e in failures)


def test_crew_upper_right_room_is_a_leisure_hull(result: bm.BuildResult) -> None:
    ctx = _ctx(result, "crew03")
    assert bm.furnished_hulls(ctx.furnished, ctx.game, ["chair", "chair", "table"]) == [76]
    assert bm.furnished_hulls(ctx.bare, ctx.game, ["chair", "chair", "table"]) == []


def test_nightclub_and_bathhouse_rooms_count(result: bm.BuildResult) -> None:
    club = _ctx(result, "nightclub")
    # The bare speakers are saved with empty Tags: only their prefab tags make them count.
    need = ["musicgenerator", "nightclubitem", "nightclubitem", "nightclubitem"]
    assert bm.furnished_hulls(club.furnished, club.game, need) == [53]
    bath = _ctx(result, "bathhouse")
    need = ["sauna", "bathhouseitem", "bathhouseitem"]
    assert bm.furnished_hulls(bath.furnished, bath.game, need) == [346]
    assert bm.furnished_hulls(bath.bare, bath.game, need) == []
