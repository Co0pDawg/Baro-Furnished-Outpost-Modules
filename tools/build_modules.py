"""Generate the furnished Home & Harbor outpost modules from the installed game.

usage: build_modules.py --game <Barotrauma install folder> [--out <mod folder>]

For each placement table in ``tools/layouts`` the generator reads the bare DLC
module (a gzip-compressed ``.sub``) and the vanilla modules the furniture is
copied from, appends the furniture after the bare module's own entities, and
writes the furnished ``.sub``, the purchasable-module prefab XML and the
English texts.  Every module check (``CHECKS``) runs before anything is
written.  The filelist check (``check_filelist``) runs only in
``tests/verify_modules.py``, which also reruns the module checks on the files
on disk.
"""

from __future__ import annotations

import argparse
import gzip
import logging
import re
import sys
import tomllib
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr, unescape

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent
LAYOUT_DIR = REPO_ROOT / "tools" / "layouts"
MOD_DIR = REPO_ROOT / "FurnishedOutpostModules"
DLC_DIR = Path("DLC") / "Home & Harbor"
CATALOG_FILE = DLC_DIR / "Content" / "Items" / "Tools" / "catalogs.xml"
MODULE_PREFAB_FILE = DLC_DIR / "Content" / "Map" / "Outposts" / "OutpostModulePrefabs.xml"
VANILLA_PACKAGE = Path("Content") / "ContentPackages" / "Vanilla.xml"
PREFAB_OUTPUT = Path("Map") / "FurnishedModulePrefabs.xml"
TEXT_OUTPUT = Path("Texts") / "English.xml"
FILELIST = Path("filelist.xml")
IDENTIFIER_PREFIX = "furnished_"
# Prefab attributes the furnished entry sets itself; the rest copy the bare entry.
OWN_PREFAB_ATTRS = frozenset({"identifier", "name", "description", "modulefile", "price"})
TEXT_TAG = "furnishedoutpostmodules.{key}.{part}"
DETACHABLE = "detachable"
CRLF = "\r\n"

# The only identifiers the placement tables may add (check "allowed").
# Anything else fails the build, so new furniture is a deliberate edit here.
ALLOWED_IDENTIFIERS = frozenset(
    {
        # furniture
        "op_cafeteriachair",
        "opdeco_chair1",
        "op_cafeteriabench",
        "op_smallcouch",
        "opdeco_smalltable",
        "opdeco_largetable",
        "opdeco_diningtablesmall",
        "opdeco_officebench",
        "opdeco_hrbench",
        "opdeco_cashier_desk",
        "opdeco_bunkbeds",
        "opdeco_hrnewspaperrack",
        "opdeco_towelrack",
        "op_towellocker",
        "opdeco_hrheater",
        "op_clownfence",
        "op_clowninstrument1",
        "op_clownmic",
        "op_janitorcart",
        "opdeco_trashcan",
        # boxes and planters
        "opdeco_box1",
        "opdeco_box2",
        "opdeco_box3",
        "opdeco_boxes1",
        "opdeco_storageseedshelf",
        "op_gardenplanter",
        "op_gardenplanter2",
        "op_gardenplanter3",
        "op_gardenproducebox",
        "op_cafeteriacart",
        "hydroponicplanter",
        # wall decoration, signs and lights
        "op_cafeteriaposter1",
        "op_cafeteriaposter2",
        "op_gardenposter1",
        "op_painting1",
        "op_raptorhead",
        "op_clownball1",
        "op_clownsign2",
        "op_storesign1.png",
        "op_storesign2.png",
        "opdeco_instructionsign",
        "opdeco_hrflyers",
        "op_wetsign",
        "shop_decoration19",
        "advertisment",
        "float",
        "bucket",
        "ladle",
        "neonlighta",
        "neonlightb",
        "neonlightc",
        "neonlighte",
        "neonlightf",
        "neonlighth",
        "neonlighti",
        "neonlightl",
        "neonlightn",
        "neonlighto",
        "neonlightp",
        "neonlightr",
        "neonlightt",
        "neonlightu",
        "neonlightwire1",
        "neonlightwire2",
        "neonlightwire3",
        "neonlightwire4",
        # wiring for the basin and farming planters, grow lights and their junction boxes
        "redwire",
        "junctionbox",
        # more furniture and decoration items
        "op_boxcart",
        "op_clothesrack",
        "op_metalchair",
        "op_circusposter.png",
        "op_clownposter1",
        "op_clownposter2",
        "op_directionsign.png",
        "op_electricalstoresign",
        "op_medicalstoresign",
        "op_hiringsign.png",
        "op_plaque.png",
        "op_shipyardsign1.png",
        "op_shipyardsign2.png",
        "op_gardenbags1",
        "op_gardenbags2",
        "op_gardendistiller",
        "op_inkpainting",
        "op_trophy2",
        "op_lightbox2",
        "op_researchtable",
        "op_researchcontainmenttank1",
        "op_researchcontainmenttank3",
        "op_workbenchlamp",
        "opdeco_bunks1",
        "opdeco_chair2",
        "opdeco_officechair",
        "opdeco_hospitalbed",
        "opdeco_medcurtain",
        "opdeco_medcurtain2",
        "opdeco_surgicallights",
        "opdeco_xrayscreen",
        "opdeco_xrayscreen3",
        "opdeco_screen01",
        "opdeco_screen02",
        "opdeco_screen03",
        "opdeco_screen04",
        "shop_decoration09",
        "shop_decoration15",
        "shop_decoration16",
        "shop_shelf4",
        "neonlights",
        "neonlightv",
        # structures without a physics body (check "solid" refuses one with a body)
        "opdeco_box4",
        "opdeco_box5",
        "opdeco_boxes2",
        "opdeco_computer",
        "opdeco_monitor01",
        "opdeco_monitor02",
        "opdeco_desk",
        "opdeco_officedesk1",
        "opdeco_officedesk3",
        "opdeco_officeshelf1",
        "opdeco_officeshelf2",
        "opdeco_shelflarge",
        "opdeco_shelfmedium",
        "opdeco_shelfsmall",
        "opdeco_largetable2",
        "opdeco_medbench",
        "opdeco_toolrack2",
        "opdeco_tongs",
        "opdeco_hrcalendar",
        "opdeco_hrelectricpanel",
        "opdeco_hrsign",
        "opdeco_hrsign2",
        "opdeco_hrsign3",
        "opdeco_nuclearsign",
        "opdeco_subblueprint1",
        "opdeco_subblueprint3",
        "blueprint_orca",
        "blueprint_typhon",
        "engineerequipment02",
        "metal_box3",
        "metal_box4",
        "finadeco02",
        "finadeco07",
        "finadeco10",
        "trolley01",
        "trolley02",
        "shovel",
        "ersign",
        "labelsiconmedical",
        "labelsletterc",
        "labelsletterw",
        "labelscaptureitnumber0",
        "labelscaptureitnumber5",
        "opbgshopa1",
    }
    | {f"labelscaptureitletter{c}" for c in "abcdefghijklmnopqrstuvwxyz"}
)
# Structures whose identifier starts with one of these are allowed too.
WALL_WIRING_PREFIXES = ("cableholder", "decowire")
ALLOWED_STRUCTURE_PREFIXES = (*WALL_WIRING_PREFIXES, "opbg_")
# Painted backdrops: each must fit inside one room of the bare module (check "allowed").
BACKDROP_PATTERN = re.compile(r"^opbg")
# Pieces only a module whose bare prefab category is FARMING_CATEGORY may hold.
FARMING_ONLY = frozenset({"largeplanter", "smallplanter", "growlight", "hydroponicplanter"})
FARMING_CATEGORY = "farming"
# Identifiers matching this pattern are refused even if someone adds them to
# the allow-list: free gear, loot and the grim outpost decoration.
DENIED_PATTERN = re.compile(
    r"divingsuit|oxygentank|extinguisher|storefront|graffiti|rust|debris|^op_sep"
    r"|separatist|bandit|pirate|husk|body|corpse|skeleton|blood|noose"
    r"|weapon(?!holder)|gun|ammo|wreck|^opbg_jail|^opbg_rock"
)
# Containers sold as storage that must be built empty (check "allowed").
EMPTY_LOCKERS = frozenset(
    {
        "suppliescabinet",
        "medcabinet",
        "mediumsteelcabinet",
        "steelcabinet",
        "securesteelcabinet",
        "opdeco_cabinetsdorm",
        "opdeco_medcompartment1",
    }
)
# The storage that must be able to hold seeds and fertilizer (the basin's).
PLANTING_STORAGE = "suppliescabinet"
# Saved tag that vanilla items name as their preferred container (loot spawn).
# Loot rule: items spawn in, or are put away into, a container whose tags match a
# PreferredContainer primary or secondary tag of the item, and ContainerTags.xml
# lists the tags a container may be given.  So an added container keeps no saved
# tag from either list (GameData.container_tags, plus this one) unless its prefab
# has that tag itself, and its AutoFill is off.
LOOT_TAG = "outpostsupplycab"
# The only saved tags an added item keeps beyond its prefab's own: any other may be
# one that events act on, such as "portaldevice" (ChainingEvents.xml explodes it).
KEPT_SAVED_TAGS = frozenset({"detachable", "light"})
# Layers of a vanilla module that a spawned outpost shows by faction.  Every other
# layer is event scenery that stays hidden until its event shows it.
FACTION_LAYERS = frozenset({"coalition", "separatists"})
# For each mounting point: the height of its tallest machine at scale 0.5, and how
# far its widest one reaches past the point's sides.  Machines stand on the point's
# floor, centred on it.
MACHINE_SPACES = {"devicehardpoint": (200, 8), "reactorhardpoint": (176, 10)}
PLANTING_SUPPLIES = ("fertilizer",)
PLANTING_SUPPLY_TAG = "seed"
POWER_NAMES = frozenset({"power", "power_in", "power_out"})

# Geometry rules (pixels, y up).
FLOOR_TOLERANCE_ABOVE = 4  # bottom may sit this far above its support
FLOOR_TOLERANCE_BELOW = 16  # and this far below it (sprites have padding)
FLOOR_MIN_OVERLAP = 16
HULL_TOLERANCE = 16
DOOR_MARGIN = 16
LADDER_MARGIN = 24
WALK_CLEARANCE = 150  # height a character needs above stairs and hatches
STAIR_LANDING = 32
SUPPORT_PATTERN = re.compile(r"table|desk|shelf|box|counter|cabinet|bench")


class BuildError(Exception):
    """Raise when the game data, a placement table or a check is not right."""


# ---------------------------------------------------------------------------
# geometry


@dataclass(frozen=True)
class Rect:
    """A Barotrauma ``rect``: left x, top y, width, height, with y pointing up."""

    x: int
    top: int
    w: int
    h: int

    @classmethod
    def parse(cls, text: str) -> Rect:
        """Return the rect written as ``x,y,w,h``."""
        parts = text.split(",")
        if len(parts) != 4:
            raise BuildError(f"bad rect {text!r}")
        x, y, w, h = (int(float(p)) for p in parts)
        return cls(x, y, w, h)

    @property
    def bottom(self) -> int:
        """Return the bottom edge."""
        return self.top - self.h

    @property
    def right(self) -> int:
        """Return the right edge."""
        return self.x + self.w

    @property
    def center_x(self) -> float:
        """Return the horizontal centre."""
        return self.x + self.w / 2

    @property
    def center_y(self) -> float:
        """Return the vertical centre."""
        return self.top - self.h / 2

    def text(self) -> str:
        """Return the rect in the ``x,y,w,h`` form the game writes."""
        return f"{self.x},{self.top},{self.w},{self.h}"

    def moved(self, dx: int, dy: int) -> Rect:
        """Return the rect shifted by ``dx``, ``dy``."""
        return Rect(self.x + dx, self.top + dy, self.w, self.h)

    def inflated(self, dx: int, dy: int) -> Rect:
        """Return the rect grown by ``dx`` on each side and ``dy`` above and below."""
        return Rect(self.x - dx, self.top + dy, self.w + 2 * dx, self.h + 2 * dy)

    def overlaps(self, other: Rect) -> bool:
        """Return True if the two rects share a positive area."""
        return (
            self.x < other.right
            and other.x < self.right
            and self.bottom < other.top
            and other.bottom < self.top
        )

    def overlap_width(self, other: Rect) -> int:
        """Return how far the two rects overlap horizontally."""
        return min(self.right, other.right) - max(self.x, other.x)


def area_outside(rect: Rect, covers: Sequence[Rect]) -> int:
    """Return the area of ``rect`` not covered by the union of ``covers``."""
    xs = sorted({rect.x, rect.right} | {c.x for c in covers} | {c.right for c in covers})
    ys = sorted({rect.bottom, rect.top} | {c.bottom for c in covers} | {c.top for c in covers})
    xs = [x for x in xs if rect.x <= x <= rect.right]
    ys = [y for y in ys if rect.bottom <= y <= rect.top]
    outside = 0
    for x0, x1 in zip(xs, xs[1:], strict=False):
        for y0, y1 in zip(ys, ys[1:], strict=False):
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if not any(c.x <= cx <= c.right and c.bottom <= cy <= c.top for c in covers):
                outside += (x1 - x0) * (y1 - y0)
    return outside


# ---------------------------------------------------------------------------
# .sub documents


_TAG = re.compile(
    r"<!--.*?-->|<\?.*?\?>"
    r'|<(/?)([A-Za-z_][\w.:\-]*)((?:\s+[^\s=<>/"]+\s*=\s*"[^"]*")*)\s*(/?)>',
    re.S,
)
_ATTR = re.compile(r'([^\s=]+)\s*=\s*"([^"]*)"')
_UNESCAPE = {"&quot;": '"', "&apos;": "'"}


def parse_attrs(start_tag: str) -> dict[str, str]:
    """Return the attributes of a start tag, unescaped, in document order."""
    body = start_tag[start_tag.index(" ") :] if " " in start_tag else ""
    return {k: unescape(v, _UNESCAPE) for k, v in _ATTR.findall(body)}


@dataclass(frozen=True)
class Entity:
    """One top-level element of a ``.sub`` file, with its exact text."""

    kind: str
    text: str
    start: int
    end: int
    attrs: Mapping[str, str]

    @property
    def ident(self) -> str:
        """Return the lower-case identifier, or "" for hulls, gaps and waypoints."""
        return self.attrs.get("identifier", "").lower()

    @property
    def id(self) -> int | None:
        """Return the entity ID."""
        value = self.attrs.get("ID")
        return int(value) if value is not None else None

    @property
    def rect(self) -> Rect | None:
        """Return the entity rect, if it has one."""
        value = self.attrs.get("rect")
        return Rect.parse(value) if value is not None else None

    @property
    def start_tag(self) -> str:
        """Return the entity's start tag."""
        return self.text[: self.text.index(">") + 1]

    def element(self) -> ET.Element:
        """Return the entity parsed as XML."""
        return ET.fromstring(self.text)

    def is_wire(self) -> bool:
        """Return True for wire items."""
        return self.kind == "Item" and "<Wire " in self.text


@dataclass(frozen=True)
class SubDoc:
    """A decompressed ``.sub`` file split into its root tag and entities."""

    text: str
    root_tag: str
    entities: tuple[Entity, ...]
    body_end: int

    @property
    def name(self) -> str:
        """Return the root ``name`` attribute."""
        return parse_attrs(self.root_tag).get("name", "")

    def by_id(self) -> dict[int, Entity]:
        """Return the entities keyed by ID."""
        return {e.id: e for e in self.entities if e.id is not None}

    def max_id(self) -> int:
        """Return the highest entity ID."""
        return max((e.id for e in self.entities if e.id is not None), default=0)


def parse_sub(text: str) -> SubDoc:
    """Split a decompressed ``.sub`` into root tag and top-level entities."""
    depth = 0
    stack: list[str] = []
    root_tag = ""
    entities: list[Entity] = []
    open_start = 0
    open_kind = ""
    body_end = -1
    for m in _TAG.finditer(text):
        closing, name, _, selfclose = m.group(1), m.group(2), m.group(3), m.group(4)
        if name is None:
            continue
        if closing:
            if not stack or stack[-1] != name:
                raise BuildError(f"unbalanced </{name}> at {m.start()}")
            stack.pop()
            depth -= 1
            if depth == 1:
                entities.append(_entity(text, open_kind, open_start, m.end()))
            elif depth == 0:
                body_end = m.start()
            continue
        if depth == 0:
            if root_tag:
                raise BuildError("more than one root element")
            root_tag = m.group(0)
        elif depth == 1:
            open_start, open_kind = m.start(), name
            if selfclose:
                entities.append(_entity(text, name, m.start(), m.end()))
        if not selfclose:
            stack.append(name)
            depth += 1
    if not root_tag or body_end < 0 or stack:
        raise BuildError("not a complete submarine document")
    if not root_tag.startswith("<Submarine "):
        raise BuildError("root element is not <Submarine>")
    return SubDoc(text, root_tag, tuple(entities), body_end)


def _entity(text: str, kind: str, start: int, end: int) -> Entity:
    chunk = text[start:end]
    return Entity(kind, chunk, start, end, parse_attrs(chunk[: chunk.index(">") + 1]))


def read_sub(path: Path) -> str:
    """Return the decompressed text of a ``.sub`` file."""
    try:
        with gzip.open(path, "rb") as f:
            data = f.read()
    except (OSError, EOFError) as err:
        raise BuildError(f"cannot read {path.name}: {err}") from err
    return data.decode("utf-8-sig")


def compress_sub(text: str) -> bytes:
    """Return ``text`` gzip-compressed with a fixed timestamp, so builds repeat."""
    return gzip.compress(text.encode("utf-8"), compresslevel=9, mtime=0)


def set_attr(start_tag: str, name: str, value: str) -> str:
    """Return ``start_tag`` with attribute ``name`` set to ``value``."""
    pattern = re.compile(rf'(\s{re.escape(name)}=)"[^"]*"')
    if not pattern.search(start_tag):
        raise BuildError(f"attribute {name} missing in {start_tag[:80]}")
    return pattern.sub(lambda m: m.group(1) + quoteattr(value), start_tag, count=1)


def entity_bounds(doc: SubDoc) -> tuple[Rect, Rect]:
    """Return ``(Bounds, HullBounds)`` as PurchasableOutpostModulePrefab.FindGaps does."""
    rects: list[Rect] = []
    hulls: list[Rect] = []
    for e in doc.entities:
        r = e.rect
        if r is None or r == Rect(0, 0, 0, 0):
            continue
        rects.append(r)
        if e.kind == "Hull":
            hulls.append(r)
    if not hulls:
        raise BuildError("module has no hulls")

    def box(rs: Sequence[Rect]) -> Rect:
        x0 = min(r.x for r in rs)
        y0 = min(r.bottom for r in rs)
        x1 = max(r.right for r in rs)
        y1 = max(r.top for r in rs)
        return Rect(x0, y1, x1 - x0, y1 - y0)

    return box(rects), box(hulls)


# ---------------------------------------------------------------------------
# game data


@dataclass(frozen=True)
class ConnectionSpec:
    """A connection on an item's connection panel."""

    name: str
    is_output: bool
    max_wires: int


@dataclass(frozen=True)
class ItemPrefab:
    """The parts of an item prefab the checks use."""

    identifier: str
    tags: frozenset[str]
    base_price: int | None
    connections: Mapping[str, ConnectionSpec]
    containable: frozenset[str]
    has_container: bool


@dataclass(frozen=True)
class CatalogEntry:
    """A ``CatalogItem`` from the DLC catalogue."""

    identifier: str
    cost: int
    resources: tuple[tuple[str, int], ...]
    attaches_to_floor: bool


@dataclass(frozen=True)
class GameData:
    """Prefabs read from the installed game and DLC."""

    items: Mapping[str, ItemPrefab]
    solid_structures: frozenset[str]
    stairs: Mapping[str, str]
    catalog: Mapping[str, CatalogEntry]
    module_prefabs: Mapping[str, ET.Element]
    game_version: str
    # Every PreferredContainer primary/secondary tag and every ContainerTags.xml tag.
    container_tags: frozenset[str] = frozenset()
    # The name each buildable bare module shows in the build menu, by prefab identifier.
    module_names: Mapping[str, str] = field(default_factory=dict)

    def loot_tags(self, identifier: str) -> frozenset[str]:
        """Return the saved tags an added container of ``identifier`` must not keep."""
        prefab = self.items.get(identifier.lower())
        own = prefab.tags if prefab is not None else frozenset()
        return (self.container_tags | {LOOT_TAG}) - own

    def category(self, bare_prefab: str) -> str:
        """Return the build-menu category of a bare module prefab, lower case."""
        entry = self.module_prefabs.get(bare_prefab.lower())
        return (entry.get("category", "") if entry is not None else "").lower()

    def base_price(self, identifier: str) -> int:
        """Return an item's vanilla base price, failing if it has none.

        A catalogue resource may name a tag (``electricalwire``): any item with
        that tag pays it, so the cheapest such item sets the price.
        """
        key = identifier.lower()
        prefab = self.items.get(key)
        if prefab is not None and prefab.base_price is not None:
            return prefab.base_price
        tagged = [p.base_price for p in self.items.values() if key in p.tags and p.base_price]
        if prefab is None and tagged:
            return min(tagged)
        raise BuildError(f"no base price for {identifier}")

    def catalog_price(self, identifier: str) -> int:
        """Return the catalogue cost plus its resources at their base prices."""
        entry = self.catalog[identifier.lower()]
        return entry.cost + sum(n * self.base_price(item) for item, n in entry.resources)


def _xml(path: Path) -> ET.Element:
    try:
        return ET.parse(path).getroot()
    except (OSError, ET.ParseError) as err:
        raise BuildError(f"cannot read {path}: {err}") from err


def _ci(element: ET.Element, name: str) -> str | None:
    lowered = name.lower()
    for k, v in element.attrib.items():
        if k.lower() == lowered:
            return v
    return None


def _children(element: ET.Element, tag: str) -> list[ET.Element]:
    return [c for c in element if c.tag.lower() == tag.lower()]


def _package_files(game: Path, package: Path, kinds: Iterable[str]) -> list[Path]:
    root = _xml(game / package)
    base = (game / package).parent if package.name == "filelist.xml" else game
    wanted = {k.lower() for k in kinds}
    out: list[Path] = []
    for child in root:
        file = child.get("file")
        if child.tag.lower() in wanted and file:
            out.append(base / file.replace("%ModDir%/", "").replace("%ModDir%", ""))
    return out


def _prefab_elements(root: ET.Element) -> Iterable[ET.Element]:
    if root.tag.lower() == "item" and root.get("identifier") is not None:
        yield root  # a file holding a single item, such as ladder.xml
        return
    for child in root:
        if child.tag.lower() == "override":
            yield from _prefab_elements(child)
        elif child.get("identifier") is not None:
            yield child


def require_install(game: Path) -> None:
    """Raise BuildError unless ``game`` is a Barotrauma install with Home & Harbor."""
    if not (game / VANILLA_PACKAGE).is_file():
        raise BuildError(f"{game} is not a Barotrauma install (Vanilla.xml missing)")
    if not (game / DLC_DIR / "filelist.xml").is_file():
        raise BuildError(f"Home & Harbor is not installed in {game}")


def load_game(game: Path) -> GameData:
    """Read the item, structure, catalogue and module prefabs from the install."""
    require_install(game)
    dlc_list = DLC_DIR / "filelist.xml"
    raw: dict[str, ET.Element] = {}
    for package in (VANILLA_PACKAGE, dlc_list):
        for path in _package_files(game, package, ["Item"]):
            for el in _prefab_elements(_xml(path)):
                raw[el.get("identifier", "").lower()] = el
    items = {ident: _item_prefab(ident, raw) for ident in raw}
    solid: set[str] = set()
    stairs: dict[str, str] = {}
    for package in (VANILLA_PACKAGE, dlc_list):
        for path in _package_files(game, package, ["Structure"]):
            for el in _prefab_elements(_xml(path)):
                ident = el.get("identifier", "").lower()
                if (_ci(el, "body") or "").lower() == "true":
                    solid.add(ident)
                direction = _ci(el, "stairdirection")
                if direction:
                    stairs[ident] = direction.lower()
    catalog = load_catalog(_xml(game / CATALOG_FILE))
    modules = {
        el.get("identifier", "").lower(): el
        for el in _xml(game / MODULE_PREFAB_FILE)
        if el.tag == "PurchasableOutpostModule"
    }
    version = _xml(game / dlc_list).get("gameversion", "")
    container_tags: set[str] = set()
    for package in (VANILLA_PACKAGE, dlc_list):
        for path in _package_files(game, package, ["Item"]):
            for el in _xml(path).iter():
                if el.tag.lower() == "preferredcontainer":
                    for attr in ("primary", "secondary"):
                        container_tags.update(_split_tags(_ci(el, attr) or ""))
        for path in _package_files(game, package, ["ContainerTag"]):
            container_tags.update(
                _split_tags(",".join(c.get("identifier", "") for c in _xml(path)))
            )
    names = load_module_names(game, modules)
    return GameData(
        items, frozenset(solid), stairs, catalog, modules, version, frozenset(container_tags), names
    )


def _split_tags(text: str) -> set[str]:
    return {t.strip().lower() for t in text.split(",") if t.strip()}


def load_module_names(game: Path, modules: Mapping[str, ET.Element]) -> dict[str, str]:
    """Return the English build-menu name of every sold DLC module, by prefab identifier.

    As PurchasableOutpostModulePrefab.DisplayName: the prefab's ``name`` text tag,
    else ``Submarine.Name.<root name of the module file>``.  Only modules whose
    file is in the DLC (``%ModDir%``) are buildable bare modules; a module whose
    name has no English text is left out.
    """
    texts: dict[str, str] = {}
    for package in (VANILLA_PACKAGE, DLC_DIR / "filelist.xml"):
        for path in _package_files(game, package, ["Text"]):
            if "english" not in path.as_posix().lower():
                continue
            for el in _xml(path):
                texts.setdefault(el.tag.lower(), (el.text or "").strip())
    out: dict[str, str] = {}
    for ident, el in modules.items():
        modulefile = el.get("modulefile", "")
        sold = (_ci(el, "sold") or "true").strip().lower() != "false"
        if not sold or not modulefile.startswith("%ModDir%"):
            continue
        tag = el.get("name", "")
        if not tag:
            path = game / DLC_DIR / modulefile.replace("%ModDir%/", "")
            m = re.search(r'<Submarine [^>]*?\bname="([^"]*)"', read_sub(path))
            tag = f"submarine.name.{m.group(1) if m else path.stem}"
        name = texts.get(tag.lower(), "")
        if name:
            out[ident] = name
    return out


def _item_prefab(ident: str, raw: Mapping[str, ET.Element]) -> ItemPrefab:
    chain: list[ET.Element] = []
    el: ET.Element | None = raw[ident]
    while el is not None and len(chain) < 8:
        chain.append(el)
        base = _ci(el, "variantof")
        el = raw.get(base.lower()) if base else None

    def first(get: Callable[[ET.Element], object | None]) -> object | None:
        for link in chain:
            value = get(link)
            if value is not None:
                return value
        return None

    tags = first(lambda e: _ci(e, "tags"))
    price_el = first(lambda e: next(iter(_children(e, "Price")), None))
    price = None
    if isinstance(price_el, ET.Element):
        value = _ci(price_el, "baseprice")
        price = int(float(value)) if value is not None else None
    panel = first(lambda e: next(iter(_children(e, "ConnectionPanel")), None))
    connections: dict[str, ConnectionSpec] = {}
    if isinstance(panel, ET.Element):
        for c in panel:
            if c.tag.lower() in ("input", "output") and c.get("name"):
                name = c.get("name", "")
                maxwires = int(_ci(c, "maxwires") or 5)
                connections[name] = ConnectionSpec(name, c.tag.lower() == "output", maxwires)
    container = first(lambda e: next(iter(_children(e, "ItemContainer")), None))
    containable: set[str] = set()
    if isinstance(container, ET.Element):
        for c in _children(container, "Containable"):
            containable.update(
                t.strip().lower() for t in (_ci(c, "items") or "").split(",") if t.strip()
            )
    return ItemPrefab(
        ident,
        frozenset(t.strip().lower() for t in str(tags or "").split(",") if t.strip()),
        price,
        connections,
        frozenset(containable),
        isinstance(container, ET.Element),
    )


def load_catalog(root: ET.Element) -> dict[str, CatalogEntry]:
    """Return the catalogue entries, failing on conflicting duplicates."""
    out: dict[str, CatalogEntry] = {}
    for el in root.iter():
        if el.tag != "CatalogItem" or el.get("identifier") is None:
            continue
        ident = el.get("identifier", "").lower()
        resources = tuple(
            (c.get("item", "").lower(), int(c.get("amount", "1")))
            for c in el
            if c.tag.lower() in ("resourcecost", "requireditem")
        )
        entry = CatalogEntry(
            ident,
            int(_ci(el, "cost") or 0),
            resources,
            (_ci(el, "attachestofloor") or "").lower() == "true",
        )
        if ident in out and (out[ident].cost, out[ident].resources) != (
            entry.cost,
            entry.resources,
        ):
            raise BuildError(f"catalogue lists {ident} twice with different costs")
        out.setdefault(ident, entry)
    return out


# ---------------------------------------------------------------------------
# placement tables


@dataclass(frozen=True)
class PieceSpec:
    """One piece of furniture to add, from a vanilla module or a template."""

    key: str
    mount: str
    source: str | None = None
    source_id: int | None = None
    template: str | None = None
    dx: int | None = None
    dy: int | None = None
    x: int | None = None
    bottom: int | None = None
    empty: bool = False
    drop_layer: bool = False
    fixed: bool = False  # never gets the detachable tag, so no catalogue can pick it up


@dataclass(frozen=True)
class WireEnd:
    """One end of an added wire: a bare entity ID or a piece key, and a connection."""

    connection: str
    entity: int | None = None
    piece: str | None = None


@dataclass(frozen=True)
class WireSpec:
    """An added wire, copied from a bare wire and re-routed."""

    key: str
    template_id: int
    start: WireEnd
    end: WireEnd
    nodes: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class RerouteSpec:
    """A bare wire whose end moves from a bare entity to an added piece."""

    wire_id: int
    old: WireEnd
    new: WireEnd
    nodes: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class ReservedArea:
    """Floor space that no piece may occupy, except the bare entities in ``ignore``."""

    label: str
    rect: Rect
    ignore: Mapping[int, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Layout:
    """A placement table: which bare module, and what to add to it."""

    key: str
    display_name: str
    description: str
    bare_file: str
    bare_prefab: str
    output: str
    sources: Mapping[str, str]
    templates: Mapping[str, str]
    pieces: tuple[PieceSpec, ...]
    wires: tuple[WireSpec, ...] = ()
    exceptions: Mapping[int, str] = field(default_factory=dict)
    reserved: tuple[ReservedArea, ...] = ()
    reroutes: tuple[RerouteSpec, ...] = ()
    summary: str = ""  # the README table's "Furniture added" cell

    @property
    def identifier(self) -> str:
        """Return the new prefab identifier."""
        return IDENTIFIER_PREFIX + self.bare_prefab

    @property
    def name_tag(self) -> str:
        """Return the text tag of the display name."""
        return TEXT_TAG.format(key=self.key, part="name")

    @property
    def description_tag(self) -> str:
        """Return the text tag of the description."""
        return TEXT_TAG.format(key=self.key, part="description")


def _req(table: Mapping[str, object], key: str, kind: type, where: str) -> object:
    value = table.get(key)
    if not isinstance(value, kind) or isinstance(value, bool) and kind is int:
        raise BuildError(f"{where}: '{key}' must be a {kind.__name__}")
    return value


def _opt_int(table: Mapping[str, object], key: str, where: str) -> int | None:
    value = table.get(key)
    if value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        raise BuildError(f"{where}: '{key}' must be an integer")
    return value


def _opt_bool(table: Mapping[str, object], key: str, where: str) -> bool:
    value = table.get(key, False)
    if not isinstance(value, bool):
        raise BuildError(f"{where}: '{key}' must be true or false")
    return value


# The keys each level of a placement table may use; any other key is a typo.
LAYOUT_KEYS = frozenset(
    {
        "key",
        "display_name",
        "description",
        "bare_file",
        "bare_prefab",
        "output",
        "sources",
        "templates",
        "pieces",
        "wires",
        "reroutes",
        "exceptions",
        "reserved",
        "summary",
    }
)
PIECE_KEYS = frozenset(
    {"key", "source", "id", "template", "mount", "dx", "dy", "x", "bottom"}
    | {"empty", "drop_layer", "fixed"}
)
WIRE_KEYS = frozenset({"key", "template", "from", "to", "nodes"})
WIRE_END_KEYS = frozenset({"connection", "entity", "piece"})
REROUTE_KEYS = frozenset({"wire", "from", "to", "nodes"})
EXCEPTION_KEYS = frozenset({"id", "reason"})
RESERVED_KEYS = frozenset({"label", "rect", "ignore"})


def _known_keys(table: Mapping[str, object], allowed: frozenset[str], where: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise BuildError(f"{where}: unknown keys {unknown}")


def parse_layout(data: Mapping[str, object], where: str) -> Layout:
    """Return the layout described by a placement table.

    Raises BuildError for a missing or mistyped value and for any key a table
    level does not know.
    """
    _known_keys(data, LAYOUT_KEYS, where)
    pieces: list[PieceSpec] = []
    raw_pieces = data.get("pieces", [])
    if not isinstance(raw_pieces, list):
        raise BuildError(f"{where}: pieces must be a list")
    for n, p in enumerate(raw_pieces):
        if not isinstance(p, dict):
            raise BuildError(f"{where}: piece {n} is not a table")
        pw = f"{where} piece {n}"
        _known_keys(p, PIECE_KEYS, pw)
        mount = str(_req(p, "mount", str, pw))
        if mount not in ("floor", "wall"):
            raise BuildError(f"{pw}: mount must be floor or wall")
        piece = PieceSpec(
            key=str(p.get("key", f"p{n}")),
            mount=mount,
            source=str(p["source"]) if "source" in p else None,
            source_id=_opt_int(p, "id", pw),
            template=str(p["template"]) if "template" in p else None,
            dx=_opt_int(p, "dx", pw),
            dy=_opt_int(p, "dy", pw),
            x=_opt_int(p, "x", pw),
            bottom=_opt_int(p, "bottom", pw),
            empty=_opt_bool(p, "empty", pw),
            drop_layer=_opt_bool(p, "drop_layer", pw),
            fixed=_opt_bool(p, "fixed", pw),
        )
        if (piece.source is None) == (piece.template is None):
            raise BuildError(f"{pw}: give exactly one of source or template")
        if piece.source is not None and piece.source_id is None:
            raise BuildError(f"{pw}: a sourced piece needs an id")
        moved = piece.dx is not None and piece.dy is not None
        placed = piece.x is not None and piece.bottom is not None
        if moved == placed:
            raise BuildError(f"{pw}: give either dx and dy, or x and bottom")
        pieces.append(piece)
    keys = Counter(p.key for p in pieces)
    if dupes := [k for k, n in keys.items() if n > 1]:
        raise BuildError(f"{where}: duplicate piece keys {dupes}")
    wires: list[WireSpec] = []
    for n, w in enumerate(_list(data, "wires", where)):
        ww = f"{where} wire {n}"
        _known_keys(w, WIRE_KEYS, ww)
        wires.append(
            WireSpec(
                key=str(w.get("key", f"w{n}")),
                template_id=int(str(_req(w, "template", int, ww))),
                start=_wire_end(w.get("from"), ww),
                end=_wire_end(w.get("to"), ww),
                nodes=_nodes(w, ww),
            )
        )
    reroutes: list[RerouteSpec] = []
    for n, r in enumerate(_list(data, "reroutes", where)):
        rw = f"{where} reroute {n}"
        _known_keys(r, REROUTE_KEYS, rw)
        reroute = RerouteSpec(
            wire_id=int(str(_req(r, "wire", int, rw))),
            old=_wire_end(r.get("from"), rw),
            new=_wire_end(r.get("to"), rw),
            nodes=_nodes(r, rw),
        )
        if reroute.old.entity is None or reroute.new.piece is None:
            raise BuildError(f"{rw}: a reroute moves a wire from a bare entity to a piece")
        reroutes.append(reroute)
    exceptions: dict[int, str] = {}
    for n, x in enumerate(_list(data, "exceptions", where)):
        xw = f"{where} exception {n}"
        _known_keys(x, EXCEPTION_KEYS, xw)
        exceptions[int(str(_req(x, "id", int, xw)))] = str(_req(x, "reason", str, xw))
    reserved: list[ReservedArea] = []
    for n, r in enumerate(_list(data, "reserved", where)):
        aw = f"{where} reserved {n}"
        _known_keys(r, RESERVED_KEYS, aw)
        ignore: dict[int, str] = {}
        for i in _list(r, "ignore", aw):
            _known_keys(i, EXCEPTION_KEYS, f"{aw} ignore")
            ignore[int(str(_req(i, "id", int, aw)))] = str(_req(i, "reason", str, aw))
        reserved.append(
            ReservedArea(
                str(_req(r, "label", str, aw)), Rect.parse(str(_req(r, "rect", str, aw))), ignore
            )
        )
    sources = data.get("sources", {})
    templates = data.get("templates", {})
    if not isinstance(sources, dict) or not isinstance(templates, dict):
        raise BuildError(f"{where}: sources and templates must be tables")
    return Layout(
        key=str(_req(data, "key", str, where)),
        display_name=str(_req(data, "display_name", str, where)),
        description=str(_req(data, "description", str, where)),
        bare_file=str(_req(data, "bare_file", str, where)),
        bare_prefab=str(_req(data, "bare_prefab", str, where)).lower(),
        output=str(_req(data, "output", str, where)),
        sources={str(k): str(v) for k, v in sources.items()},
        templates={str(k): str(v) for k, v in templates.items()},
        pieces=tuple(pieces),
        wires=tuple(wires),
        exceptions=exceptions,
        reserved=tuple(reserved),
        reroutes=tuple(reroutes),
        summary=str(data.get("summary", "")),
    )


def _nodes(table: Mapping[str, object], where: str) -> tuple[tuple[float, float], ...]:
    nodes = _req(table, "nodes", list, where)
    assert isinstance(nodes, list)
    out: list[tuple[float, float]] = []
    for n, node in enumerate(nodes):
        if (
            not isinstance(node, list)
            or len(node) != 2
            or not all(isinstance(v, int | float) and not isinstance(v, bool) for v in node)
        ):
            raise BuildError(f"{where}: node {n} must be [x, y], not {node!r}")
        out.append((float(node[0]), float(node[1])))
    return tuple(out)


def _list(data: Mapping[str, object], key: str, where: str) -> list[Mapping[str, object]]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise BuildError(f"{where}: {key} must be a list of tables")
    return value


def _wire_end(value: object, where: str) -> WireEnd:
    if not isinstance(value, dict):
        raise BuildError(f"{where}: wire ends must be tables")
    _known_keys(value, WIRE_END_KEYS, f"{where} end")
    end = WireEnd(
        connection=str(_req(value, "connection", str, where)),
        entity=_opt_int(value, "entity", where),
        piece=str(value["piece"]) if "piece" in value else None,
    )
    if (end.entity is None) == (end.piece is None):
        raise BuildError(f"{where}: a wire end names an entity or a piece")
    return end


def load_layouts(folder: Path = LAYOUT_DIR) -> list[Layout]:
    """Return every placement table in ``folder``, in file-name order."""
    out = []
    for path in sorted(folder.glob("*.toml")):
        with path.open("rb") as f:
            data = tomllib.load(f)
        out.append(parse_layout(data, path.name))
    if not out:
        raise BuildError("no placement tables found")
    return out


# ---------------------------------------------------------------------------
# building


@dataclass(frozen=True)
class AddedEntity:
    """An entity the generator appended, with the table entry it came from."""

    key: str
    entity_id: int
    is_wire: bool


@dataclass(frozen=True)
class BuiltModule:
    """A furnished module in memory."""

    layout: Layout
    text: str
    added: tuple[AddedEntity, ...]
    price: int
    price_lines: tuple[tuple[str, int, int], ...]


def _crlf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\n", CRLF).strip()


def _add_link(text: str, connection: str, wire_id: int, end: int, where: str) -> str:
    """Return item text with a wire link added to the named connection.

    ``where`` names the layout, wire and item for error messages.  Raises
    BuildError when the connection is missing or its element is not closed.
    """
    pattern = re.compile(
        rf'( *)<(input|output) name="{re.escape(connection)}"(\s*/>|>)(.*?)(?:</\2>)?(?=\r?\n)',
        re.S,
    )
    m = pattern.search(text)
    if m is None:
        raise BuildError(f"{where}: connection {connection} not found")
    indent, kind, close = m.group(1), m.group(2), m.group(3)
    link = f'{indent}  <link w="{wire_id}" i="{end}" />'
    if close.strip() == "/>":
        new = f'{indent}<{kind} name="{connection}">{CRLF}{link}{CRLF}{indent}</{kind}>'
        return text[: m.start()] + new + text[m.end() :]
    try:
        close_at = text.index(f"</{kind}>", m.end(3))
        line_start = text.rindex(CRLF, 0, close_at)
    except ValueError as err:
        raise BuildError(f"{where}: connection {connection} is not closed on its own line") from err
    return text[:line_start] + CRLF + link + text[line_start:]


def _remove_link(text: str, connection: str, wire_id: int, where: str) -> tuple[str, int]:
    """Return item text without one wire link on the named connection, and that link's end.

    ``where`` names the layout, wire and item for error messages.  Raises
    BuildError when the connection has no link to the wire.
    """
    m = re.search(rf'<(input|output) name="{re.escape(connection)}">(.*?)</\1>', text, re.S)
    if m is None:
        raise BuildError(f"{where}: connection {connection} has no links")
    link = re.search(rf'\r\n *<link w="{wire_id}" i="(\d)" />', m.group(2))
    if link is None:
        raise BuildError(f"{where}: connection {connection} has no link to wire {wire_id}")
    start, end = m.start(2) + link.start(), m.start(2) + link.end()
    return text[:start] + text[end:], int(link.group(1))


def _set_nodes(text: str, nodes: Sequence[tuple[float, float]], where: str) -> str:
    value = ";".join(f"{x:g};{y:g}" for x, y in nodes)
    out, n = re.subn(r'nodes="[^"]*"', f'nodes="{value}"', text, count=1)
    if n != 1:
        raise BuildError(f"{where}: wire has no nodes")
    return out


def furnish(
    layout: Layout, bare_text: str, sources: Mapping[str, str], game: GameData
) -> BuiltModule:
    """Return the furnished module built from the bare module and the sources."""
    bare = parse_sub(bare_text)
    docs = {k: parse_sub(t) for k, t in sources.items()}
    next_id = bare.max_id() + 1
    piece_ids: dict[str, int] = {}
    source_ids: dict[tuple[str, int], int] = {}
    for p in layout.pieces:
        piece_ids[p.key] = next_id
        if p.source is not None and p.source_id is not None:
            source_ids[(p.source, p.source_id)] = next_id
        next_id += 1
    wire_ids = {}
    for w in layout.wires:
        wire_ids[w.key] = next_id
        next_id += 1

    texts: dict[str, str] = {}
    for p in layout.pieces:
        texts[p.key] = _piece_text(p, piece_ids[p.key], docs, source_ids, layout, game)

    bare_by_id = bare.by_id()
    bare_texts: dict[int, str] = {}
    wire_texts: list[str] = []
    for w in layout.wires:
        tmpl = bare_by_id.get(w.template_id)
        if tmpl is None or not tmpl.is_wire():
            raise BuildError(f"{layout.key}: wire template {w.template_id} is not a bare wire")
        wid = wire_ids[w.key]
        head = set_attr(tmpl.start_tag, "ID", str(wid))
        body = _set_nodes(tmpl.text[len(tmpl.start_tag) :], w.nodes, layout.key)
        wire_texts.append(head + body)
        for end_no, end in enumerate((w.start, w.end)):
            if end.piece is not None:
                if end.piece not in texts:
                    raise BuildError(f"{layout.key}: wire {w.key} names unknown piece {end.piece}")
                where = f"{layout.key}: wire {w.key} at piece {end.piece}"
                texts[end.piece] = _add_link(texts[end.piece], end.connection, wid, end_no, where)
            else:
                assert end.entity is not None
                if end.entity not in layout.exceptions:
                    raise BuildError(
                        f"{layout.key}: bare entity {end.entity} gains a wire but is "
                        "not listed under exceptions"
                    )
                current = bare_texts.get(end.entity)
                if current is None:
                    if end.entity not in bare_by_id:
                        raise BuildError(f"{layout.key}: no bare entity {end.entity}")
                    current = bare_by_id[end.entity].text
                where = f"{layout.key}: wire {w.key} at bare entity {end.entity}"
                bare_texts[end.entity] = _add_link(current, end.connection, wid, end_no, where)
    for r in layout.reroutes:
        assert r.old.entity is not None and r.new.piece is not None
        where = f"{layout.key}: reroute of wire {r.wire_id}"
        for changed in (r.wire_id, r.old.entity):
            if changed not in layout.exceptions:
                raise BuildError(f"{where}: {changed} is not listed under exceptions")
        wire = bare_by_id.get(r.wire_id)
        if wire is None or not wire.is_wire() or r.old.entity not in bare_by_id:
            raise BuildError(f"{where}: no such bare wire and entity")
        if r.new.piece not in texts:
            raise BuildError(f"{where}: unknown piece {r.new.piece}")
        current = bare_texts.get(r.old.entity, bare_by_id[r.old.entity].text)
        bare_texts[r.old.entity], end_no = _remove_link(
            current, r.old.connection, r.wire_id, f"{where} at bare entity {r.old.entity}"
        )
        texts[r.new.piece] = _add_link(
            texts[r.new.piece],
            r.new.connection,
            r.wire_id,
            end_no,
            f"{where} at piece {r.new.piece}",
        )
        bare_texts[r.wire_id] = _set_nodes(bare_texts.get(r.wire_id, wire.text), r.nodes, where)
    unused = set(layout.exceptions) - set(bare_texts)
    if unused:
        raise BuildError(f"{layout.key}: exceptions {sorted(unused)} are never changed")

    out: list[str] = []
    pos = 0
    for e in bare.entities:
        if e.id in bare_texts:
            out.append(bare.text[pos : e.start])
            out.append(bare_texts[e.id])
            pos = e.end
    last = bare.entities[-1].end
    out.append(bare.text[pos:last])
    keyed = [(f"piece {p.key}", texts[p.key]) for p in layout.pieces]
    keyed += [(f"wire {w.key}", t) for w, t in zip(layout.wires, wire_texts, strict=True)]
    for what, text in keyed:
        try:
            ET.fromstring(text)
        except ET.ParseError as err:
            raise BuildError(f"{layout.key}: {what} is not well-formed XML: {err}") from err
        out.append(CRLF + "  " + text)
    out.append(bare.text[last:])
    added = tuple(AddedEntity(p.key, piece_ids[p.key], False) for p in layout.pieces)
    added += tuple(AddedEntity(w.key, wire_ids[w.key], True) for w in layout.wires)
    built_text = "".join(out)
    price, lines = module_price(layout, parse_sub(built_text), game)
    return BuiltModule(layout, built_text, added, price, lines)


def _piece_text(
    p: PieceSpec,
    new_id: int,
    docs: Mapping[str, SubDoc],
    source_ids: Mapping[tuple[str, int], int],
    layout: Layout,
    game: GameData,
) -> str:
    where = f"{layout.key} piece {p.key}"
    if p.template is not None:
        if p.template not in layout.templates:
            raise BuildError(f"{where}: unknown template {p.template}")
        text = _crlf(layout.templates[p.template])
        rect = Rect.parse(parse_attrs(text[: text.index(">") + 1])["rect"])
    else:
        assert p.source is not None and p.source_id is not None
        doc = docs.get(p.source)
        if doc is None:
            raise BuildError(f"{where}: unknown source {p.source}")
        src = doc.by_id().get(p.source_id)
        if src is None or src.kind not in ("Item", "Structure") or src.rect is None:
            raise BuildError(f"{where}: {p.source} has no item {p.source_id}")
        text = src.text
        rect = src.rect
    head = text[: text.index(">") + 1]
    attrs = parse_attrs(head)
    if "linked" in attrs or "<link " in text:
        raise BuildError(f"{where}: copied pieces must not carry links or wires")
    layers = [k for k in attrs if k.lower() == "layer"]
    if layers and attrs[layers[0]].strip().lower() not in FACTION_LAYERS | {""}:
        raise BuildError(f"{where}: piece is on event layer {attrs[layers[0]]}")
    if layers and not p.drop_layer:
        raise BuildError(f"{where}: piece is on layer {attrs[layers[0]]}; set drop_layer")
    for name in layers:
        head = re.sub(rf'\s{name}="[^"]*"', "", head, count=1)
    if p.dx is not None and p.dy is not None:
        rect = rect.moved(p.dx, p.dy)
    elif p.x is not None and p.bottom is not None:
        rect = Rect(p.x, p.bottom + rect.h, rect.w, rect.h)
    head = set_attr(head, "ID", str(new_id))
    head = set_attr(head, "rect", rect.text())
    ident = attrs.get("identifier", "").lower()
    body = text[len(text[: text.index(">") + 1]) :]
    if text.startswith("<Item "):
        sellable = ident in game.catalog or p.fixed
        if sellable and "Tags" not in attrs:
            raise BuildError(f"{where}: item has no Tags attribute")
        tags = [t for t in attrs.get("Tags", "").split(",") if t]
        prefab = game.items.get(ident)
        container = "<ItemContainer " in body or (prefab is not None and prefab.has_container)
        drop = set(game.loot_tags(ident)) if container else {LOOT_TAG}
        if p.fixed:  # a fixed piece drops the tag, so no catalogue can pick it up
            drop.add(DETACHABLE)
        if prefab is not None:
            drop |= _split_tags(attrs.get("Tags", "")) - prefab.tags - KEPT_SAVED_TAGS
        kept = [t for t in tags if t.strip().lower() not in drop]
        if sellable and not p.fixed and DETACHABLE not in (t.strip().lower() for t in kept):
            kept.append(DETACHABLE)
        if kept != tags:
            head = set_attr(head, "Tags", ",".join(kept))

    def remap(m: re.Match[str]) -> str:
        ids = m.group(1)
        if p.empty:
            return 'contained=""'

        def one(q: re.Match[str]) -> str:
            assert p.source is not None
            new = source_ids.get((p.source, int(q.group(0))))
            if new is None:
                raise BuildError(f"{where}: contains item {q.group(0)} not in the table")
            return str(new)

        return f'contained="{re.sub(r"\d+", one, ids)}"'

    body = re.sub(r'contained="([^"]*)"', remap, body)
    if p.empty:  # an emptied planter also loses its saved water and fertilizer
        body = re.sub(r"<Planter [^>]*>", _clean_planter, body)
    body, n = re.subn(r'AutoFill="[^"]*"', 'AutoFill="False"', body)
    if ident in EMPTY_LOCKERS:
        if not p.empty:
            raise BuildError(f"{where}: storage must be built empty (empty = true)")
        if n == 0:
            raise BuildError(f"{where}: storage has no AutoFill attribute to switch off")
    return head + body


def _clean_planter(m: re.Match[str]) -> str:
    tag = m.group(0)
    for attr in ("CurrentWater", "Fertilizer"):
        tag = re.sub(rf'(\s{attr}=)"[^"]*"', r'\1"0"', tag)
    return tag


def module_price(
    layout: Layout, doc: SubDoc, game: GameData
) -> tuple[int, tuple[tuple[str, int, int], ...]]:
    """Return the furnished price and its lines ``(identifier, count, each)``.

    Raises BuildError when the bare prefab is missing or has no price.
    """
    bare_price = bare_module_price(layout, game)
    counts: Counter[str] = Counter()
    first_new = _first_new_index(layout, doc)
    for e in doc.entities[first_new:]:
        if e.kind == "Item" and e.ident in game.catalog:
            counts[e.ident] += 1
    lines = tuple((i, n, game.catalog_price(i)) for i, n in sorted(counts.items()))
    return bare_price + sum(n * each for _, n, each in lines), lines


def bare_module_price(layout: Layout, game: GameData) -> int:
    """Return the bare prefab's price, failing if the prefab or its price is missing."""
    bare_entry = game.module_prefabs.get(layout.bare_prefab)
    if bare_entry is None:
        raise BuildError(f"no bare prefab {layout.bare_prefab}")
    price = bare_entry.get("price")
    if price is None or not re.fullmatch(r"\s*[0-9]+\s*", price):
        raise BuildError(f"bare prefab {layout.bare_prefab} has no price")
    return int(price)


def _first_new_index(layout: Layout, doc: SubDoc) -> int:
    return len(doc.entities) - len(layout.pieces) - len(layout.wires)


# ---------------------------------------------------------------------------
# generated text files


def prefab_xml(modules: Sequence[BuiltModule], game: GameData) -> str:
    """Return the purchasable-module prefab file for the built modules."""
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        "<!-- Generated by tools/build_modules.py from the installed Home & Harbor"
        " files. Do not edit by hand. -->",
        "<PurchasableOutpostModules>",
    ]
    for m in modules:
        bare = game.module_prefabs[m.layout.bare_prefab]
        attrs: list[tuple[str, str]] = [
            ("identifier", m.layout.identifier),
            ("name", m.layout.name_tag),
            ("description", m.layout.description_tag),
        ]
        attrs += [(k, v) for k, v in bare.attrib.items() if k not in OWN_PREFAB_ATTRS]
        attrs += [
            ("modulefile", f"%ModDir%/Map/{m.layout.output}"),
            ("price", str(m.price)),
        ]
        lines.append(
            "  <PurchasableOutpostModule " + " ".join(f"{k}={quoteattr(v)}" for k, v in attrs) + ">"
        )
        for child in bare:
            child_attrs = " ".join(f"{k}={quoteattr(v)}" for k, v in child.attrib.items())
            lines.append(f"    <{child.tag} {child_attrs} />")
        lines.append("  </PurchasableOutpostModule>")
    lines.append("</PurchasableOutpostModules>")
    return "\n".join(lines) + "\n"


def text_xml(layouts: Sequence[Layout]) -> str:
    """Return the English text file for the layouts."""
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<infotexts language="English" nowhitespace="false" translatedname="English">',
    ]
    for lay in layouts:
        for tag, value in (
            (lay.name_tag, lay.display_name),
            (lay.description_tag, lay.description),
        ):
            lines.append(f"  <{tag}>{escape(value)}</{tag}>")
    lines.append("</infotexts>")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# checks


@dataclass(frozen=True)
class ModuleContext:
    """Everything one module's checks look at."""

    layout: Layout
    bare: SubDoc
    furnished: SubDoc
    game: GameData
    prefab_root: ET.Element
    texts: ET.Element

    @property
    def added(self) -> tuple[Entity, ...]:
        """Return the appended entities."""
        return self.furnished.entities[len(self.bare.entities) :]

    def specs(self) -> list[tuple[Entity, str]]:
        """Return the appended entities with the mount their table entry gives."""
        mounts = [p.mount for p in self.layout.pieces] + ["wire"] * len(self.layout.wires)
        return list(zip(self.added, mounts, strict=False))


def check_root(ctx: ModuleContext) -> list[str]:
    """The root tag, with the bare module's name, is unchanged."""
    if ctx.furnished.root_tag != ctx.bare.root_tag:
        return [f"root <Submarine> differs from the bare module ({ctx.furnished.name!r})"]
    if not ctx.bare.name:
        return ["bare module root has no name attribute"]
    return []


def check_bare_kept(ctx: ModuleContext) -> list[str]:
    """Bare entities stay, in order, unchanged unless listed, and bounds hold."""
    errors: list[str] = []
    bare, furn = ctx.bare.entities, ctx.furnished.entities
    rerouted = {r.wire_id for r in ctx.layout.reroutes}
    expected = len(bare) + len(ctx.layout.pieces) + len(ctx.layout.wires)
    if len(furn) != expected:
        errors.append(f"entity count {len(furn)}, expected {expected}")
    for b, f in zip(bare, furn, strict=False):
        if b.text == f.text:
            continue
        if b.id != f.id or b.kind != f.kind:
            errors.append(f"bare entity {b.kind} {b.id} missing or moved (found {f.id})")
            break
        if b.id not in ctx.layout.exceptions:
            errors.append(f"bare entity {b.id} ({b.ident or b.kind}) changed")
            continue
        if b.kind != "Item" or b.ident in ("", "ladder") or "<Door " in b.text:
            errors.append(f"exception {b.id} is a hull, gap, door, stair or ladder")
        if b.is_wire():
            if b.id not in rerouted:
                errors.append(f"exception {b.id} is a wire that no reroute moves")
            if re.sub(r' nodes="[^"]*"', "", f.text) != re.sub(r' nodes="[^"]*"', "", b.text):
                errors.append(f"exception {b.id} changed more than its route")
            continue
        stripped = re.sub(r'\r\n *<link w="\d+" i="\d" />', "", f.text)
        stripped_bare = re.sub(r'\r\n *<link w="\d+" i="\d" />', "", b.text)
        if stripped != stripped_bare:
            errors.append(f"exception {b.id} changed more than its wire links")
        links = set(re.findall(r'<link w="(\d+)"', f.text))
        bare_links = set(re.findall(r'<link w="(\d+)"', b.text))
        if any(int(w) <= ctx.bare.max_id() for w in links - bare_links):
            errors.append(f"exception {b.id} must only gain links to new wires")
        if any(int(w) not in rerouted for w in bare_links - links):
            errors.append(f"exception {b.id} lost a link that no reroute moves")
    if entity_bounds(ctx.bare) != entity_bounds(ctx.furnished):
        errors.append(
            f"Bounds/HullBounds changed: {entity_bounds(ctx.bare)} -> "
            f"{entity_bounds(ctx.furnished)}"
        )
    return errors


def check_ids(ctx: ModuleContext) -> list[str]:
    """IDs are unique and every added ID is above the bare maximum."""
    errors: list[str] = []
    ids = [e.id for e in ctx.furnished.entities if e.id is not None]
    dupes = sorted(i for i, n in Counter(ids).items() if n > 1)
    if dupes:
        errors.append(f"duplicate IDs {dupes}")
    low = [e.id for e in ctx.added if e.id is None or e.id <= ctx.bare.max_id()]
    if low:
        errors.append(f"added IDs not above the bare maximum {ctx.bare.max_id()}: {low}")
    known = set(ids)
    for e in ctx.added:
        for m in re.finditer(r'contained="([^"]*)"', e.text):
            missing = [i for i in re.findall(r"\d+", m.group(1)) if int(i) not in known]
            if missing:
                errors.append(f"{e.ident} {e.id} contains missing IDs {missing}")
    return errors


def check_detachable(ctx: ModuleContext) -> list[str]:
    """Every added catalogue item carries the detachable tag, and no fixed piece does."""
    errors = []
    fixed = [p.fixed for p in ctx.layout.pieces] + [False] * len(ctx.layout.wires)
    for e, is_fixed in zip(ctx.added, fixed, strict=False):
        tags = [t.strip().lower() for t in e.attrs.get("Tags", "").split(",")]
        if is_fixed and DETACHABLE in tags:
            errors.append(f"{e.ident} {e.id} is fixed but carries '{DETACHABLE}'")
        elif (
            not is_fixed
            and e.kind == "Item"
            and e.ident in ctx.game.catalog
            and DETACHABLE not in tags
        ):
            errors.append(f"{e.ident} {e.id} is a catalogue item without '{DETACHABLE}'")
    return errors


def is_allowed(ident: str, kind: str) -> bool:
    """Return True if a table may add ``ident`` (an ``Item`` or ``Structure``).

    Farming-only pieces count as allowed here; check "allowed" also limits them
    to farming modules.
    """
    ident = ident.lower()
    if DENIED_PATTERN.search(ident):
        return False
    if ident in ALLOWED_IDENTIFIERS | EMPTY_LOCKERS | FARMING_ONLY:
        return True
    return kind == "Structure" and ident.startswith(ALLOWED_STRUCTURE_PREFIXES)


def check_allowed(ctx: ModuleContext) -> list[str]:
    """Only allow-listed, non-loot pieces, empty containers, clean planters."""
    errors = []
    contained_ids: dict[int, int] = {}
    for e in ctx.added:
        for m in re.finditer(r'contained="([^"]*)"', e.text):
            for i in re.findall(r"\d+", m.group(1)):
                contained_ids[int(i)] = e.id or 0
    category = ctx.game.category(ctx.layout.bare_prefab)
    rooms = [h.rect for h in ctx.bare.entities if h.kind == "Hull" and h.rect]
    for e in ctx.added:
        ident = e.ident
        if ident in FARMING_ONLY and category != FARMING_CATEGORY:
            errors.append(f"{ident} {e.id} is for farming modules only")
        elif not is_allowed(ident, e.kind):
            errors.append(f"{ident} {e.id} is not on the allow-list")
        if e.id in contained_ids:  # nothing may sit inside an added item
            errors.append(f"{ident} {e.id} sits inside item {contained_ids[e.id]}")
        if ident in EMPTY_LOCKERS:
            errors += _locker_errors(ctx, e, contained_ids)
        if 'AutoFill="True"' in e.text:
            errors.append(f"{ident} {e.id} fills itself with loot")
        saved_tags = _split_tags(e.attrs.get("Tags", ""))
        prefab = ctx.game.items.get(ident)
        container = "<ItemContainer " in e.text or (prefab is not None and prefab.has_container)
        loot = ctx.game.loot_tags(ident) if container else frozenset({LOOT_TAG})
        for tag in sorted(saved_tags & loot):
            errors.append(f"{ident} {e.id} carries the loot tag {tag}")
        if prefab is not None:
            extra = saved_tags - prefab.tags - KEPT_SAVED_TAGS - loot
            errors += [f"{ident} {e.id} carries the extra tag {tag}" for tag in sorted(extra)]
        r = e.rect
        if (
            BACKDROP_PATTERN.search(ident)
            and r is not None
            and not any(
                area_outside(r, [room.inflated(HULL_TOLERANCE, HULL_TOLERANCE)]) == 0
                for room in rooms
            )
        ):
            errors.append(f"{ident} {e.id} at {r.text()} does not fit inside one room")
        if any(k.lower() == "layer" for k in e.attrs):
            errors.append(f"{ident} {e.id} belongs to a layer the module may hide")
        if "<Planter " in e.text:
            for attr in ("CurrentWater", "Fertilizer"):
                saved = re.search(rf'<Planter [^>]*{attr}="([^"]*)"', e.text)
                if saved is None or float(saved.group(1)) != 0:
                    errors.append(f"{ident} {e.id} carries saved {attr}")
        for m in re.finditer(r'contained="([^"]*)"', e.text):
            if re.findall(r"\d+", m.group(1)) and ("<Planter " in e.text or ident in EMPTY_LOCKERS):
                errors.append(f"{ident} {e.id} is not empty")
    return errors


def _locker_errors(ctx: ModuleContext, e: Entity, contained: Mapping[int, int]) -> list[str]:
    errors = []
    if re.search(r'contained="[^"]*\d', e.text) or e.id in contained.values():
        errors.append(f"locker {e.id} has contents")
    if 'AutoFill="False"' not in e.text:
        errors.append(f'locker {e.id} must have AutoFill="False"')
    prefab = ctx.game.items.get(e.ident)
    if prefab is None:
        return [*errors, f"no prefab for {e.ident}"]
    if e.ident != PLANTING_STORAGE:
        return errors
    seed = next((p for p in ctx.game.items.values() if PLANTING_SUPPLY_TAG in p.tags), None)
    supplies = [ctx.game.items.get(i) for i in PLANTING_SUPPLIES] + [seed]
    for item in supplies:
        if item is None or not ({item.identifier} | item.tags) & prefab.containable:
            name = item.identifier if item else "a seed"
            errors.append(f"locker {e.ident} cannot hold {name}")
    return errors


def support_rects(doc: SubDoc, game: GameData) -> list[Rect]:
    """Return what a floor piece may stand on in ``doc``: solid floors, tables, shelves, boxes."""
    out: list[Rect] = []
    for e in doc.entities:
        r = e.rect
        if r is None:
            continue
        if (
            e.kind == "Structure"
            and e.ident in game.solid_structures
            and r.w >= r.h
            or e.kind in ("Item", "Structure")
            and SUPPORT_PATTERN.search(e.ident)
        ):
            out.append(r)
    return out


def stands_on(r: Rect, support: Rect) -> bool:
    """Return True if a piece at ``r`` stands on ``support``."""
    gap = support.top - r.bottom
    return -FLOOR_TOLERANCE_ABOVE <= gap <= FLOOR_TOLERANCE_BELOW and r.overlap_width(
        support
    ) >= min(FLOOR_MIN_OVERLAP, r.w // 2)


def check_floor(ctx: ModuleContext) -> list[str]:
    """Each added floor piece stands on a floor or on another piece."""
    errors = []
    base = support_rects(ctx.bare, ctx.game)
    floor_pieces = [e.rect for e, mount in ctx.specs() if mount == "floor" and e.rect]
    for e, mount in ctx.specs():
        r = e.rect
        if r is None or mount == "wire":
            continue
        entry = ctx.game.catalog.get(e.ident)
        if entry is not None and entry.attaches_to_floor and mount != "floor":
            errors.append(f"{e.ident} {e.id} attaches to the floor but is mounted {mount}")
        if mount != "floor":
            continue
        ok = any(stands_on(r, s) for s in base + [f for f in floor_pieces if f != r])
        if not ok:
            errors.append(f"{e.ident} {e.id} at {r.text()} does not stand on anything")
    return errors


@dataclass(frozen=True)
class Blocker:
    """Something the furniture must keep clear: door, hatch, ladder or stairs."""

    kind: str
    entity_id: int
    rect: Rect
    direction: str = ""


def blockers(doc: SubDoc, game: GameData) -> list[Blocker]:
    """Return the doors, hatches, ladders and stairs of a module."""
    out = []
    for e in doc.entities:
        r = e.rect
        if r is None or e.id is None:
            continue
        if e.kind == "Item" and "<Door " in e.text:
            out.append(Blocker("hatch" if r.w > r.h else "door", e.id, r))
        elif e.kind == "Item" and "<Ladder " in e.text:
            out.append(Blocker("ladder", e.id, r))
        elif e.kind == "Structure" and e.ident in game.stairs:
            out.append(Blocker("stairs", e.id, r, game.stairs[e.ident]))
    return out


def stair_blocked(stair: Rect, direction: str, piece: Rect) -> bool:
    """Return True if ``piece`` is in the walking space above a staircase or its landings."""
    rise = min(stair.w, stair.h)
    x0, x1 = stair.x - STAIR_LANDING, stair.right + STAIR_LANDING
    lo, hi = max(piece.x, x0), min(piece.right, x1)
    if lo >= hi:
        return False

    def surface(x: float) -> float:
        x = min(max(x, stair.x), stair.right)
        along = (x - stair.x) if direction == "right" else (stair.right - x)
        return stair.bottom + along * rise / stair.w

    x = float(lo)
    while True:
        s = surface(x)
        if piece.bottom < s + WALK_CLEARANCE and piece.top > s:
            return True
        if x >= hi:
            return False
        x = min(x + 4, hi)


def blocked_by(b: Blocker, r: Rect, solid: bool) -> bool:
    """Return True if a piece at ``r`` gets in the way of ``b``."""
    if b.kind == "door":
        return r.overlaps(b.rect.inflated(DOOR_MARGIN, 0))
    if b.kind == "hatch":
        if r.overlaps(b.rect):
            return True
        column = Rect(b.rect.x, b.rect.top + WALK_CLEARANCE, b.rect.w, b.rect.h + WALK_CLEARANCE)
        return solid and r.overlaps(column)
    if b.kind == "ladder":
        return solid and r.overlaps(b.rect.inflated(LADDER_MARGIN, 0))
    return solid and stair_blocked(b.rect, b.direction, r)


def check_clearance(ctx: ModuleContext) -> list[str]:
    """No piece blocks a door, hatch, stairs or ladder, or leaves the hulls."""
    errors = []
    hulls = [e.rect for e in ctx.furnished.entities if e.kind == "Hull" and e.rect]
    bl = blockers(ctx.furnished, ctx.game)
    for e, mount in ctx.specs():
        r = e.rect
        if r is None or mount == "wire":
            continue
        for b in bl:
            if blocked_by(b, r, solid=mount == "floor"):
                errors.append(f"{e.ident} {e.id} at {r.text()} blocks {b.kind} {b.entity_id}")
        t = HULL_TOLERANCE
        inner = Rect(r.x + t, r.top - t, max(r.w - 2 * t, 1), max(r.h - 2 * t, 1))
        if area_outside(inner, hulls) > 0:
            errors.append(f"{e.ident} {e.id} at {r.text()} leaves the hulls")
    pieces = [e for e, m in ctx.specs() if m != "wire"]
    bare_items = [e for e in ctx.bare.entities if e.kind == "Item" and not e.is_wire()]
    bare_ids = {e.id for e in ctx.bare.entities}
    for area in ctx.layout.reserved:
        for i in area.ignore:
            if i not in bare_ids:
                errors.append(f"reserved {area.label} ignores {i}, which is not a bare entity")
        for e in pieces + bare_items:
            if e.id in area.ignore and e in bare_items:
                continue
            if e.rect is not None and e.rect.overlaps(area.rect):
                errors.append(f"{e.ident} {e.id} overlaps the reserved {area.label}")
    return errors


def _machine_rect(point: Entity) -> Rect | None:
    """Return the space above a mounting point that its largest machines take."""
    r = point.rect
    if r is None or point.ident not in MACHINE_SPACES:
        return r
    h, side = MACHINE_SPACES[point.ident]
    return Rect(r.x - side, r.bottom + h, r.w + 2 * side, h)


def check_hardpoints(ctx: ModuleContext) -> list[str]:
    """Nothing but wall wiring covers a mounting point, and no furniture stands in a machine."""
    points = [e for e in ctx.bare.entities if e.ident.endswith("hardpoint")]
    errors = []
    for e, mount in ctx.specs():
        if mount == "wire" or e.rect is None or e.ident.startswith(WALL_WIRING_PREFIXES):
            continue
        for point in points:
            taken = _machine_rect(point) if mount == "floor" else point.rect
            if taken is not None and e.rect.overlaps(taken):
                errors.append(f"{e.ident} {e.id} covers {point.ident} {point.id}")
    return errors


def _door_linked(doc: SubDoc) -> list[Entity]:
    """Return the power boxes the game wires to a neighbouring module's box."""
    doors = {e.id for e in doc.entities if e.kind == "Gap" or "<Door " in e.text}
    boxes = [e for e in doc.entities if e.kind == "Item" and "<PowerTransfer " in e.text]
    out = []
    for box in boxes:
        linked = {int(i) for i in box.attrs.get("linked", "").split(",") if i}
        back = any(
            str(box.id) in e.attrs.get("linked", "").split(",")
            for e in doc.entities
            if e.id in doors
        )
        if linked & doors or back:
            out.append(box)
    return out


def _pins(e: Entity) -> dict[str, int]:
    return {
        c.get("name", ""): len(c.findall("link"))
        for c in e.element().iter()
        if c.tag in ("input", "output")
    }


def check_powered(ctx: ModuleContext) -> list[str]:
    """Each added planter and grow light gets power from the module's own grid.

    Its power input is wired to a junction box that power wires join to a box
    linked to a door or gap; a bare module without one counts all its own boxes.
    No catalogue can pick up an added junction box.
    """
    joined: dict[int, set[int]] = {}
    for e in ctx.furnished.entities:
        if e.id is None or "<ConnectionPanel" not in e.text:
            continue
        for conn in e.element().iter():
            if conn.tag in ("input", "output") and conn.get("name") in POWER_NAMES:
                for link in conn.findall("link"):
                    joined.setdefault(int(link.get("w", "0")), set()).add(e.id)
    boxes = {e.id for e in ctx.furnished.entities if "junctionbox" in e.ident}
    grid = {e.id for e in _door_linked(ctx.bare)}
    grid = grid or {e.id for e in ctx.bare.entities if "junctionbox" in e.ident}
    reached = {i for i in grid if i is not None}
    grown = True
    while grown:
        new = {i for ids in joined.values() if ids & reached & boxes for i in ids} - reached
        reached |= new
        grown = bool(new)
    errors = [
        f"{e.ident} {e.id} can be picked up, which cuts the power; set fixed"
        for e in ctx.added
        if "junctionbox" in e.ident and DETACHABLE in _split_tags(e.attrs.get("Tags", ""))
    ]
    return errors + [
        f"{e.ident} {e.id} gets no power from the module's junction boxes"
        for e in ctx.added
        if e.ident in FARMING_ONLY and e.id not in reached
    ]


def check_hallway_pins(ctx: ModuleContext) -> list[str]:
    """A box linked to a door or gap keeps the free pins the game wires hallways to."""
    errors = []
    furnished = ctx.furnished.by_id()
    for box in _door_linked(ctx.bare):
        after = furnished.get(box.id) if box.id is not None else None
        if after is None:
            continue
        now = _pins(after)
        for name, before in _pins(box).items():
            if now.get(name, 0) > before:
                errors.append(
                    f"{box.ident} {box.id} {name} uses {now[name]} pins, bare uses {before}; "
                    "the free ones join the neighbouring modules"
                )
    return errors


def _room_of(r: Rect, hulls: Sequence[Entity]) -> int:
    for h in hulls:
        hr = h.rect
        if hr and hr.x <= r.center_x <= hr.right and hr.bottom <= r.center_y <= hr.top:
            return h.id or 0
    return -1


def furnished_hulls(doc: SubDoc, game: GameData, required: Sequence[str]) -> list[int]:
    """Return the hulls holding every required identifier or tag, like FurnishedHullResource.

    Wet rooms and hulls marked AvoidStaying do not count.  An item belongs to
    the hull its centre is in, and matches by identifier, by its saved tags or by
    its prefab's tags (Item.HasTag).  Only ``requireditems`` is modelled: the
    game also skips airlocks (derived at run time, not saved), and its
    ``excludeditems``, ``countitems`` and min/max counts are left out.
    """
    need = Counter(r.lower() for r in required)
    out = []
    for hull in doc.entities:
        hr = hull.rect
        if hull.kind != "Hull" or hr is None or hull.id is None:
            continue
        if "true" in (
            hull.attrs.get("IsWetRoom", "").lower(),
            hull.attrs.get("AvoidStaying", "").lower(),
        ):
            continue
        found: Counter[str] = Counter()
        for e in doc.entities:
            r = e.rect
            if e.kind != "Item" or r is None:
                continue
            if not (hr.x <= r.center_x <= hr.right and hr.bottom <= r.center_y <= hr.top):
                continue
            prefab = game.items.get(e.ident)
            tags = {t.strip().lower() for t in e.attrs.get("Tags", "").split(",")}
            if prefab is not None:
                tags |= set(prefab.tags)  # the game always adds the prefab's own tags
            for wanted in need:
                if wanted == e.ident or wanted in tags:
                    found[wanted] += 1
        if all(found[w] >= n for w, n in need.items()):
            out.append(hull.id)
    return out


def check_posters(ctx: ModuleContext) -> list[str]:
    """No poster type more than twice, never two the same in a room."""
    errors = []
    hulls = [e for e in ctx.furnished.entities if e.kind == "Hull"]
    posters = [e for e in ctx.furnished.entities if "poster" in e.ident and e.rect]
    for ident, n in Counter(e.ident for e in posters).items():
        if n > 2:
            errors.append(f"{n} copies of {ident} in the module")
    rooms = Counter((e.ident, _room_of(e.rect, hulls)) for e in posters if e.rect)
    for (ident, room), n in rooms.items():
        if n > 1:
            errors.append(f"{n} copies of {ident} in room {room}")
    return errors


def check_wires(ctx: ModuleContext) -> list[str]:
    """Wire ends, pin limits and power direction."""
    errors: list[str] = []
    items = {e.id: e for e in ctx.furnished.entities if e.kind == "Item" and e.id}
    wires = {i for i, e in items.items() if e.is_wire()}
    ends: dict[int, list[tuple[Entity, str, bool, int]]] = {}
    for e in items.values():
        if "<ConnectionPanel" not in e.text:
            continue
        prefab = ctx.game.items.get(e.ident)
        for conn in e.element().iter():
            if conn.tag not in ("input", "output"):
                continue
            name = conn.get("name", "")
            links = conn.findall("link")
            spec = prefab.connections.get(name) if prefab else None
            if links and spec is None:
                errors.append(f"{e.ident} {e.id} has no connection {name}")
            if spec is not None and len(links) > spec.max_wires:
                errors.append(
                    f"{e.ident} {e.id} {name} has {len(links)} wires (max {spec.max_wires})"
                )
            for link in links:
                w = int(link.get("w", "0"))
                if w not in wires:
                    errors.append(f"{e.ident} {e.id} {name} links missing wire {w}")
                # the prefab, not the saved tag, says which way power flows
                is_output = spec.is_output if spec is not None else conn.tag == "output"
                ends.setdefault(w, []).append((e, name, is_output, int(link.get("i", "-1"))))
    by_id = ctx.furnished.by_id()
    checked = [e for e, m in ctx.specs() if m == "wire"]
    checked += [by_id[r.wire_id] for r in ctx.layout.reroutes if r.wire_id in by_id]
    for wire in checked:
        assert wire.id is not None
        found = ends.get(wire.id, [])
        if sorted(i for *_, i in found) != [0, 1]:
            errors.append(f"wire {wire.id} has ends {[i for *_, i in found]}, needs 0 and 1")
            continue
        names = {n for _, n, _, _ in found}
        if not names <= POWER_NAMES:
            errors.append(f"wire {wire.id} joins non-power connections {sorted(names)}")
        outputs = [(e, o) for e, _, o, _ in found if o]
        inputs = [e for e, _, o, _ in found if not o]
        prefabs = [ctx.game.items.get(e.ident) for e, _ in outputs]
        boxes = [p for p in prefabs if p is not None and "junctionbox" in p.tags]
        if not (len(outputs) == 1 and len(inputs) == 1) and len(boxes) < 2:
            errors.append(f"wire {wire.id} does not run from a power output to an input")
        nodes = re.search(r'nodes="([^"]*)"', wire.text)
        pts = [float(v) for v in nodes.group(1).split(";")] if nodes else []
        if len(pts) < 4:
            errors.append(f"wire {wire.id} has no route")
            continue
        for (x, y), (dev, *_) in zip(
            [(pts[0], pts[1]), (pts[-2], pts[-1])],
            sorted(found, key=lambda f: f[3]),
            strict=True,
        ):
            r = dev.rect
            if r is None or not (
                r.x - 32 <= x <= r.right + 32 and r.bottom - 32 <= y <= r.top + 32
            ):
                errors.append(f"wire {wire.id} end ({x:g},{y:g}) is not at {dev.ident} {dev.id}")
    return errors


def check_prefab(ctx: ModuleContext) -> list[str]:
    """The prefab entry copies the bare entry and has the right price."""
    lay = ctx.layout
    entries = [el for el in ctx.prefab_root if el.get("identifier") == lay.identifier]
    if len(entries) != 1:
        return [f"{len(entries)} prefab entries for {lay.identifier}"]
    entry = entries[0]
    bare = ctx.game.module_prefabs[lay.bare_prefab]
    errors = []
    if not lay.identifier.startswith(IDENTIFIER_PREFIX):
        errors.append(f"identifier {lay.identifier} lacks the prefix")
    for k, v in bare.attrib.items():
        if k not in OWN_PREFAB_ATTRS and entry.get(k) != v:
            errors.append(f"{k} is {entry.get(k)!r}, bare has {v!r}")
    extra = set(entry.attrib) - set(bare.attrib) - {"name", "description"}
    if extra:
        errors.append(f"unexpected attributes {sorted(extra)}")
    if entry.get("modulefile") != f"%ModDir%/Map/{lay.output}":
        errors.append(f"modulefile is {entry.get('modulefile')}")
    if [(c.tag, c.attrib) for c in entry] != [(c.tag, c.attrib) for c in bare]:
        errors.append("ResourceCost or RequiredResearch differ from the bare entry")
    price, _ = module_price(lay, ctx.furnished, ctx.game)
    if entry.get("price") != str(price):
        errors.append(f"price is {entry.get('price')}, expected {price}")
    tags = {el.tag: (el.text or "") for el in ctx.texts}
    for attr, tag in (("name", lay.name_tag), ("description", lay.description_tag)):
        if entry.get(attr) != tag or not tags.get(tag):
            errors.append(f"{attr} tag {entry.get(attr)} has no text")
    return errors


def check_solid(ctx: ModuleContext) -> list[str]:
    """No added structure has a physics body, unless the bare module has it in the same place."""
    bare = {(e.ident, e.rect) for e in ctx.bare.entities if e.kind == "Structure"}
    return [
        f"{e.ident} {e.id} is a structure with a physics body"
        for e in ctx.added
        if e.kind == "Structure"
        and e.ident in ctx.game.solid_structures
        and (e.ident, e.rect) not in bare
    ]


def expected_display_name(bare_prefab: str, game: GameData) -> str:
    """Return the name a furnished module must show: "Furnished <bare build-menu name>".

    When other DLC modules show the same bare name (the four crew modules all
    show "Crew Module"), the number at the end of the bare prefab identifier
    follows, so every furnished name is distinct: "Furnished Crew Module 3".
    Raises BuildError when the bare module has no name or needs a number it lacks.
    """
    name = game.module_names.get(bare_prefab.lower())
    if not name:
        raise BuildError(f"no build-menu name for {bare_prefab}")
    if sum(1 for n in game.module_names.values() if n == name) == 1:
        return f"Furnished {name}"
    number = re.search(r"(\d+)$", bare_prefab)
    if number is None:
        raise BuildError(f"{bare_prefab} shares the name {name!r} and has no number")
    return f"Furnished {name} {int(number.group(1))}"


def check_names(ctx: ModuleContext) -> list[str]:
    """The display name is "Furnished <bare name>", numbered when bare names repeat."""
    try:
        expected = expected_display_name(ctx.layout.bare_prefab, ctx.game)
    except BuildError as err:
        return [str(err)]
    if ctx.layout.display_name != expected:
        return [f"display name {ctx.layout.display_name!r}, expected {expected!r}"]
    return []


def check_unique(layouts: Sequence[Layout]) -> list[str]:
    """Return the keys, prefabs, outputs and display names that two tables share."""
    errors = []
    for what, values in (
        ("key", [lay.key for lay in layouts]),
        ("bare prefab", [lay.bare_prefab for lay in layouts]),
        ("output", [lay.output.lower() for lay in layouts]),
        ("display name", [lay.display_name for lay in layouts]),
    ):
        counts = Counter(values)
        errors += [f"{n} tables share the {what} {v!r}" for v, n in counts.items() if n > 1]
    return errors


CHECKS: dict[str, Callable[[ModuleContext], list[str]]] = {
    "root": check_root,
    "names": check_names,
    "solid": check_solid,
    "bare_kept": check_bare_kept,
    "ids": check_ids,
    "detachable": check_detachable,
    "allowed": check_allowed,
    "floor": check_floor,
    "clearance": check_clearance,
    "hardpoints": check_hardpoints,
    "posters": check_posters,
    "wires": check_wires,
    "powered": check_powered,
    "hallway_pins": check_hallway_pins,
    "prefab": check_prefab,
}


def run_checks(ctx: ModuleContext) -> list[str]:
    """Return every check failure for one module, prefixed with the check name."""
    out = []
    for name, check in CHECKS.items():
        out += [f"{ctx.layout.key}: {name}: {msg}" for msg in check(ctx)]
    return out


# The content package must sit above the DLC, which defines its content types.
DLC_DEPENDENCY = {"SteamAppIds": "3714450", "isoptional": "False", "order": "Above"}


def check_filelist(text: str, layouts: Sequence[Layout], game_version: str) -> list[str]:
    """Return what is wrong with the mod's ``filelist.xml`` text.

    The DLC must be required, only the prefab list and texts registered, and
    ``gameversion`` must equal ``game_version``, the installed DLC's.
    """
    errors = []
    root = ET.fromstring(text)
    if root.get("gameversion") != game_version:
        errors.append(
            f"filelist gameversion is {root.get('gameversion')!r}, the install is {game_version!r}"
        )
    dependency = next((c for c in root if c.tag == "Dependency"), None)
    if dependency is None or any(dependency.get(k) != v for k, v in DLC_DEPENDENCY.items()):
        errors.append("filelist must require Home & Harbor and load above it")
    entries = [(c.tag, c.get("file", "")) for c in root if c.tag != "Dependency"]
    expected = [
        ("PurchasableOutpostModules", f"%ModDir%/{PREFAB_OUTPUT.as_posix()}"),
        ("Text", f"%ModDir%/{TEXT_OUTPUT.as_posix()}"),
    ]
    if entries != expected:
        errors.append(f"filelist registers {entries}, expected {expected}")
    for lay in layouts:
        if lay.output in text:
            errors.append(f"filelist names {lay.output}")
    return errors


# ---------------------------------------------------------------------------
# driver


@dataclass(frozen=True)
class BuildResult:
    """All generated files, keyed by path relative to the mod folder."""

    files: Mapping[Path, bytes]
    modules: tuple[BuiltModule, ...]
    contexts: tuple[ModuleContext, ...]


def build(game_dir: Path, layouts: Sequence[Layout], game: GameData | None = None) -> BuildResult:
    """Build every module in memory and run all checks; raise on any failure."""
    game = game or load_game(game_dir)
    if shared := check_unique(layouts):
        raise BuildError("placement tables clash:\n  " + "\n  ".join(shared))
    modules = []
    bares = {}
    for lay in layouts:
        bare_text = read_sub(game_dir / lay.bare_file)
        sources = {k: read_sub(game_dir / v) for k, v in lay.sources.items()}
        modules.append(furnish(lay, bare_text, sources, game))
        bares[lay.key] = bare_text
    prefabs = prefab_xml(modules, game)
    texts = text_xml(layouts)
    files: dict[Path, bytes] = {
        Path("Map") / m.layout.output: compress_sub(m.text) for m in modules
    }
    files[PREFAB_OUTPUT] = prefabs.encode("utf-8")
    files[TEXT_OUTPUT] = texts.encode("utf-8")
    contexts = tuple(
        ModuleContext(
            m.layout,
            parse_sub(bares[m.layout.key]),
            parse_sub(m.text),
            game,
            ET.fromstring(prefabs),
            ET.fromstring(texts),
        )
        for m in modules
    )
    errors = [err for ctx in contexts for err in run_checks(ctx)]
    if errors:
        raise BuildError("checks failed:\n  " + "\n  ".join(errors))
    return BuildResult(files, tuple(modules), contexts)


def describe(module: BuiltModule, game: GameData) -> list[str]:
    """Return report lines: piece count, price and its breakdown."""
    bare_price = bare_module_price(module.layout, game)
    pieces = sum(1 for a in module.added if not a.is_wire)
    lines = [
        f"{module.layout.key}: {pieces} pieces, {len(module.added) - pieces} wires, "
        f"price {module.price} = bare {bare_price}"
        + "".join(f" + {n}x{each} {ident}" for ident, n, each in module.price_lines)
    ]
    return lines


def write_files(files: Mapping[Path, bytes], out_dir: Path) -> None:
    """Write the generated files under ``out_dir``."""
    for rel, data in files.items():
        path = out_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def main(argv: Sequence[str] | None = None) -> int:
    """Build the furnished modules and write them into the mod folder."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", required=True, type=Path, help="Barotrauma install folder")
    parser.add_argument("--out", type=Path, default=MOD_DIR, help="mod folder to write")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        layouts = load_layouts()
        game = load_game(args.game)
        result = build(args.game, layouts, game)
    except BuildError as err:
        logger.error("build failed: %s", err)
        return 1
    write_files(result.files, args.out)
    for m in result.modules:
        for line in describe(m, game):
            logger.info("%s", line)
    logger.info("wrote %d files", len(result.files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
