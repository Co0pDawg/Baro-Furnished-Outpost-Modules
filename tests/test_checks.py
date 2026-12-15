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


def test_drink_worth_too_much_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bm, "DRINKS_ALLOWED", {"beerbottle1": 60})
    data = world.game()
    items = dict(data.items)
    items["beerbottle1"] = bm.ItemPrefab("beerbottle1", frozenset(), 61, {}, frozenset(), False)
    text = _edit('identifier="op_cafeteriaposter1"', 'identifier="beerbottle1"')
    rich = replace(data, items=items)
    assert "beerbottle1 is worth more than 60" in _failures(bm.check_allowed, text, data=rich)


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
    assert len(bm.check_prefab(no_text)) == 2


FILELIST = (
    '<contentpackage name="x">'
    '<Dependency identifier="homeandharbor" names="" ids="" SteamAppIds="3714450"'
    ' isoptional="False" order="Above" />'
    '<PurchasableOutpostModules file="%ModDir%/Map/FurnishedModulePrefabs.xml" />'
    '<Text file="%ModDir%/Texts/English.xml" /></contentpackage>'
)


def test_filelist_registers_only_prefabs_and_texts() -> None:
    assert bm.check_filelist(FILELIST, [world.layout()]) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [("<Dependency ", "<Other "), ('"Above"', '"None"'), ('"False"', '"True"'), ("3714450", "1")],
)
def test_filelist_without_the_dlc_requirement_fails(old: str, new: str) -> None:
    errors = bm.check_filelist(FILELIST.replace(old, new), [world.layout()])
    assert "filelist must require Home & Harbor and load above it" in errors


def test_every_module_check_is_registered() -> None:
    defined = {v for k, v in vars(bm).items() if k.startswith("check_")}
    assert set(bm.CHECKS.values()) == defined - {bm.check_filelist}


def test_loot_tag_fails() -> None:
    text = _edit('Tags="container,detachable"', 'Tags="container,outpostsupplycab,detachable"')
    assert "suppliescabinet 9 carries the loot tag outpostsupplycab" in _failures(
        bm.check_allowed, text
    )


def test_filelist_registering_the_module_fails() -> None:
    text = FILELIST.replace(
        "<Text ", '<OutpostModule file="%ModDir%/Map/Furnished_Test.sub" /><Text '
    )
    assert len(bm.check_filelist(text, [world.layout()])) == 2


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
