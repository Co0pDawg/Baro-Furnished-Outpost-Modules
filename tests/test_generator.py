"""The generator on the made-up module: what it adds, what it keeps, what it refuses."""

from __future__ import annotations

import gzip
import xml.etree.ElementTree as ET
from pathlib import Path

import build_modules as bm
import pytest
import world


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


def test_locker_without_empty_is_refused() -> None:
    def full_locker(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        del pieces[1]["empty"]

    with pytest.raises(bm.BuildError, match="contains item 12 not in the table"):
        world.build(world.layout(full_locker))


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


def test_failed_check_writes_nothing(tmp_path: Path) -> None:
    _write_game(tmp_path)

    def onto_stairs(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces[0].update({"x": 440, "bottom": 64})

    with pytest.raises(bm.BuildError, match="blocks stairs 4"):
        bm.build(tmp_path, [world.layout(onto_stairs)], world.game())
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bare.sub", "src.sub"]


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
        "category": "test",
        "timestepstobuild": "2",
        "modulefile": "%ModDir%/Map/Furnished_Test.sub",
        "price": str(world.PRICE),
    }
    assert [(c.tag, c.attrib) for c in entry] == [
        ("ResourceCost", {"item": "steel", "amount": "2"})
    ]


def test_texts_name_the_module() -> None:
    root = ET.fromstring(bm.text_xml([world.layout()]))
    assert {c.tag: c.text for c in root} == {
        "furnishedoutpostmodules.test.name": "Furnished Test",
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
