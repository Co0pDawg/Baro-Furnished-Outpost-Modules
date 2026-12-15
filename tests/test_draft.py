"""The draft tool on the made-up module: what it keeps, what it leaves out and why."""

from __future__ import annotations

import gzip
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import build_modules as bm
import draft_layout as dl
import pytest
import world

CRLF = "\r\n"

SOURCE = world._sub(
    "Twin",
    [
        '<Item identifier="op_cafeteriachair" ID="20" rect="40,76,40,60" Tags="" />',
        '<Item identifier="op_cafeteriaposter1" ID="21" rect="200,150,40,50" Tags="" />',
        '<Item identifier="op_cafeteriaposter1" ID="22" rect="620,190,40,50" Tags="" />',
        '<Item identifier="divingsuit" ID="23" rect="0,60,40,60" Tags="diving" />',
        CRLF.join(
            [
                '<Item identifier="suppliescabinet" ID="24" rect="600,180,60,80"'
                ' Tags="container,outpostsupplycab">',
                '    <ItemContainer AutoFill="True" contained="25,26" />',
                "  </Item>",
            ]
        ),
        '<Item identifier="fertilizer" ID="25" rect="610,170,10,10" Tags="smallitem" />',
        '<Item identifier="op_cafeteriachair" ID="26" rect="610,170,40,60" Tags="" />',
        '<Item identifier="op_cafeteriachair" ID="27" rect="740,76,40,60" Tags="" />',
        '<Item identifier="op_cafeteriachair" ID="28" rect="200,120,40,60" Tags="" />',
        CRLF.join(
            [
                '<Item identifier="junctionbox" ID="29" rect="250,100,32,40" Tags="junctionbox">',
                '    <ConnectionPanel Locked="False">',
                '      <output name="power">',
                '        <link w="6" i="0" />',
                "      </output>",
                "    </ConnectionPanel>",
                "  </Item>",
            ]
        ),
        '<Item identifier="op_gardenplanter" ID="30" rect="560,56,40,40" Tags=""'
        ' Layer="Coalition" />',
        '<Structure identifier="opdeco_desk" ID="31" rect="150,60,40,44" />',
        '<Item identifier="farmerworkstation" ID="32" rect="560,116,100,100" Tags="" />',
        '<Item identifier="op_gardenposter1" ID="33" rect="780,150,60,50" Tags="" />',
        # the bare module's floor, at the same place: not a piece to add
        '<Structure identifier="floorwall" ID="34" rect="0,16,800,16" />',
    ],
)

HEADER = {
    "key": "test",
    "display_name": "Furnished Test Module",
    "description": "A test module.",
    "summary": "test furniture",
    "bare_file": "bare.sub",
    "bare_prefab": "testmodule",
    "output": "Furnished_Test.sub",
}


def _game() -> bm.GameData:
    data = world.game()
    catalog = dict(data.catalog)
    catalog["farmerworkstation"] = bm.CatalogEntry("farmerworkstation", 300, (), True)
    items = dict(data.items)
    items["op_gardenposter1"] = world._item("op_gardenposter1")
    return replace(
        data,
        catalog=catalog,
        items=items,
        solid_structures=data.solid_structures | {"opdeco_desk"},
    )


def _draft() -> dl.Draft:
    return dl.draft(world.BARE, SOURCE, _game(), HEADER, "src.sub")


def test_draft_keeps_allowed_pieces_with_a_guessed_mount() -> None:
    kept = {k.source_id: k for k in _draft().kept}
    assert sorted(kept) == [20, 21, 24, 30]
    assert [kept[i].mount for i in (20, 21, 24, 30)] == ["floor", "wall", "wall", "floor"]
    assert kept[24].empty and not kept[20].empty
    assert kept[30].drop_layer and not kept[21].drop_layer


def test_draft_says_why_each_piece_is_left_out() -> None:
    reasons = {x.source_id: x.reason for x in _draft().left_out}
    assert reasons == {
        22: "same poster twice in one room",
        23: "not allowed",
        25: "not allowed",
        26: "inside item 24",
        27: "blocks door 3",
        28: "off the floor",
        29: "wired",
        31: "physics body",
        32: "not allowed",
        33: "outside the module bounds",
    }


def test_draft_lists_catalogue_workstations() -> None:
    (ws,) = _draft().workstations
    assert (ws.ident, ws.source_id, ws.rect) == (
        "farmerworkstation",
        32,
        bm.Rect(560, 116, 100, 100),
    )


def test_draft_table_builds_and_passes_every_check() -> None:
    text = _draft().toml()
    lay = bm.parse_layout(tomllib.loads(text), "draft.toml")
    game = _game()
    module = bm.furnish(lay, world.BARE, {"src": SOURCE}, game)
    ctx = bm.ModuleContext(
        lay,
        bm.parse_sub(world.BARE),
        bm.parse_sub(module.text),
        game,
        ET.fromstring(bm.prefab_xml([module], game)),
        ET.fromstring(bm.text_xml([lay])),
    )
    assert bm.run_checks(ctx) == []
    assert '{ source = "src", id = 24, dx = 0, dy = 0, mount = "wall", empty = true },' in text
    assert "# op_cafeteriachair" in text
    assert '#   farmerworkstation 32: reserved rect "560,116,100,100"' in text
    assert "#   op_cafeteriachair 27: blocks door 3" in text


def test_draft_moves_pieces_by_dx_and_dy() -> None:
    moved = dl.draft(world.BARE, SOURCE, _game(), HEADER, "src.sub", dx=-60, dy=0)
    data = moved.data()
    pieces = data["pieces"]
    assert isinstance(pieces, list)
    assert all(p["dx"] == -60 and p["dy"] == 0 for p in pieces)
    # moved 60 to the left, the chair in the doorway clears door 3 and chair 20 leaves
    assert 27 in [k.source_id for k in moved.kept]
    assert {x.source_id: x.reason for x in moved.left_out}[20] == "outside the module bounds"


def test_header_names_the_module_as_the_check_expects() -> None:
    header = dl.header_for(_game(), "test", "TestModule", "x/EmptyTest_01.sub", "y/Twin.sub")
    assert header["display_name"] == "Furnished Test Module"
    assert header["output"] == "Furnished_Test_01.sub"
    assert header["bare_prefab"] == "testmodule"


def test_main_writes_the_draft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "bare.sub").write_bytes(gzip.compress(world.BARE.encode("utf-8")))
    (tmp_path / "src.sub").write_bytes(gzip.compress(SOURCE.encode("utf-8")))
    monkeypatch.setattr(bm, "load_game", lambda _: _game())
    out = tmp_path / "drafts" / "test.toml"
    args = ["--game", str(tmp_path), "--bare", "bare.sub", "--source", "src.sub"]
    args += ["--key", "test", "--prefab", "testmodule", "--out", str(out)]
    assert dl.main(args) == 0
    data = tomllib.loads(out.read_text(encoding="utf-8"))
    assert data["output"] == "Furnished_bare.sub"
    assert [p["id"] for p in data["pieces"]] == [20, 21, 24, 30]
    out.write_text("tuned by hand", encoding="utf-8")
    assert dl.main(args) == 1
    assert out.read_text(encoding="utf-8") == "tuned by hand"
    assert dl.main([*args, "--force"]) == 0
    assert out.read_text(encoding="utf-8") != "tuned by hand"


def test_main_refuses_a_path_outside_the_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bm, "load_game", lambda _: _game())
    outside = tmp_path.parent / "elsewhere.sub"
    args = ["--game", str(tmp_path), "--bare", str(outside), "--source", "src.sub"]
    args += ["--key", "t", "--prefab", "testmodule", "--out", str(tmp_path / "t.toml")]
    assert dl.main(args) == 1


def test_draft_keeps_one_layer_of_alternatives() -> None:
    separatists = [
        f'<Item identifier="op_cafeteriachair" ID="{i}" rect="{x},76,40,60" Tags=""'
        ' Layer="Separatists" />'
        for i, x in ((40, 100), (41, 150))
    ]
    source = SOURCE.replace("</Submarine>", "  " + "\r\n  ".join(separatists) + "\r\n</Submarine>")
    result = dl.draft(world.BARE, source, _game(), HEADER, "src.sub")
    kept = {k.source_id: k for k in result.kept}
    # two Separatists chairs outnumber the one Coalition planter
    assert 40 in kept and 41 in kept and kept[40].drop_layer
    assert {x.source_id: x.reason for x in result.left_out}[30] == "other layer Coalition"


def test_draft_leaves_out_event_layers() -> None:
    source = SOURCE.replace('Layer="Coalition"', 'Layer="portaldevice"')
    result = dl.draft(world.BARE, source, _game(), HEADER, "src.sub")
    assert {x.source_id: x.reason for x in result.left_out}[30] == "event layer portaldevice"
