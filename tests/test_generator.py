"""The generator on the made-up module: what it adds, what it keeps, what it refuses."""

from __future__ import annotations

import gzip
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import build_modules as bm
import pytest
import verify_modules
import world

CRLF = "\r\n"


def _write_game(folder: Path) -> None:
    (folder / "bare.sub").write_bytes(gzip.compress(world.BARE.encode("utf-8")))
    (folder / "src.sub").write_bytes(gzip.compress(world.SOURCE.encode("utf-8")))


def test_build_is_byte_identical_twice(tmp_path: Path) -> None:
    _write_game(tmp_path)
    first = bm.build(tmp_path, [world.layout()], world.game())
    second = bm.build(tmp_path, [world.layout()], world.game())
    assert first.files == second.files
    assert sorted(p.as_posix() for p in first.files) == [
        "Map/FurnishedModulePrefabs.xml",
        "Map/Furnished_Test.sub",
        "Texts/English.xml",
    ]


def test_compressed_sub_has_no_timestamp() -> None:
    data = bm.compress_sub("<Submarine />")
    assert data[4:8] == b"\0\0\0\0"
    assert gzip.decompress(data) == b"<Submarine />"


def test_bare_text_is_kept_and_furniture_appended() -> None:
    text = world.build().text
    bare = world.BARE
    box_start = bare.index('  <Item identifier="junctionbox"')
    assert text.startswith(bare[:box_start])
    after_box = bare.index('  <Item identifier="redwire"')
    last = bare.rindex("</Item>") + len("</Item>")
    assert bare[after_box:last] in text
    assert text.endswith("\r\n</Submarine>")
    assert "\n" not in text.replace("\r\n", "")


def test_ids_follow_the_bare_maximum_pieces_then_wires() -> None:
    module = world.build()
    assert [(a.key, a.entity_id, a.is_wire) for a in module.added] == [
        ("chair", 8, False),
        ("locker", 9, False),
        ("poster", 10, False),
        ("hydro", 11, False),
        ("w1", 12, True),
    ]


def test_wire_links_both_ends_and_takes_the_route() -> None:
    doc = bm.parse_sub(world.build().text)
    by_id = doc.by_id()
    assert '<link w="12" i="0" />' in by_id[5].text
    assert '<link w="12" i="1" />' in by_id[11].text
    assert 'nodes="116;160;116;100;200;100;200;60"' in by_id[12].text


def test_pieces_are_placed_from_the_table() -> None:
    by_id = bm.parse_sub(world.build().text).by_id()
    assert by_id[8].rect == bm.Rect(40, 76, 40, 60)
    assert by_id[9].rect == bm.Rect(600, 180, 60, 80)


def test_catalogue_items_get_detachable_once() -> None:
    by_id = bm.parse_sub(world.build().text).by_id()
    assert by_id[8].attrs["Tags"] == "detachable"
    assert by_id[11].attrs["Tags"] == "planter,detachable"
    assert by_id[10].attrs["Tags"] == ""


def test_locker_is_built_empty_and_never_fills_itself() -> None:
    locker = bm.parse_sub(world.build().text).by_id()[9]
    assert 'contained=""' in locker.text
    assert 'AutoFill="False"' in locker.text


def test_contents_not_in_the_table_are_refused() -> None:
    def full_locker(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        del pieces[1]["empty"]

    with pytest.raises(bm.BuildError, match="contains item 12 not in the table"):
        world.build(world.layout(full_locker))


# Source cabinets with no contents: 16 can switch AutoFill off, 17 has no AutoFill.
EMPTY_CABINETS = CRLF.join(
    [
        '  <Item identifier="suppliescabinet" ID="16" rect="0,80,60,80" Tags="container">',
        '    <ItemContainer AutoFill="True" contained="" />',
        "  </Item>",
        '  <Item identifier="suppliescabinet" ID="17" rect="0,80,60,80" Tags="container">',
        '    <ItemContainer contained="" />',
        "  </Item>",
        "</Submarine>",
    ]
)


@pytest.mark.parametrize(
    ("cabinet", "empty", "message"),
    [
        (16, False, r"storage must be built empty \(empty = true\)"),
        (17, True, "storage has no AutoFill attribute to switch off"),
    ],
)
def test_storage_guards(cabinet: int, empty: bool, message: str) -> None:
    def locker(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces[1].update({"id": cabinet, "empty": empty})

    source = world.SOURCE.replace("</Submarine>", EMPTY_CABINETS)
    with pytest.raises(bm.BuildError, match=message):
        bm.furnish(world.layout(locker), world.BARE, {"src": source}, world.game())


def test_layered_piece_needs_drop_layer() -> None:
    def add_planter(drop: bool) -> bm.Layout:
        def change(data: dict[str, object]) -> None:
            pieces = data["pieces"]
            assert isinstance(pieces, list)
            piece = {"key": "gp", "source": "src", "id": 15, "mount": "floor"}
            pieces.append({**piece, "x": 600, "bottom": 16, "drop_layer": drop})

        return world.layout(change)

    with pytest.raises(bm.BuildError, match="set drop_layer"):
        world.build(add_planter(False))
    planter = bm.parse_sub(world.build(add_planter(True)).text).by_id()[12]
    assert "Layer" not in planter.attrs


def _planter_layout(data: dict[str, object]) -> None:
    pieces = data["pieces"]
    assert isinstance(pieces, list)
    piece = {"key": "gp", "source": "src", "id": 15, "mount": "floor", "drop_layer": True}
    pieces.append({**piece, "x": 600, "bottom": 16})


def test_piece_on_an_event_layer_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(world, "SOURCE", world.SOURCE.replace('"Coalition"', '"portaldevice"'))
    with pytest.raises(bm.BuildError, match="event layer portaldevice"):
        world.build(world.layout(_planter_layout))


def test_tags_the_prefab_lacks_are_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    old = 'ID="15" rect="0,40,40,40" Tags=""'
    assert world.SOURCE.count(old) == 1
    new = old.replace('Tags=""', 'Tags="light,portaldevice"')
    monkeypatch.setattr(world, "SOURCE", world.SOURCE.replace(old, new))
    planter = bm.parse_sub(world.build(world.layout(_planter_layout)).text).by_id()[12]
    assert planter.attrs["Tags"] == "light,detachable"


def test_wire_to_unlisted_bare_entity_is_refused() -> None:
    def no_exceptions(data: dict[str, object]) -> None:
        data["exceptions"] = []

    with pytest.raises(bm.BuildError, match="not listed under exceptions"):
        world.build(world.layout(no_exceptions))


def test_unused_exception_is_refused() -> None:
    def extra(data: dict[str, object]) -> None:
        data["exceptions"] = [{"id": 5, "reason": "a"}, {"id": 7, "reason": "b"}]

    with pytest.raises(bm.BuildError, match=r"exceptions \[7\] are never changed"):
        world.build(world.layout(extra))


def _onto_stairs(data: dict[str, object]) -> None:
    pieces = data["pieces"]
    assert isinstance(pieces, list)
    pieces[0].update({"x": 440, "bottom": 64})


def _run_main(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lay: bm.Layout) -> tuple[int, Path]:
    game_dir, out = tmp_path / "game", tmp_path / "out"
    game_dir.mkdir()
    out.mkdir()
    _write_game(game_dir)
    monkeypatch.setattr(bm, "load_layouts", lambda: [lay])
    monkeypatch.setattr(bm, "load_game", lambda _: world.game())
    return bm.main(["--game", str(game_dir), "--out", str(out)]), out


def test_main_with_a_failing_check_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, out = _run_main(tmp_path, monkeypatch, world.layout(_onto_stairs))
    assert code == 1
    assert list(out.iterdir()) == []


def test_main_writes_the_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    code, out = _run_main(tmp_path, monkeypatch, world.layout())
    assert code == 0
    assert sorted(p.relative_to(out).as_posix() for p in out.rglob("*.*")) == [
        "Map/FurnishedModulePrefabs.xml",
        "Map/Furnished_Test.sub",
        "Texts/English.xml",
    ]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"mount": "ceiling"}, "mount must be floor or wall"),
        ({"template": "hydroponicplanter"}, "exactly one of source or template"),
        ({"dx": 1, "dy": 1}, "either dx and dy, or x and bottom"),
        ({"id": "10"}, "'id' must be an integer"),
    ],
)
def test_bad_piece_is_refused(change: dict[str, object], message: str) -> None:
    def edit(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces[0].update(change)

    with pytest.raises(bm.BuildError, match=message):
        world.layout(edit)


def test_price_is_bare_plus_catalogue_items() -> None:
    module = world.build()
    assert module.price == world.PRICE
    assert module.price_lines == (
        ("hydroponicplanter", 1, 432),
        ("op_cafeteriachair", 1, 66),
        ("suppliescabinet", 1, 66),
    )


def test_prefab_entry_copies_the_bare_entry() -> None:
    root = ET.fromstring(bm.prefab_xml([world.build()], world.game()))
    (entry,) = list(root)
    assert entry.attrib == {
        "identifier": "furnished_testmodule",
        "name": "furnishedoutpostmodules.test.name",
        "description": "furnishedoutpostmodules.test.description",
        "category": "farming",
        "timestepstobuild": "2",
        "modulefile": "%ModDir%/Map/Furnished_Test.sub",
        "price": str(world.PRICE),
    }
    assert [(c.tag, c.attrib) for c in entry] == [
        ("ResourceCost", {"item": "steel", "amount": "2"})
    ]


def test_sub_files_compare_decompressed() -> None:
    rel = Path("Map") / "x.sub"
    built = bm.compress_sub("<Submarine />")
    other_zlib = gzip.compress(b"<Submarine />", compresslevel=1, mtime=0)
    assert other_zlib != built
    assert verify_modules.same_content(rel, other_zlib, built)
    assert not verify_modules.same_content(rel, bm.compress_sub("<Submarine/>"), built)
    assert not verify_modules.same_content(rel, b"not gzip", built)
    bad_crc = built[:-8] + bytes([built[-8] ^ 0xFF]) + built[-7:]
    assert not verify_modules.same_content(rel, bad_crc, built)
    bad_block = built[:10] + b"\xff" + built[11:]  # invalid deflate block type
    assert not verify_modules.same_content(rel, bad_block, built)
    assert not verify_modules.same_content(Path("a.xml"), other_zlib, built)


def test_texts_name_the_module() -> None:
    root = ET.fromstring(bm.text_xml([world.layout()]))
    assert {c.tag: c.text for c in root} == {
        "furnishedoutpostmodules.test.name": "Furnished Test Module",
        "furnishedoutpostmodules.test.description": "A test module.",
    }


def test_catalogue_with_conflicting_duplicates_is_refused() -> None:
    root = ET.fromstring(
        '<c><CatalogItem identifier="a" cost="1" /><CatalogItem identifier="a" cost="2" /></c>'
    )
    with pytest.raises(bm.BuildError, match="lists a twice"):
        bm.load_catalog(root)


def test_stair_walk_band() -> None:
    stair = bm.Rect(400, 144, 128, 128)
    assert bm.stair_blocked(stair, "right", bm.Rect(440, 124, 40, 60))
    assert not bm.stair_blocked(stair, "right", bm.Rect(440, 400, 40, 60))
    assert not bm.stair_blocked(stair, "right", bm.Rect(200, 76, 40, 60))


def test_reroute_moves_one_wire_end_and_keeps_the_other() -> None:
    text = world.build(world.power_layout(), bare=world.POWER_BARE).text
    by_id = bm.parse_sub(text).by_id()
    assert '<link w="6"' not in by_id[5].text
    assert '<link w="14" i="0" />' in by_id[5].text
    assert '<link w="6" i="1" />' in by_id[13].text
    assert '<link w="6" i="0" />' in by_id[8].text
    assert 'nodes="735;40;480;40;480;150"' in by_id[6].text


def test_reroute_needs_its_wire_under_exceptions() -> None:
    def no_wire_exception(data: dict[str, object]) -> None:
        data["exceptions"] = [{"id": 5, "reason": "a"}]

    with pytest.raises(bm.BuildError, match="6 is not listed under exceptions"):
        world.build(world.power_layout(no_wire_exception), bare=world.POWER_BARE)


def test_reroute_must_end_at_a_piece() -> None:
    def to_entity(data: dict[str, object]) -> None:
        reroutes = data["reroutes"]
        assert isinstance(reroutes, list)
        reroutes[0]["to"] = {"entity": 7, "connection": "power"}

    with pytest.raises(bm.BuildError, match="from a bare entity to a piece"):
        world.power_layout(to_entity)


def test_resource_named_by_tag_costs_the_cheapest_tagged_item() -> None:
    data = world.game()
    assert data.base_price("wire") == 10
    with pytest.raises(bm.BuildError, match="no base price for nothing"):
        data.base_price("nothing")


def test_leisure_hull_needs_two_chairs_and_a_table() -> None:
    data = world.game()
    doc = bm.parse_sub(world.build().text)
    assert bm.furnished_hulls(doc, data, ["chair", "chair", "table"]) == []
    chairs = world.build().text.replace(
        '<Item identifier="op_cafeteriaposter1" ID="10" rect="200,170,40,50" Tags="" />',
        '<Item identifier="op_cafeteriaposter1" ID="10" rect="200,170,40,50" Tags="chair" />\r\n'
        '  <Item identifier="op_cafeteriaposter1" ID="20" rect="200,170,40,50" Tags="table" />',
    )
    doc = bm.parse_sub(chairs.replace('Tags="detachable" />', 'Tags="chair,detachable" />'))
    assert bm.furnished_hulls(doc, data, ["chair", "chair", "table"]) == [1]


def test_fixed_piece_gets_no_detachable_and_keeps_its_price() -> None:
    def fixed_chair(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces[0]["fixed"] = True

    source = world.SOURCE.replace(
        'identifier="op_cafeteriachair" ID="10" rect="0,60,40,60" Tags=""',
        'identifier="op_cafeteriachair" ID="10" rect="0,60,40,60" Tags="light,Detachable"',
    )
    fixed = bm.furnish(world.layout(fixed_chair), world.BARE, {"src": source}, world.game())
    assert bm.parse_sub(fixed.text).by_id()[8].attrs["Tags"] == "light"
    assert fixed.price == world.PRICE
    loose = bm.furnish(world.layout(), world.BARE, {"src": source}, world.game())
    assert bm.parse_sub(loose.text).by_id()[8].attrs["Tags"] == "light,Detachable"


def test_loot_tag_in_other_case_is_stripped() -> None:
    source = world.SOURCE.replace("outpostsupplycab", "OutpostSupplyCab")
    built = bm.furnish(world.layout(), world.BARE, {"src": source}, world.game())
    assert bm.parse_sub(built.text).by_id()[9].attrs["Tags"] == "container,detachable"


def test_piece_moved_by_dx_and_dy() -> None:
    def shifted_chair(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces[0] = {
            "key": "chair",
            "source": "src",
            "id": 10,
            "mount": "floor",
            "dx": 30,
            "dy": 16,
        }

    chair = bm.parse_sub(world.build(world.layout(shifted_chair)).text).by_id()[8]
    assert chair.rect == bm.Rect(30, 76, 40, 60)


def test_bare_prefab_without_a_price_is_refused() -> None:
    data = world.game()
    no_price = ET.fromstring(world.BARE_PREFAB.replace(' price="500"', ""))
    with pytest.raises(bm.BuildError, match="bare prefab testmodule has no price"):
        world.build(data=replace(data, module_prefabs={"testmodule": no_price}))


def _add_source(item: str) -> dict[str, str]:
    return {"src": world.SOURCE.replace("</Submarine>", f"  {item}{CRLF}</Submarine>")}


@pytest.mark.parametrize(
    ("item", "message"),
    [
        (
            '<Item identifier="op_cafeteriachair" ID="18" rect="0,60,40,60" Tags="" linked="3" />',
            "test piece chair: copied pieces must not carry links or wires",
        ),
        (
            '<Item identifier="op_cafeteriachair" ID="18" rect="0,60,40,60" Tags="">'
            '<ConnectionPanel><output name="power"><link w="6" i="0" /></output>'
            "</ConnectionPanel></Item>",
            "test piece chair: copied pieces must not carry links or wires",
        ),
        (
            '<Item identifier="op_cafeteriachair" ID="18" rect="0,60,40,60" />',
            "test piece chair: item has no Tags attribute",
        ),
    ],
)
def test_bad_source_item_is_refused(item: str, message: str) -> None:
    def from_18(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces[0]["id"] = 18

    with pytest.raises(bm.BuildError, match=message):
        bm.furnish(world.layout(from_18), world.BARE, _add_source(item), world.game())


def test_piece_that_is_not_well_formed_xml_is_refused() -> None:
    def bad_poster(data: dict[str, object]) -> None:
        templates, pieces = data["templates"], data["pieces"]
        assert isinstance(templates, dict) and isinstance(pieces, list)
        templates["bad"] = (
            '<Item identifier="op_cafeteriaposter1" ID="0" rect="0,50,40,50" Tags="" Tags="" />'
        )
        pieces.append({"key": "bad", "template": "bad", "mount": "wall", "x": 450, "bottom": 140})

    with pytest.raises(bm.BuildError, match="test: piece bad is not well-formed XML"):
        world.build(world.layout(bad_poster))


def _wire(change: dict[str, object]) -> bm.Layout:
    def edit(data: dict[str, object]) -> None:
        wires = data["wires"]
        assert isinstance(wires, list)
        wires[0].update(change)

    return world.layout(edit)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (
            {"to": {"piece": "chair", "connection": "power"}},
            "test: wire w1 at piece chair: connection power not found",
        ),
        ({"template": 5}, "test: wire template 5 is not a bare wire"),
        ({"to": {"piece": "nope", "connection": "power"}}, "wire w1 names unknown piece nope"),
    ],
)
def test_bad_wire_is_refused(change: dict[str, object], message: str) -> None:
    with pytest.raises(bm.BuildError, match=message):
        world.build(_wire(change))


def test_wire_from_a_missing_bare_entity_is_refused() -> None:
    def from_77(data: dict[str, object]) -> None:
        wires = data["wires"]
        assert isinstance(wires, list)
        wires[0]["from"] = {"entity": 77, "connection": "power"}
        data["exceptions"] = [{"id": 77, "reason": "x"}]

    with pytest.raises(bm.BuildError, match="test: no bare entity 77"):
        world.build(world.layout(from_77))


def test_link_on_a_connection_not_closed_on_its_own_line_is_refused() -> None:
    box = world.BARE[world.BARE.index('<Item identifier="junctionbox"') :]
    box = box[: box.index("</Item>") + len("</Item>")]
    bare = world.BARE.replace(box, box.replace(CRLF, "\n"))
    with pytest.raises(
        bm.BuildError,
        match="test: wire w1 at bare entity 5: connection power is not closed on its own line",
    ):
        world.build(bare=bare)


@pytest.mark.parametrize(
    ("bare", "change", "message"),
    [
        (
            world.POWER_BARE,
            {"from": {"entity": 5, "connection": "signal"}},
            "reroute of wire 6 at bare entity 5: connection signal has no links",
        ),
        (
            world.POWER_BARE.replace('<link w="6" i="1" />', '<link w="66" i="1" />'),
            {},
            "reroute of wire 6 at bare entity 5: connection power has no link to wire 6",
        ),
        (
            world.POWER_BARE,
            {"to": {"piece": "nope", "connection": "power"}},
            "reroute of wire 6: unknown piece nope",
        ),
        (
            world.POWER_BARE,
            {"wire": 7},
            "reroute of wire 7: no such bare wire and entity",
        ),
    ],
)
def test_bad_reroute_is_refused(bare: str, change: dict[str, object], message: str) -> None:
    def edit(data: dict[str, object]) -> None:
        reroutes, exceptions = data["reroutes"], data["exceptions"]
        assert isinstance(reroutes, list) and isinstance(exceptions, list)
        reroutes[0].update(change)
        exceptions.append({"id": 7, "reason": "x"})

    with pytest.raises(bm.BuildError, match=message):
        world.build(world.power_layout(edit), bare=bare)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d.update(colour="red"), r"test.toml: unknown keys \['colour'\]"),
        (lambda d: d["pieces"][0].update(depth="0.5"), r"piece 0: unknown keys \['depth'\]"),
        (lambda d: d["pieces"][1].update(empty="false"), "'empty' must be true or false"),
        (lambda d: d["pieces"][0].update(drop_layer=1), "'drop_layer' must be true or false"),
        (lambda d: d["pieces"][0].update(fixed="yes"), "'fixed' must be true or false"),
        (lambda d: d["pieces"][1].update(key="chair"), r"duplicate piece keys \['chair'\]"),
        (lambda d: d["wires"][0].update(colour="red"), r"wire 0: unknown keys \['colour'\]"),
        (lambda d: d["wires"][0]["to"].update(pin=1), r"wire 0 end: unknown keys \['pin'\]"),
        (lambda d: d["wires"][0].update(to={"connection": "power"}), "names an entity or a piece"),
        (
            lambda d: d["wires"][0].update(to={"entity": 5, "piece": "hydro", "connection": "x"}),
            "names an entity or a piece",
        ),
        (lambda d: d["wires"][0].update(to="hydro"), "wire ends must be tables"),
        (lambda d: d["wires"][0].update(nodes=[[1, 2, 3]]), r"wire 0: node 0 must be \[x, y\]"),
        (lambda d: d["wires"][0].update(nodes=[["a", 2]]), r"wire 0: node 0 must be \[x, y\]"),
        (lambda d: d["exceptions"][0].update(why="x"), r"exception 0: unknown keys \['why'\]"),
        (lambda d: d["reserved"][0].update(size=1), r"reserved 0: unknown keys \['size'\]"),
        (
            lambda d: d["reserved"][0].update(ignore=[{"id": 1, "reason": "x", "why": "y"}]),
            r"reserved 0 ignore: unknown keys \['why'\]",
        ),
    ],
)
def test_bad_table_is_refused(change: Callable[[Any], None], message: str) -> None:
    with pytest.raises(bm.BuildError, match=message):
        world.layout(change)


def test_reroute_with_an_unknown_key_is_refused() -> None:
    def edit(data: dict[str, object]) -> None:
        reroutes = data["reroutes"]
        assert isinstance(reroutes, list)
        reroutes[0]["colour"] = "red"

    with pytest.raises(bm.BuildError, match=r"reroute 0: unknown keys \['colour'\]"):
        world.power_layout(edit)


def _hatch_doc() -> bm.SubDoc:
    return bm.parse_sub(
        CRLF.join(
            [
                '<Submarine name="H">',
                '  <Item identifier="hatch" ID="1" rect="100,100,100,20" Tags="">',
                "    <Door />",
                "  </Item>",
                '  <Item identifier="door" ID="2" rect="300,100,20,100" Tags="">',
                "    <Door />",
                "  </Item>",
                "</Submarine>",
            ]
        )
    )


def test_wide_door_is_a_hatch() -> None:
    assert bm.blockers(_hatch_doc(), world.game()) == [
        bm.Blocker("hatch", 1, bm.Rect(100, 100, 100, 20)),
        bm.Blocker("door", 2, bm.Rect(300, 100, 20, 100)),
    ]


@pytest.mark.parametrize(
    ("piece", "solid", "blocked"),
    [
        (bm.Rect(120, 110, 40, 20), False, True),  # on the hatch, even hung on a wall
        (bm.Rect(120, 160, 40, 40), True, True),  # standing in the walking column above it
        (bm.Rect(120, 160, 40, 40), False, False),  # a wall piece may hang there
        (bm.Rect(220, 160, 40, 40), True, False),  # beside the hatch
        (bm.Rect(120, 400, 40, 40), True, False),  # above the walking column
    ],
)
def test_hatch_blocking(piece: bm.Rect, solid: bool, blocked: bool) -> None:
    (hatch, _) = bm.blockers(_hatch_doc(), world.game())
    assert bm.blocked_by(hatch, piece, solid) is blocked


def _install(root: Path) -> Path:
    """Write a tiny Barotrauma install with Home & Harbor under ``root``."""
    files = {
        "Content/ContentPackages/Vanilla.xml": (
            '<contentpackage name="Vanilla" gameversion="9.9">'
            '<Item file="Content/Items/items.xml" /><Item file="Content/Items/ladder.xml" />'
            '<Structure file="Content/Map/structures.xml" />'
            '<ContainerTag file="Content/Tags.xml" /><Text file="Content/English.xml" />'
            "</contentpackage>"
        ),
        "Content/Items/items.xml": (
            '<Items><Item identifier="JunctionBox" tags="junctionbox,light">'
            '<Price baseprice="100" /><ConnectionPanel><output name="power" />'
            '<input name="signal_in" maxwires="1" /></ConnectionPanel></Item>'
            '<Item identifier="smalljunctionbox" variantof="junctionbox" />'
            '<Item identifier="cabinet" tags="container"><Price baseprice="50" />'
            '<ItemContainer><Containable items="smallitem, seed" /></ItemContainer></Item>'
            '<Override><Item identifier="steel" tags="ore"><Price baseprice="16" /></Item>'
            "</Override></Items>"
        ),
        "Content/Items/ladder.xml": (
            '<Item identifier="ladder" tags="ladder">'
            '<PreferredContainer primary="Locker, crewcab" secondary="wall" /></Item>'
        ),
        "Content/Tags.xml": '<ContainerTags><ContainerTag identifier="MedCab" /></ContainerTags>',
        "Content/English.xml": (
            '<infotexts language="English"><basinname>Basin</basinname>'
            "<submarine.name.emptycrew>Crew</submarine.name.emptycrew></infotexts>"
        ),
        "Content/Map/structures.xml": (
            '<Prefabs><wall identifier="floorwall" body="True" />'
            '<stairs identifier="stairs" stairdirection="Right" />'
            '<decor identifier="poster" /></Prefabs>'
        ),
        "DLC/Home & Harbor/filelist.xml": (
            '<contentpackage name="HH" gameversion="1.2.3.4">'
            '<Item file="%ModDir%/Content/Items/dlc.xml" /></contentpackage>'
        ),
        "DLC/Home & Harbor/Content/Items/dlc.xml": (
            '<Items><Item identifier="op_chair" tags="chair">'
            '<Price baseprice="10" /></Item></Items>'
        ),
        "DLC/Home & Harbor/Content/Items/Tools/catalogs.xml": (
            '<Items><Item identifier="decorationcatalog"><ItemCatalog>'
            '<CatalogItem identifier="op_chair" cost="50" attachestofloor="true">'
            '<ResourceCost item="steel" amount="2" /></CatalogItem></ItemCatalog></Item></Items>'
        ),
        "DLC/Home & Harbor/Content/Map/Outposts/OutpostModulePrefabs.xml": (
            '<PurchasableOutpostModules><PurchasableOutpostModule identifier="BasinModule"'
            ' price="500" /></PurchasableOutpostModules>'
        ),
    }
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def test_load_game_reads_items_structures_catalogue_and_modules(tmp_path: Path) -> None:
    data = bm.load_game(_install(tmp_path))
    assert sorted(data.items) == [
        "cabinet",
        "junctionbox",
        "ladder",
        "op_chair",
        "smalljunctionbox",
        "steel",
    ]
    variant = data.items["smalljunctionbox"]
    assert variant.base_price == 100
    assert variant.tags == {"junctionbox", "light"}
    assert variant.connections == {
        "power": bm.ConnectionSpec("power", True, 5),
        "signal_in": bm.ConnectionSpec("signal_in", False, 1),
    }
    assert data.items["cabinet"].containable == {"smallitem", "seed"}
    assert data.items["cabinet"].has_container
    assert data.items["ladder"].tags == {"ladder"}
    assert data.solid_structures == {"floorwall"}
    assert data.stairs == {"stairs": "right"}
    assert data.catalog == {"op_chair": bm.CatalogEntry("op_chair", 50, (("steel", 2),), True)}
    assert data.catalog_price("op_chair") == 50 + 2 * 16
    assert list(data.module_prefabs) == ["basinmodule"]
    assert data.game_version == "1.2.3.4"


def _module(ident: str, extra: str) -> str:
    return f'<PurchasableOutpostModule identifier="{ident}" {extra} />'


def test_load_game_reads_container_tags_and_module_names(tmp_path: Path) -> None:
    root = _install(tmp_path)
    prefabs = root / bm.DLC_DIR / "Content/Map/Outposts/OutpostModulePrefabs.xml"
    crew = root / bm.DLC_DIR / "crew.sub"
    modules = [
        _module("basin", 'name="BasinName" modulefile="%ModDir%/unread.sub"'),
        _module("crew", 'modulefile="%ModDir%/crew.sub"'),
        _module("npc", 'name="BasinName" Sold="false" modulefile="%ModDir%/unread.sub"'),
        _module("vanilla", 'name="BasinName" modulefile="Content/unread.sub"'),
        _module("nameless", 'name="missing" modulefile="%ModDir%/unread.sub"'),
    ]
    prefabs.write_text(f"<M>{''.join(modules)}</M>", encoding="utf-8")
    packed = gzip.compress(b'<Submarine description="" name="EmptyCrew"></Submarine>')
    crew.write_bytes(packed)
    data = bm.load_game(root)
    assert data.container_tags == {"locker", "crewcab", "wall", "medcab"}
    assert data.module_names == {"basin": "Basin", "crew": "Crew"}
    for broken in (b"not gzip", packed[:-9]):
        crew.write_bytes(broken)
        with pytest.raises(bm.BuildError, match="cannot read crew.sub"):
            bm.load_game(root)


def test_install_without_the_game_or_the_dlc_is_refused(tmp_path: Path) -> None:
    with pytest.raises(bm.BuildError, match="is not a Barotrauma install"):
        bm.load_game(tmp_path)
    _install(tmp_path)
    (tmp_path / bm.DLC_DIR / "filelist.xml").unlink()
    with pytest.raises(bm.BuildError, match="Home & Harbor is not installed"):
        bm.load_game(tmp_path)


# The game version the committed files were built for; test_game.py checks the
# committed filelist against the installed DLC's version.
BUILT_FOR = "1.15.41.0"


def test_committed_filelist_registers_only_prefabs_and_texts() -> None:
    text = (bm.MOD_DIR / bm.FILELIST).read_text("utf-8")
    assert bm.check_filelist(text, bm.load_layouts(), BUILT_FOR) == []


def _room(hull_attrs: str = "") -> bm.SubDoc:
    return bm.parse_sub(
        CRLF.join(
            [
                '<Submarine name="H">',
                f'  <Hull ID="1" rect="0,200,400,200"{hull_attrs} />',
                '  <Item identifier="op_smallcouch" ID="2" rect="10,60,40,40" Tags="" />',
                '  <Item identifier="op_smallcouch" ID="3" rect="60,60,40,40" Tags="" />',
                '  <Item identifier="op_table" ID="4" rect="110,60,40,40" Tags="table" />',
                "</Submarine>",
            ]
        )
    )


def _couch_game() -> bm.GameData:
    data = world.game()
    couch = bm.ItemPrefab("op_smallcouch", frozenset({"chair"}), 50, {}, frozenset(), False)
    return replace(data, items={**data.items, "op_smallcouch": couch})


def test_couch_counts_as_a_chair_by_its_prefab_tags() -> None:
    need = ["chair", "chair", "table"]
    assert bm.furnished_hulls(_room(), _couch_game(), need) == [1]
    assert bm.furnished_hulls(_room(), world.game(), need) == []


@pytest.mark.parametrize("attrs", [' IsWetRoom="True"', ' AvoidStaying="true"'])
def test_wet_and_avoided_rooms_do_not_count(attrs: str) -> None:
    assert bm.furnished_hulls(_room(attrs), _couch_game(), ["chair", "chair", "table"]) == []


def test_container_loses_every_saved_container_tag_its_prefab_lacks() -> None:
    source = world.SOURCE.replace('Tags="container,outpostsupplycab"', 'Tags="container,medcab"')
    built = bm.furnish(world.layout(), world.BARE, {"src": source}, world.game())
    # "container" is a container tag too, but the cabinet's prefab carries it
    assert bm.parse_sub(built.text).by_id()[9].attrs["Tags"] == "container,detachable"


def test_container_not_sold_in_a_catalogue_loses_its_loot_tags() -> None:
    data = world.game()
    catalog = {k: v for k, v in data.catalog.items() if k != "suppliescabinet"}
    built = bm.furnish(
        world.layout(), world.BARE, {"src": world.SOURCE}, replace(data, catalog=catalog)
    )
    assert bm.parse_sub(built.text).by_id()[9].attrs["Tags"] == "container"


def test_emptied_planter_loses_its_water_and_fertilizer() -> None:
    dirty = world.PLANTER.replace(
        'CurrentWater="0" Fertilizer="0"', 'CurrentWater="80" Fertilizer="5.5"'
    )
    clean = world.layout(lambda d: d["templates"].update(hydroponicplanter=dirty))  # type: ignore[attr-defined]
    planter = bm.parse_sub(world.build(clean).text).by_id()[11]
    assert '<Planter CurrentWater="80" Fertilizer="5.5" />' in planter.text

    def emptied(d: dict[str, object]) -> None:
        d["templates"] = {"hydroponicplanter": dirty}
        pieces = d["pieces"]
        assert isinstance(pieces, list)
        pieces[3]["empty"] = True

    planter = bm.parse_sub(world.build(world.layout(emptied)).text).by_id()[11]
    assert '<Planter CurrentWater="0" Fertilizer="0" />' in planter.text


def test_build_refuses_tables_that_clash(tmp_path: Path) -> None:
    _write_game(tmp_path)
    with pytest.raises(bm.BuildError, match="2 tables share the key 'test'"):
        bm.build(tmp_path, [world.layout(), world.layout()], world.game())


def test_summary_is_read_from_the_table() -> None:
    assert world.layout(lambda d: d.update(summary="chairs")).summary == "chairs"
    assert world.layout().summary == ""
