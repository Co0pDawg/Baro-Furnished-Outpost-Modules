"""A small made-up module, furniture source and game, so the checks run without the game.

Layout of the bare module (x to the right, y up): one hull 800 wide and 200
tall, a floor along y 0..16, a junction box on the left wall, a ladder at
x 300, a staircase rising to the right at x 400..528 and a door at x 760.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from dataclasses import replace

import build_modules as bm

CRLF = "\r\n"


def _sub(name: str, entities: list[str]) -> str:
    root = f'<Submarine name="{name}" description="" price="1000" type="OutpostModule">'
    return CRLF.join([root, *("  " + e for e in entities), "</Submarine>"])


BARE = _sub(
    "TestModule",
    [
        '<Hull ID="1" rect="0,200,800,200" waterheight="0" />',
        '<Structure identifier="floorwall" ID="2" rect="0,16,800,16" />',
        CRLF.join(
            [
                '<Item identifier="door" ID="3" rect="760,200,16,184" Tags="door">',
                '    <Door IsOpen="False" />',
                "  </Item>",
            ]
        ),
        '<Structure identifier="stairs" ID="4" rect="400,144,128,128" />',
        CRLF.join(
            [
                '<Item identifier="junctionbox" ID="5" rect="100,180,32,40" Tags="junctionbox">',
                '    <ConnectionPanel Locked="False">',
                '      <output name="power">',
                '        <link w="6" i="0" />',
                "      </output>",
                "    </ConnectionPanel>",
                "  </Item>",
            ]
        ),
        CRLF.join(
            [
                '<Item identifier="redwire" ID="6" rect="100,150,10,10" Tags="wire">',
                '    <Wire nodes="116;160;116;150" />',
                "  </Item>",
            ]
        ),
        CRLF.join(
            [
                '<Item identifier="ladder" ID="7" rect="300,200,40,184" Tags="ladder">',
                "    <Ladder />",
                "  </Item>",
            ]
        ),
    ],
)

SOURCE = _sub(
    "Source",
    [
        '<Item identifier="op_cafeteriachair" ID="10" rect="0,60,40,60" Tags="" />',
        CRLF.join(
            [
                '<Item identifier="suppliescabinet" ID="11" rect="0,80,60,80"'
                ' Tags="container,outpostsupplycab">',
                '    <ItemContainer AutoFill="True" contained="12" />',
                "  </Item>",
            ]
        ),
        '<Item identifier="fertilizer" ID="12" rect="0,10,10,10" Tags="smallitem" />',
        '<Item identifier="divingsuit" ID="13" rect="0,60,40,60" Tags="diving" />',
        '<Item identifier="op_cafeteriaposter1" ID="14" rect="0,50,40,50" Tags="" />',
        '<Item identifier="op_gardenplanter" ID="15" rect="0,40,40,40" Tags=""'
        ' Layer="Coalition" />',
    ],
)

PLANTER = CRLF.join(
    [
        '<Item identifier="hydroponicplanter" ID="0" rect="0,54,97,54" Tags="planter">',
        '    <ItemContainer AutoFill="False" contained="" />',
        '    <Planter CurrentWater="0" Fertilizer="0" />',
        '    <ConnectionPanel Locked="False">',
        '      <input name="power" />',
        "    </ConnectionPanel>",
        "  </Item>",
    ]
)

BARE_PREFAB = (
    '<PurchasableOutpostModule identifier="testmodule" name="" category="farming" price="500"'
    ' timestepstobuild="2" modulefile="Content/Map/Test.sub">'
    '<ResourceCost item="steel" amount="2" /></PurchasableOutpostModule>'
)


def _item(
    ident: str,
    tags: str = "",
    price: int | None = None,
    connections: Mapping[str, bm.ConnectionSpec] | None = None,
    containable: str = "",
) -> bm.ItemPrefab:
    return bm.ItemPrefab(
        ident,
        frozenset(t for t in tags.split(",") if t),
        price,
        connections or {},
        frozenset(t for t in containable.split(",") if t),
        bool(containable),
    )


def game() -> bm.GameData:
    """Return the made-up game data."""
    items = [
        _item("junctionbox", "junctionbox", 100, {"power": bm.ConnectionSpec("power", True, 5)}),
        _item("hydroponicplanter", "planter", 400, {"power": bm.ConnectionSpec("power", False, 5)}),
        _item("redwire", "wire", 10),
        _item("door", "door"),
        _item("ladder", "ladder"),
        _item("op_cafeteriachair", "", 50),
        _item("suppliescabinet", "container", 50, containable="smallitem,mediumitem"),
        _item("fertilizer", "smallitem", 30),
        _item("tomatoseed", "seed,smallitem", 10),
        _item("divingsuit", "diving", 500),
        _item("steel", "", 16),
        _item("beerbottle1", "smallitem", 60),
        _item("op_cafeteriaposter1"),
        _item("op_gardenplanter", "", 20),
        _item("smallpump", "pump", 300, {"power_in": bm.ConnectionSpec("power_in", False, 5)}),
    ]
    catalog = [
        bm.CatalogEntry("op_cafeteriachair", 50, (("steel", 1),), True),
        bm.CatalogEntry("suppliescabinet", 50, (("steel", 1),), False),
        bm.CatalogEntry("hydroponicplanter", 400, (("steel", 2),), False),
        bm.CatalogEntry("op_gardenplanter", 20, (), True),
    ]
    return bm.GameData(
        items={i.identifier: i for i in items},
        solid_structures=frozenset({"floorwall"}),
        stairs={"stairs": "right"},
        catalog={c.identifier: c for c in catalog},
        module_prefabs={"testmodule": ET.fromstring(BARE_PREFAB)},
        game_version="1.0.0.0",
        container_tags=frozenset({"outpostsupplycab", "medcab", "container"}),
        module_names={"testmodule": "Test Module"},
    )


# One chair, the empty cabinet, a poster, a wired planter and a reserved floor stretch.
PRICE = 500 + (50 + 16) + (50 + 16) + (400 + 2 * 16)


def layout_data() -> dict[str, object]:
    """Return the placement table, as ``tomllib`` would load it."""
    return {
        "key": "test",
        "display_name": "Furnished Test Module",
        "description": "A test module.",
        "bare_file": "bare.sub",
        "bare_prefab": "TestModule",
        "output": "Furnished_Test.sub",
        "sources": {"src": "src.sub"},
        "templates": {"hydroponicplanter": PLANTER},
        "pieces": [
            {"key": "chair", "source": "src", "id": 10, "mount": "floor", "x": 40, "bottom": 16},
            {
                "key": "locker",
                "source": "src",
                "id": 11,
                "mount": "wall",
                "x": 600,
                "bottom": 100,
                "empty": True,
            },
            {"key": "poster", "source": "src", "id": 14, "mount": "wall", "x": 200, "bottom": 120},
            {
                "key": "hydro",
                "template": "hydroponicplanter",
                "mount": "floor",
                "x": 160,
                "bottom": 16,
            },
        ],
        "wires": [
            {
                "key": "w1",
                "template": 6,
                "from": {"entity": 5, "connection": "power"},
                "to": {"piece": "hydro", "connection": "power"},
                "nodes": [[116, 160], [116, 100], [200, 100], [200, 60]],
            }
        ],
        "exceptions": [{"id": 5, "reason": "gains the planter wire"}],
        "reserved": [{"label": "workstation", "rect": "560,100,150,84"}],
    }


def layout(change: Callable[[dict[str, object]], None] | None = None) -> bm.Layout:
    """Return the parsed placement table, after ``change`` edits the raw table."""
    data = layout_data()
    if change is not None:
        change(data)
    return bm.parse_layout(data, "test.toml")


def build(
    lay: bm.Layout | None = None, data: bm.GameData | None = None, bare: str = BARE
) -> bm.BuiltModule:
    """Return the furnished test module."""
    return bm.furnish(lay or layout(), bare, {"src": SOURCE}, data or game())


def context(
    text: str | None = None,
    lay: bm.Layout | None = None,
    data: bm.GameData | None = None,
    prefabs: str | None = None,
    bare: str = BARE,
) -> bm.ModuleContext:
    """Return a check context for the built module, or for ``text`` in its place."""
    lay = lay or layout()
    data = data or game()
    module = build(lay, data, bare)
    return bm.ModuleContext(
        lay,
        bm.parse_sub(bare),
        bm.parse_sub(text if text is not None else module.text),
        data,
        ET.fromstring(prefabs if prefabs is not None else bm.prefab_xml([module], data)),
        ET.fromstring(bm.text_xml([lay])),
    )


def with_connection(data: bm.GameData, ident: str, spec: bm.ConnectionSpec) -> bm.GameData:
    """Return ``data`` with one connection of an item replaced."""
    item = data.items[ident]
    items = dict(data.items)
    items[ident] = replace(item, connections={**item.connections, spec.name: spec})
    return replace(data, items=items)


# The power variant mirrors the basin: junction box 5 is linked to door 3, so
# the game wires a neighbouring module to it and its power pins must stay as
# they are.  Bare wire 6 runs from pump 8 to box 5; the table adds a junction
# box, moves wire 6 onto it, joins it to box 5 with a trunk and powers the
# planter from it.
POWER_BARE = (
    BARE.replace(
        'rect="100,180,32,40" Tags="junctionbox">',
        'rect="100,180,32,40" Tags="junctionbox" linked="3">'
        + CRLF
        + '    <PowerTransfer IsActive="True" />',
    )
    .replace('<link w="6" i="0" />', '<link w="6" i="1" />')
    .replace('nodes="116;160;116;150"', 'nodes="735;40;116;160"')
    .replace(
        "</Submarine>",
        CRLF.join(
            [
                '  <Item identifier="smallpump" ID="8" rect="720,60,30,44" Tags="pump">',
                '    <ConnectionPanel Locked="False">',
                '      <input name="power_in">',
                '        <link w="6" i="0" />',
                "      </input>",
                "    </ConnectionPanel>",
                "  </Item>",
                "</Submarine>",
            ]
        ),
    )
)

JUNCTION_BOX = CRLF.join(
    [
        '<Item identifier="junctionbox" ID="0" rect="0,88,55,88" Tags="junctionbox">',
        '    <PowerTransfer IsActive="True" />',
        '    <ConnectionPanel Locked="False">',
        '      <output name="power" />',
        "    </ConnectionPanel>",
        "  </Item>",
    ]
)


def power_data() -> dict[str, object]:
    """Return the placement table of the power variant."""
    data = layout_data()
    templates = data["templates"]
    pieces = data["pieces"]
    assert isinstance(templates, dict) and isinstance(pieces, list)
    templates["junctionbox"] = JUNCTION_BOX
    pieces.append(
        {"key": "jb", "template": "junctionbox", "mount": "wall", "x": 450, "bottom": 100}
    )
    data["wires"] = [
        {
            "key": "trunk",
            "template": 6,
            "from": {"entity": 5, "connection": "power"},
            "to": {"piece": "jb", "connection": "power"},
            "nodes": [[116, 160], [116, 140], [470, 140], [470, 150]],
        },
        {
            "key": "w1",
            "template": 6,
            "from": {"piece": "jb", "connection": "power"},
            "to": {"piece": "hydro", "connection": "power"},
            "nodes": [[460, 150], [460, 100], [200, 100], [200, 60]],
        },
    ]
    data["reroutes"] = [
        {
            "wire": 6,
            "from": {"entity": 5, "connection": "power"},
            "to": {"piece": "jb", "connection": "power"},
            "nodes": [[735, 40], [480, 40], [480, 150]],
        }
    ]
    data["exceptions"] = [
        {"id": 5, "reason": "wire 6 moves to jb and the trunk takes its pin"},
        {"id": 6, "reason": "its box end moves to jb"},
    ]
    return data


def power_layout(change: Callable[[dict[str, object]], None] | None = None) -> bm.Layout:
    """Return the parsed power variant, after ``change`` edits the raw table."""
    data = power_data()
    if change is not None:
        change(data)
    return bm.parse_layout(data, "power.toml")
