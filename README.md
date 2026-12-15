# Furnished Outpost Modules

A Barotrauma mod that adds furnished versions of four Home & Harbor buildable
outpost modules. Each furnished module appears in the outpost build menu next
to its bare version, and costs more than it because it comes with furniture
already built. The mod is XML only: there is no Lua and no code that runs in
the game.

**Needs the Home & Harbor DLC.** The furnished modules are built from the
DLC's own module files, so the game refuses to load this mod without it.

**Load order:** put this mod **above** Home & Harbor in the mod list. The DLC
defines the kind of content this mod adds, and the game loads the list from
the bottom up.

## The modules

| Furnished module | Built from | Bare price | Furnished price | Furniture added |
|---|---|---:|---:|---|
| Furnished Nightclub Module | Nightclub module | 1000 | 1574 | stage, bar, seating and neon signs from the vanilla nightclub (82 pieces) |
| Furnished Crew Module | Crew module 03 | 300 | 1514 | 4 bunk beds, a bench, a crate, posters, signs, flyers, a trash can, and a lounge with two couches and a table (20 pieces) |
| Furnished Basin Module | Basin module 02 | 500 | 2213 | 3 powered hydroponic planters and a junction box for them, garden planters, a crate, a seed shelf, a poster and an empty supplies cabinet (10 pieces, 4 wires) |
| Furnished Bathhouse Module | Bathhouse module | 1000 | 2314 | cafe tables and chairs, BATH CAFE and SHOWER and SAUNA signs, towel lockers, couches, plants, and a sauna bucket and ladle (64 pieces) |

The furnished price is the bare module's price plus, for every added piece the
DLC catalogues sell, its catalogue cost and its resource cost at vanilla base
prices. The signs, flyers and painting the catalogues sell (the store signs,
the wet floor sign, the clown sign, the crew flyers and the bathhouse
painting) are priced like the furniture. Pieces the catalogues do not
sell (posters, the instruction sign, the advertisement, neon and painted
letters, seed shelves, crates, desks and large tables) add nothing. Build time,
resources, research and category are the bare module's.

Every added piece the catalogues sell can be picked up again with the catalogue
that sells it (the device or the decoration catalogue), like furniture you
build yourself, except the basin's junction box. Pieces the catalogues do not
sell cannot be picked up with a catalogue.

### What is left out

The furniture comes from the vanilla outpost modules, without what would be
free loot: no diving suits, oxygen tanks, extinguishers, weapons, shop
workstations or filled lockers, and none of the graffiti, rust, debris or
bandit, separatist or husk decoration. The drinks on the vanilla nightclub
bar (beer, worth 60 each, and rum) are left out too.

### Basin: power, supplies cabinet and farmer's workstation

The three hydroponic planters get power from an added junction box in the
upper left room. It is fed from the module's own junction box, which also
gives up its wire to the room's bilge pump to the new box, so the module's
own box keeps the free connections the game uses to join neighbouring
modules. The junction box is part of the price. It normally needs the power
grid research to build; it comes with this module without it. The added
junction box cannot be picked up with the catalogue, because the planters and
the bilge pump get their power from it.

The basin has one supplies cabinet on the wall of its upper left room for
seeds and fertilizer. It is sold in the catalogue, so its cost is in the
price, and it is built **empty**: nothing is inside it and it does not fill
itself. Its auto-fill is off, and the tag that vanilla items look for when
they spawn in outpost supply cabinets is removed.

The left part of the upper left room, 208 wide and 168 high from the wall
towards the floor hatch, is kept clear for a **farmer's workstation**, which
is not included: build it there with the catalogue. Its 416 x 336 sprite at
scale 0.5 needs exactly that space. The room's bilge pump and water
detector stand on that floor and belong to the bare module, so the
workstation covers them. Whether the pump can still be selected for repairs
behind the workstation has not been checked in game yet (see `TESTING.md`).

### Crew module: lounge

The upper right room of the crew module has two small couches and a small
dining table, so it counts as a leisure room for outpost happiness (two
chairs and a table in one room).

## Removing the mod

Finished furnished modules stay in your outpost after you remove the mod:
each is saved under its bare module's name, which the DLC still knows.
**Modules still under construction are lost** when the mod is removed, and
the price and materials you paid for them are not refunded. Finish them, or
cancel them in the build menu to get the price and materials back, before you
remove the mod.

## Regenerating after a game or DLC update

The furnished `.sub` files are generated from the installed game, so a DLC
update that changes a bare module means they must be rebuilt. With Python 3.12
or later:

```sh
python tools/build_modules.py --game "<Barotrauma install folder>"
python tests/verify_modules.py --game "<Barotrauma install folder>"
```

After an update, first set `gameversion` in `FurnishedOutpostModules/filelist.xml`
and `BUILT_FOR` in `tests/test_generator.py` to the new DLC game version; the
generator does not change them, and the verifier fails until they match.

The generator checks every module before it writes anything, and building
twice gives identical files. The verifier rebuilds from the install and
compares the committed files with the rebuild: the `.sub` files by their
decompressed content (gzip output differs between zlib builds) and the other
files byte for byte. It then checks `filelist.xml`, including that its
`gameversion` is the installed DLC's, and runs every module check on the
committed files.

What goes in each module is in the placement tables in `tools/layouts/`.
`tools/render_plan.py --game <folder> --out <folder>` draws a plan of each
module (bare pieces grey, added pieces green, doors, stairs and ladders red).

## Development

```sh
pip install pytest ruff mypy pillow
python -m pytest -q
ruff check tools tests
ruff format --check tools tests
mypy --strict tools tests
```

Tests that need the game skip when `FOM_GAME` is unset. When it is set to a
folder that is not a Barotrauma install with Home & Harbor, they fail.

## Licence and game content

The tools and tests are MIT licensed (see `LICENSE`). The furnished `.sub`
files contain Barotrauma and Home & Harbor module and item data. That content
belongs to its owners, is not covered by the MIT licence, and needs the DLC.
