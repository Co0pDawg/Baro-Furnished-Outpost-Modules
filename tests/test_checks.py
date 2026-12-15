"""Each verifier check passes on the made-up module and fails on a broken copy of it."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import replace

import build_modules as bm
import pytest
import world

Check = Callable[[bm.ModuleContext], list[str]]


def _text() -> str:
    return world.build().text


def _edit(old: str, new: str, text: str | None = None) -> str:
    text = text if text is not None else _text()
    assert text.count(old) == 1, old
    return text.replace(old, new)


def _failures(check: Check, text: str, data: bm.GameData | None = None) -> list[str]:
    return check(world.context(text, data=data))


def test_every_check_passes_on_the_made_up_module() -> None:
    assert bm.run_checks(world.context()) == []


def test_root_name_change_fails() -> None:
    text = _edit('name="TestModule"', 'name="Furnished TestModule"')
    assert _failures(bm.check_root, text)


def test_dropped_bare_entity_fails() -> None:
    ladder = _text().index('  <Item identifier="ladder"')
    end = _text().index("</Item>", ladder) + len("</Item>\r\n")
    text = _text()[:ladder] + _text()[end:]
    assert any("missing or moved" in e for e in _failures(bm.check_bare_kept, text))


def test_changed_bare_entity_fails() -> None:
    text = _edit('rect="760,200,16,184"', 'rect="740,200,16,184"')
    assert any("bare entity 3 (door) changed" in e for e in _failures(bm.check_bare_kept, text))


def test_exception_may_only_gain_wire_links() -> None:
    text = _edit('rect="100,180,32,40"', 'rect="104,180,32,40"')
    failures = _failures(bm.check_bare_kept, text)
    assert any("changed more than its wire links" in e for e in failures)


def test_grown_bounds_fail() -> None:
    text = _edit('rect="600,180,60,80"', 'rect="780,180,60,80"')
    assert any("Bounds/HullBounds changed" in e for e in _failures(bm.check_bare_kept, text))


def test_duplicate_id_fails() -> None:
    text = _edit('ID="10" rect="200,170', 'ID="8" rect="200,170')
    assert any("duplicate IDs [8]" in e for e in _failures(bm.check_ids, text))


def test_added_id_at_or_below_bare_maximum_fails() -> None:
    text = _edit('ID="10" rect="200,170', 'ID="7" rect="200,170')
    assert any("not above the bare maximum 7" in e for e in _failures(bm.check_ids, text))


def test_missing_detachable_fails() -> None:
    text = _edit('Tags="container,detachable"', 'Tags="container"')
    assert _failures(bm.check_detachable, text) == [
        "suppliescabinet 9 is a catalogue item without 'detachable'"
    ]


def test_diving_suit_fails() -> None:
    def add_suit(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces.append({"source": "src", "id": 13, "mount": "wall", "x": 450, "bottom": 140})

    lay = world.layout(add_suit)
    failures = bm.check_allowed(world.context(lay=lay))
    assert any("divingsuit" in e and "allow-list" in e for e in failures)


def test_denied_identifier_fails_even_if_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bm, "ALLOWED_IDENTIFIERS", bm.ALLOWED_IDENTIFIERS | {"divingsuit"})
    text = _edit('identifier="op_cafeteriaposter1"', 'identifier="divingsuit"')
    assert any("divingsuit" in e for e in _failures(bm.check_allowed, text))


def test_locker_with_contents_fails() -> None:
    tail = ' />\r\n  </Item>\r\n  <Item identifier="op_c'
    text = _edit('AutoFill="False" contained=""' + tail, 'AutoFill="False" contained="10"' + tail)
    failures = _failures(bm.check_allowed, text)
    assert "locker 9 has contents" in failures
    assert any("sits inside item 9" in e for e in failures)


def test_locker_that_fills_itself_fails() -> None:
    text = _edit(
        '<ItemContainer AutoFill="False" contained="" />\r\n  </Item>\r\n  <Item identifier="op_c',
        '<ItemContainer AutoFill="True" contained="" />\r\n  </Item>\r\n  <Item identifier="op_c',
    )
    failures = _failures(bm.check_allowed, text)
    assert 'locker 9 must have AutoFill="False"' in failures
    assert "suppliescabinet 9 fills itself with loot" in failures


def test_locker_that_cannot_hold_seeds_fails() -> None:
    data = world.game()
    items = dict(data.items)
    items["tomatoseed"] = bm.ItemPrefab(
        "tomatoseed", frozenset({"seed"}), 10, {}, frozenset(), False
    )
    failures = bm.check_allowed(world.context(data=replace(data, items=items)))
    assert failures == ["locker suppliescabinet cannot hold tomatoseed"]


def test_planter_with_saved_water_fails() -> None:
    text = _edit('CurrentWater="0"', 'CurrentWater="40"')
    assert any("carries saved CurrentWater" in e for e in _failures(bm.check_allowed, text))


def test_layered_piece_fails() -> None:
    text = _edit(
        'identifier="op_cafeteriaposter1" ID="10"',
        'identifier="op_cafeteriaposter1" ID="10" Layer="Coalition"',
    )
    assert any("belongs to a layer" in e for e in _failures(bm.check_allowed, text))


def test_beer_bottle_fails() -> None:
    text = _edit('identifier="op_cafeteriaposter1"', 'identifier="beerbottle1"')
    assert "beerbottle1 10 is not on the allow-list" in _failures(bm.check_allowed, text)


def test_floating_floor_piece_fails() -> None:
    text = _edit('rect="40,76,40,60"', 'rect="40,120,40,60"')
    assert any("does not stand on anything" in e for e in _failures(bm.check_floor, text))


def test_floor_piece_on_another_piece_passes() -> None:
    text = _edit('rect="40,76,40,60"', 'rect="170,130,40,60"')
    assert _failures(bm.check_floor, text) == []


def test_piece_on_staircase_fails() -> None:
    text = _edit('rect="40,76,40,60"', 'rect="440,124,40,60"')
    assert any("blocks stairs 4" in e for e in _failures(bm.check_clearance, text))


def test_piece_on_stair_landing_fails() -> None:
    text = _edit('rect="40,76,40,60"', 'rect="350,76,40,60"')
    failures = _failures(bm.check_clearance, text)
    assert any("blocks stairs 4" in e for e in failures)


def test_piece_in_doorway_fails() -> None:
    text = _edit('rect="200,170,40,50"', 'rect="730,170,40,50"')
    assert any("blocks door 3" in e for e in _failures(bm.check_clearance, text))


def test_solid_piece_at_ladder_fails() -> None:
    text = _edit('rect="40,76,40,60"', 'rect="250,76,40,60"')
    assert any("blocks ladder 7" in e for e in _failures(bm.check_clearance, text))


def test_wall_piece_may_hang_beside_ladder() -> None:
    text = _edit('rect="200,170,40,50"', 'rect="250,170,40,50"')
    assert _failures(bm.check_clearance, text) == []


def test_piece_outside_hulls_fails() -> None:
    text = _edit('rect="200,170,40,50"', 'rect="200,260,40,50"')
    assert any("leaves the hulls" in e for e in _failures(bm.check_clearance, text))


def test_piece_on_reserved_floor_fails() -> None:
    text = _edit('rect="40,76,40,60"', 'rect="600,76,40,60"')
    failures = _failures(bm.check_clearance, text)
    assert failures == ["op_cafeteriachair 8 overlaps the reserved workstation"]


def test_bare_floor_item_on_reserved_floor_fails() -> None:
    def reserve_chair_spot(data: dict[str, object]) -> None:
        data["reserved"] = [{"label": "workstation", "rect": "30,100,60,84"}]

    lay = world.layout(reserve_chair_spot)
    failures = bm.check_clearance(world.context(lay=lay))
    assert failures == ["op_cafeteriachair 8 overlaps the reserved workstation"]
    bare_chair = _edit(
        '<Structure identifier="floorwall"',
        '<Item identifier="op_gardenplanter" ID="99" rect="40,56,40,40" Tags="" />\r\n'
        '  <Structure identifier="floorwall"',
        world.BARE,
    )
    ctx = world.context(lay=lay)
    ctx = bm.ModuleContext(
        ctx.layout,
        bm.parse_sub(bare_chair),
        ctx.furnished,
        ctx.game,
        ctx.prefab_root,
        ctx.texts,
    )
    assert "op_gardenplanter 99 overlaps the reserved workstation" in bm.check_clearance(ctx)


def test_identical_posters_in_one_room_fail() -> None:
    def second_poster(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces.append(
            {"key": "p2", "source": "src", "id": 14, "mount": "wall", "x": 450, "bottom": 140}
        )

    failures = bm.check_posters(world.context(lay=world.layout(second_poster)))
    assert failures == ["2 copies of op_cafeteriaposter1 in room 1"]


def test_poster_type_more_than_twice_fails() -> None:
    text = _text()
    poster = '  <Item identifier="op_cafeteriaposter1" ID="10" rect="200,170,40,50" Tags="" />'
    extra = [poster.replace('ID="10"', f'ID="{n}"') for n in (20, 21)]
    text = text.replace(poster, "\r\n".join([poster, *extra]))
    assert "3 copies of op_cafeteriaposter1 in the module" in _failures(bm.check_posters, text)


def test_dangling_wire_end_fails() -> None:
    text = _edit('        <link w="12" i="1" />\r\n', "")
    assert any("needs 0 and 1" in e for e in _failures(bm.check_wires, text))


def test_link_to_missing_wire_fails() -> None:
    text = _edit('<link w="12" i="1" />', '<link w="99" i="1" />')
    assert any("links missing wire 99" in e for e in _failures(bm.check_wires, text))


def test_wire_end_away_from_device_fails() -> None:
    text = _edit('nodes="116;160;116;100;200;100;200;60"', 'nodes="116;160;116;100;600;100;600;60"')
    assert any("is not at hydroponicplanter 11" in e for e in _failures(bm.check_wires, text))


def test_pin_limit_fails() -> None:
    data = world.with_connection(world.game(), "junctionbox", bm.ConnectionSpec("power", True, 1))
    failures = bm.check_wires(world.context(data=data))
    assert failures == ["junctionbox 5 power has 2 wires (max 1)"]


def test_input_to_input_wire_fails() -> None:
    data = world.with_connection(world.game(), "junctionbox", bm.ConnectionSpec("power", False, 5))
    failures = bm.check_wires(world.context(data=data))
    assert failures == ["wire 12 does not run from a power output to an input"]


def test_price_off_by_one_fails() -> None:
    module = world.build()
    prefabs = bm.prefab_xml([module], world.game()).replace(
        f'price="{world.PRICE}"', f'price="{world.PRICE + 1}"'
    )
    failures = bm.check_prefab(world.context(prefabs=prefabs))
    assert failures == [f"price is {world.PRICE + 1}, expected {world.PRICE}"]


def test_prefab_must_copy_the_bare_entry() -> None:
    prefabs = bm.prefab_xml([world.build()], world.game())
    changed = prefabs.replace('timestepstobuild="2"', 'timestepstobuild="1"')
    assert "timestepstobuild is '1', bare has '2'" in bm.check_prefab(
        world.context(prefabs=changed)
    )
    no_cost = prefabs.replace('    <ResourceCost item="steel" amount="2" />\n', "")
    assert "ResourceCost or RequiredResearch differ from the bare entry" in bm.check_prefab(
        world.context(prefabs=no_cost)
    )


def test_prefab_name_needs_text() -> None:
    ctx = world.context()
    no_text = bm.ModuleContext(
        ctx.layout, ctx.bare, ctx.furnished, ctx.game, ctx.prefab_root, ET.fromstring("<t />")
    )
    assert bm.check_prefab(no_text) == [
        "name tag furnishedoutpostmodules.test.name has no text",
        "description tag furnishedoutpostmodules.test.description has no text",
    ]


VERSION = world.game().game_version
FILELIST = (
    f'<contentpackage name="x" gameversion="{VERSION}">'
    '<Dependency identifier="homeandharbor" names="" ids="" SteamAppIds="3714450"'
    ' isoptional="False" order="Above" />'
    '<PurchasableOutpostModules file="%ModDir%/Map/FurnishedModulePrefabs.xml" />'
    '<Text file="%ModDir%/Texts/English.xml" /></contentpackage>'
)


def test_filelist_registers_only_prefabs_and_texts() -> None:
    assert bm.check_filelist(FILELIST, [world.layout()], VERSION) == []


def test_filelist_for_another_game_version_fails() -> None:
    assert bm.check_filelist(FILELIST, [world.layout()], "1.0.0.1") == [
        "filelist gameversion is '1.0.0.0', the install is '1.0.0.1'"
    ]


@pytest.mark.parametrize(
    ("old", "new"),
    [("<Dependency ", "<Other "), ('"Above"', '"None"'), ('"False"', '"True"'), ("3714450", "1")],
)
def test_filelist_without_the_dlc_requirement_fails(old: str, new: str) -> None:
    errors = bm.check_filelist(FILELIST.replace(old, new), [world.layout()], VERSION)
    assert "filelist must require Home & Harbor and load above it" in errors


def test_every_module_check_is_registered() -> None:
    defined = {v for k, v in vars(bm).items() if k.startswith("check_")}
    assert set(bm.CHECKS.values()) == defined - {bm.check_filelist, bm.check_unique}


def test_loot_tag_fails() -> None:
    text = _edit('Tags="container,detachable"', 'Tags="container,outpostsupplycab,detachable"')
    assert "suppliescabinet 9 carries the loot tag outpostsupplycab" in _failures(
        bm.check_allowed, text
    )


def test_filelist_registering_the_module_fails() -> None:
    text = FILELIST.replace(
        "<Text ", '<OutpostModule file="%ModDir%/Map/Furnished_Test.sub" /><Text '
    )
    entries = [
        ("PurchasableOutpostModules", "%ModDir%/Map/FurnishedModulePrefabs.xml"),
        ("OutpostModule", "%ModDir%/Map/Furnished_Test.sub"),
        ("Text", "%ModDir%/Texts/English.xml"),
    ]
    expected = [entries[0], entries[2]]
    assert bm.check_filelist(text, [world.layout()], VERSION) == [
        f"filelist registers {entries}, expected {expected}",
        "filelist names Furnished_Test.sub",
    ]


def test_ignored_bare_item_may_stand_on_reserved_floor() -> None:
    def reserve_over_pump(data: dict[str, object]) -> None:
        data["reserved"] = [
            {
                "label": "workstation",
                "rect": "700,100,40,84",
                "ignore": [{"id": 8, "reason": "the pump stays"}],
            }
        ]

    lay = world.power_layout(reserve_over_pump)
    ctx = world.context(lay=lay, bare=world.POWER_BARE)
    assert bm.check_clearance(ctx) == []
    unignored = replace(lay, reserved=(replace(lay.reserved[0], ignore={}),))
    ctx = world.context(lay=unignored, bare=world.POWER_BARE)
    assert bm.check_clearance(ctx) == ["smallpump 8 overlaps the reserved workstation"]


def test_wall_piece_on_reserved_floor_fails() -> None:
    text = _edit('rect="200,170,40,50"', 'rect="600,90,40,50"')
    assert _failures(bm.check_clearance, text) == [
        "op_cafeteriaposter1 10 overlaps the reserved workstation"
    ]


def test_reserved_ignore_must_name_a_bare_entity() -> None:
    def ignore_unknown(data: dict[str, object]) -> None:
        data["reserved"] = [
            {"label": "w", "rect": "560,100,150,84", "ignore": [{"id": 77, "reason": "x"}]}
        ]

    failures = bm.check_clearance(world.context(lay=world.layout(ignore_unknown)))
    assert failures == ["reserved w ignores 77, which is not a bare entity"]


def _power(text: str | None = None, lay: bm.Layout | None = None) -> bm.ModuleContext:
    return world.context(text, lay=lay or world.power_layout(), bare=world.POWER_BARE)


def test_power_variant_passes_every_check() -> None:
    assert bm.run_checks(_power()) == []


def test_door_linked_box_gaining_a_pin_fails() -> None:
    def planter_on_box5(data: dict[str, object]) -> None:
        wires = data["wires"]
        assert isinstance(wires, list)
        wires[1]["from"] = {"entity": 5, "connection": "power"}
        wires[1]["nodes"] = [[116, 160], [116, 100], [200, 100], [200, 60]]

    failures = bm.check_hallway_pins(_power(lay=world.power_layout(planter_on_box5)))
    assert failures == [
        "junctionbox 5 power uses 2 pins, bare uses 1; the free ones join the neighbouring modules"
    ]


def test_box_linked_from_the_door_side_counts() -> None:
    bare = world.POWER_BARE.replace(' linked="3"', "").replace(
        'Tags="door">', 'Tags="door" linked="5">'
    )

    def planter_on_box5(data: dict[str, object]) -> None:
        wires = data["wires"]
        assert isinstance(wires, list)
        wires[1]["from"] = {"entity": 5, "connection": "power"}
        wires[1]["nodes"] = [[116, 160], [116, 100], [200, 100], [200, 60]]

    lay = world.power_layout(planter_on_box5)
    assert len(bm.check_hallway_pins(world.context(lay=lay, bare=bare))) == 1


def test_box_not_linked_to_a_door_may_gain_pins() -> None:
    assert bm.check_hallway_pins(world.context()) == []


def test_rerouted_wire_may_change_only_its_route() -> None:
    text = _power().furnished.text.replace(
        'ID="6" rect="100,150,10,10"', 'ID="6" rect="100,150,12,10"'
    )
    failures = bm.check_bare_kept(_power(text))
    assert "exception 6 changed more than its route" in failures


def test_wire_moves_need_a_reroute() -> None:
    ctx = _power()
    no_reroute = replace(ctx, layout=replace(ctx.layout, reroutes=()))
    failures = bm.check_bare_kept(no_reroute)
    assert "exception 5 lost a link that no reroute moves" in failures
    assert "exception 6 is a wire that no reroute moves" in failures


def test_rerouted_wire_end_away_from_device_fails() -> None:
    route = 'nodes="735;40;480;40;480;150"'
    text = _power().furnished.text.replace(route, 'nodes="600;40;480;150"')
    assert any("wire 6 end (600,40)" in e for e in bm.check_wires(_power(text)))


def _fixed_locker(data: dict[str, object]) -> None:
    pieces = data["pieces"]
    assert isinstance(pieces, list)
    pieces[1]["fixed"] = True


def test_fixed_piece_without_detachable_passes() -> None:
    lay = world.layout(_fixed_locker)
    ctx = world.context(lay=lay)
    assert 'Tags="container"' in ctx.furnished.by_id()[9].text
    assert bm.run_checks(ctx) == []


def test_fixed_piece_with_detachable_fails() -> None:
    lay = world.layout(_fixed_locker)
    text = _edit('Tags="container"', 'Tags="container,Detachable"', world.build(lay).text)
    assert bm.check_detachable(world.context(text, lay=lay)) == [
        "suppliescabinet 9 is fixed but carries 'detachable'"
    ]


def test_loot_tag_in_other_case_fails() -> None:
    text = _edit('Tags="container,detachable"', 'Tags="container,OutpostSupplyCab,detachable"')
    assert "suppliescabinet 9 carries the loot tag outpostsupplycab" in _failures(
        bm.check_allowed, text
    )


def test_missing_added_entity_changes_the_count() -> None:
    poster = '\r\n  <Item identifier="op_cafeteriaposter1" ID="10" rect="200,170,40,50" Tags="" />'
    failures = _failures(bm.check_bare_kept, _edit(poster, ""))
    assert "entity count 11, expected 12" in failures


@pytest.mark.parametrize(
    ("entity", "old", "new"),
    [
        (1, 'waterheight="0"', 'waterheight="5"'),
        (3, 'rect="760,200,16,184"', 'rect="740,200,16,184"'),
        (7, 'rect="300,200,40,184"', 'rect="310,200,40,184"'),
    ],
)
def test_exception_on_a_hull_door_or_ladder_fails(entity: int, old: str, new: str) -> None:
    ctx = world.context(_edit(old, new))
    listed = replace(ctx.layout, exceptions={**ctx.layout.exceptions, entity: "moved"})
    failures = bm.check_bare_kept(replace(ctx, layout=listed))
    assert f"exception {entity} is a hull, gap, door, stair or ladder" in failures


def test_exception_gaining_a_link_to_a_bare_wire_fails() -> None:
    text = _edit('<link w="12" i="0" />', '<link w="12" i="0" />\r\n        <link w="7" i="0" />')
    failures = _failures(bm.check_bare_kept, text)
    assert failures == ["exception 5 must only gain links to new wires"]


def test_contained_id_missing_fails() -> None:
    tail = ' />\r\n  </Item>\r\n  <Item identifier="op_c'
    text = _edit('contained=""' + tail, 'contained="99"' + tail)
    assert _failures(bm.check_ids, text) == ["suppliescabinet 9 contains missing IDs ['99']"]


def test_floor_catalogue_item_mounted_on_the_wall_fails() -> None:
    def chair_on_wall(data: dict[str, object]) -> None:
        pieces = data["pieces"]
        assert isinstance(pieces, list)
        pieces[0]["mount"] = "wall"

    failures = bm.check_floor(world.context(lay=world.layout(chair_on_wall)))
    assert failures == ["op_cafeteriachair 8 attaches to the floor but is mounted wall"]


def test_planter_with_saved_fertilizer_fails() -> None:
    text = _edit('Fertilizer="0"', 'Fertilizer="5"')
    assert _failures(bm.check_allowed, text) == ["hydroponicplanter 11 carries saved Fertilizer"]


def test_planter_with_contents_fails() -> None:
    text = _edit(
        '<ItemContainer AutoFill="False" contained="" />\r\n    <Planter',
        '<ItemContainer AutoFill="False" contained="10" />\r\n    <Planter',
    )
    failures = _failures(bm.check_allowed, text)
    assert "hydroponicplanter 11 is not empty" in failures
    assert "op_cafeteriaposter1 10 sits inside item 11" in failures


def test_wire_without_a_route_fails() -> None:
    text = _edit('nodes="116;160;116;100;200;100;200;60"', 'nodes="116;160"')
    assert _failures(bm.check_wires, text) == ["wire 12 has no route"]


def test_wire_to_an_unknown_connection_fails() -> None:
    text = _edit('<input name="power">', '<input name="bogus">')
    failures = _failures(bm.check_wires, text)
    assert "hydroponicplanter 11 has no connection bogus" in failures
    assert "wire 12 joins non-power connections ['bogus', 'power']" in failures


def test_wire_to_a_signal_connection_fails() -> None:
    spec = bm.ConnectionSpec("set_target_water", False, 5)
    data = world.with_connection(world.game(), "hydroponicplanter", spec)
    text = _edit('<input name="power">', '<input name="set_target_water">')
    assert _failures(bm.check_wires, text, data=data) == [
        "wire 12 joins non-power connections ['power', 'set_target_water']"
    ]


def test_wired_item_without_a_prefab_is_reported() -> None:
    data = world.game()
    items = {k: v for k, v in data.items.items() if k != "junctionbox"}
    failures = bm.check_wires(world.context(data=replace(data, items=items)))
    assert failures == ["junctionbox 5 has no connection power"]


def _module_names(names: dict[str, str]) -> bm.GameData:
    return replace(world.game(), module_names=names)


def test_farming_only_piece_in_another_category_fails() -> None:
    data = world.game()
    prefab = ET.fromstring(world.BARE_PREFAB.replace('category="farming"', 'category="crew"'))
    crew = replace(data, module_prefabs={"testmodule": prefab})
    failures = bm.check_allowed(world.context(data=crew))
    assert failures == ["hydroponicplanter 11 is for farming modules only"]
    assert bm.check_allowed(world.context()) == []


def _structure(ident: str, rect: str) -> str:
    poster = _text().index('<Item identifier="op_cafeteriaposter1"')
    end = _text().index("/>", poster) + 2
    return (
        _text()[:poster]
        + f'<Structure identifier="{ident}" ID="10" rect="{rect}" />'
        + _text()[end:]
    )


def test_added_structure_with_a_body_fails() -> None:
    text = _structure("floorwall", "200,120,40,20")
    assert bm.check_solid(world.context(text)) == [
        "floorwall 10 is a structure with a physics body"
    ]


def test_structure_with_a_body_the_bare_module_has_in_place_passes() -> None:
    assert bm.check_solid(world.context(_structure("floorwall", "0,16,800,16"))) == []
    assert bm.check_solid(world.context(_structure("opdeco_desk", "200,120,40,20"))) == []


def test_container_keeping_a_preferred_container_tag_fails() -> None:
    text = _edit('Tags="container,detachable"', 'Tags="container,medcab,detachable"')
    # "container" is in the container tags too, but the cabinet's prefab has it
    assert bm.check_allowed(world.context(text)) == [
        "suppliescabinet 9 carries the loot tag medcab"
    ]


def test_backdrop_must_fit_inside_one_room() -> None:
    wide = _structure("opbg_hall", "-200,190,1200,100")
    assert bm.check_allowed(world.context(wide)) == [
        "opbg_hall 10 at -200,190,1200,100 does not fit inside one room"
    ]
    assert bm.check_allowed(world.context(_structure("opbg_hall", "100,190,200,100"))) == []


@pytest.mark.parametrize(
    ("ident", "kind", "allowed"),
    [
        ("opdeco_desk", "Structure", True),
        ("cableholder3", "Structure", True),
        ("decowire_a", "Structure", True),
        ("opbg_tunnel3", "Structure", True),
        ("opbg_tunnel3", "Item", False),
        ("cableholder3", "Item", False),
        ("steelcabinet", "Item", True),
        ("growlight", "Item", True),
        ("op_huskposter1", "Item", False),
        ("cableholderhorizontalwrecked", "Structure", False),
        ("opbg_jail", "Structure", False),
    ],
)
def test_allow_list(ident: str, kind: str, allowed: bool) -> None:
    assert bm.is_allowed(ident, kind) is allowed


def test_no_allowed_identifier_is_denied() -> None:
    every = bm.ALLOWED_IDENTIFIERS | bm.EMPTY_LOCKERS | bm.FARMING_ONLY
    assert [i for i in sorted(every) if bm.DENIED_PATTERN.search(i)] == []


def test_storage_other_than_the_supplies_cabinet_need_not_hold_seeds() -> None:
    data = world.game()
    items = dict(data.items)
    items["steelcabinet"] = replace(items["suppliescabinet"], identifier="steelcabinet")
    items["steelcabinet"] = replace(items["steelcabinet"], containable=frozenset({"tool"}))
    text = _edit('identifier="suppliescabinet"', 'identifier="steelcabinet"')
    assert bm.check_allowed(world.context(text, data=replace(data, items=items))) == []
    tail = ' />\r\n  </Item>\r\n  <Item identifier="op_c'
    full = _edit('contained=""' + tail, 'contained="10"' + tail, text)
    failures = bm.check_allowed(world.context(full, data=replace(data, items=items)))
    assert "locker 9 has contents" in failures


@pytest.mark.parametrize(
    ("prefab", "name"),
    [
        ("crewmodule03", "Furnished Crew Module 3"),
        ("crewmodule01", "Furnished Crew Module 1"),
        ("nightclubmodule", "Furnished Nightclub Module"),
    ],
)
def test_expected_display_name(prefab: str, name: str) -> None:
    data = _module_names(
        {
            "crewmodule01": "Crew Module",
            "crewmodule03": "Crew Module",
            "nightclubmodule": "Nightclub Module",
        }
    )
    assert bm.expected_display_name(prefab, data) == name


def test_shared_bare_name_without_a_number_is_refused() -> None:
    data = _module_names({"testmodule": "Test Module", "other1": "Test Module"})
    assert bm.check_names(world.context(data=data)) == [
        "testmodule shares the name 'Test Module' and has no number"
    ]


def test_wrong_display_name_fails() -> None:
    lay = world.layout(lambda d: d.update(display_name="Furnished Test"))
    assert bm.check_names(world.context(lay=lay)) == [
        "display name 'Furnished Test', expected 'Furnished Test Module'"
    ]
    assert bm.check_names(world.context(data=_module_names({}))) == [
        "no build-menu name for testmodule"
    ]


def test_tables_sharing_a_key_name_or_output_clash() -> None:
    one = world.layout()
    two = world.layout(lambda d: d.update(bare_prefab="other"))
    assert bm.check_unique([one, two]) == [
        "2 tables share the key 'test'",
        "2 tables share the output 'furnished_test.sub'",
        "2 tables share the display name 'Furnished Test Module'",
    ]
    assert bm.check_unique([one]) == []


@pytest.mark.parametrize(
    ("ident", "expected"),
    [
        ("opdeco_desk", ["opdeco_desk 10 covers devicehardpoint 99"]),
        ("decowire4", []),
        ("cableholder2", []),
    ],
)
def test_only_wall_wiring_may_cover_a_hardpoint(ident: str, expected: list[str]) -> None:
    ctx = world.context(_structure(ident, "200,120,40,20"))
    ladder = next(e for e in ctx.bare.entities if e.ident == "ladder")
    attrs = {"identifier": "devicehardpoint", "ID": "99", "rect": "230,120,40,20"}
    point = replace(ladder, attrs=attrs)
    # the furnished copy holds every bare entity first, so both get the point
    n = len(ctx.bare.entities)
    ctx = replace(
        ctx,
        bare=replace(ctx.bare, entities=(*ctx.bare.entities, point)),
        furnished=replace(
            ctx.furnished,
            entities=(*ctx.furnished.entities[:n], point, *ctx.furnished.entities[n:]),
        ),
    )
    assert bm.check_hardpoints(ctx) == expected


@pytest.mark.parametrize(
    ("point", "mount", "x", "bottom", "covered"),
    [
        ("devicehardpoint", "floor", 230, 60, True),
        ("devicehardpoint", "wall", 230, 60, False),
        ("devicehardpoint", "floor", 230, 215, True),
        ("devicehardpoint", "floor", 230, 216, False),
        ("reactorhardpoint", "floor", 230, 191, True),
        ("reactorhardpoint", "floor", 230, 192, False),
        # the machine reaches 8 past the mounting point's sides at 200 and 392
        ("devicehardpoint", "floor", 153, 60, True),
        ("devicehardpoint", "floor", 152, 60, False),
        ("devicehardpoint", "floor", 399, 60, True),
        ("devicehardpoint", "floor", 400, 60, False),
    ],
)
def test_furniture_may_not_stand_in_a_machines_space(
    point: str, mount: str, x: int, bottom: int, covered: bool
) -> None:
    ctx = world.context(_structure("opdeco_desk", f"{x},{bottom + 20},40,20"))
    ladder = next(e for e in ctx.bare.entities if e.ident == "ladder")
    attrs = {"identifier": point, "ID": "99", "rect": "200,48,192,32"}
    n = len(ctx.bare.entities)
    hardpoint = replace(ladder, attrs=attrs)
    pieces = tuple(replace(p, mount=mount) for p in ctx.layout.pieces)
    ctx = replace(
        ctx,
        layout=replace(ctx.layout, pieces=pieces),
        bare=replace(ctx.bare, entities=(*ctx.bare.entities, hardpoint)),
        furnished=replace(
            ctx.furnished,
            entities=(*ctx.furnished.entities[:n], hardpoint, *ctx.furnished.entities[n:]),
        ),
    )
    hits = [e for e in bm.check_hardpoints(ctx) if e.startswith("opdeco_desk")]
    assert bool(hits) is covered


def test_unwired_planter_fails() -> None:
    def drop_wire(data: dict[str, object]) -> None:
        wires = data["wires"]
        assert isinstance(wires, list)
        data["wires"] = [w for w in wires if w["key"] != "w1"]

    def drop_trunk(data: dict[str, object]) -> None:
        wires = data["wires"]
        assert isinstance(wires, list)
        data["wires"] = [w for w in wires if w["key"] != "trunk"]

    assert bm.check_powered(world.context(lay=world.power_layout(), bare=world.POWER_BARE)) == []
    for change in (drop_wire, drop_trunk):
        ctx = world.context(lay=world.power_layout(change), bare=world.POWER_BARE)
        assert len(bm.check_powered(ctx)) == 1, change.__name__


def test_tag_an_event_acts_on_fails() -> None:
    text = _edit('Tags="container,detachable"', 'Tags="container,light,portaldevice,detachable"')
    assert bm.check_allowed(world.context(text)) == [
        "suppliescabinet 9 carries the extra tag portaldevice"
    ]
