# In-game checks

Run these in a single-player campaign with Home & Harbor and this mod enabled,
in an outpost where you can build modules. Use a **copy** of a save for every
step that builds or removes something, so the real campaign stays safe.

## Before you start

- [ ] Back up the save folder, and work on a copy of the campaign save.
- [ ] Enable Home & Harbor and Furnished Outpost Modules in the content package list, with Furnished Outpost Modules **above** Home & Harbor, and start or load the copied campaign.
- [ ] Open the outpost build menu. The four furnished modules are listed next to their bare versions, with their names and descriptions (not text tags such as `furnishedoutpostmodules.basin02.name`).
- [ ] Each furnished module shows the price in the README table, and the same resources, research and build time as its bare version.

## Every module: save and reload

A furnished module is saved under its bare module's name, so check that the
game brings it back with its furniture. Do this for each of the four modules.

- [ ] Build the furnished module and wait until it is finished.
- [ ] Save, quit to the main menu, and load the save again (mod still enabled).
- [ ] The module is still there with all its furniture, not as the bare module.
- [ ] The build menu still lists both the bare and the furnished version.

## Furnished Nightclub Module

- [ ] Build it. After the build time it appears with the stage, bar, couches, chairs, planters and neon signs.
- [ ] Walk through it: the door, both staircases and the ladder can be used, and nothing stands in front of them.
- [ ] No piece floats in the air or sinks into the floor, and no piece sticks out of the walls.
- [ ] There are no free items: no drinks on the bar, no diving suits, oxygen tanks, extinguishers, weapons or filled lockers.
- [ ] Pick up a chair with the decoration catalogue: it can be detached and put back.

## Furnished Crew Module

- [ ] Build it. The four bunk beds, the bench, the crate, posters, signs, flyers and the trash can are in place, and the upper right room has two couches and a table with a plant on it.
- [ ] Sit on both couches in the upper right room.
- [ ] With enough dwellers for happiness to matter, check the outpost happiness log: the upper right room counts as a leisure room.
- [ ] Lie in a bunk bed and sit on the bench.
- [ ] The doors can be used and nothing blocks them; no piece floats or leaves the walls.
- [ ] Pick up a bunk bed with the catalogue.

## Furnished Basin Module

- [ ] Build it. The three hydroponic planters stand on the basin floor, with a junction box, a crate with a plant, the supplies cabinet, a garden planter, a seed shelf and a poster in the dry rooms.
- [ ] With the outpost powered, each hydroponic planter is powered (its light comes on when a plant grows in it). Plant a seed in each to check.
- [ ] Open the added junction box in the upper left room: its power output has 5 wires (from the module's own junction box, to the bilge pump and to the three planters).
- [ ] Open the module's own junction box in the lower right room: its power output has 2 wires, as in the bare module.
- [ ] Build another module next to the basin at each of its doors and hatches in turn: the neighbour gets power, and the debug console shows no "Failed to connect junction boxes" warning.
- [ ] The bilge pump in the upper left room still runs and drains water.
- [ ] Open the supplies cabinet in the upper left room. It is **empty**.
- [ ] Put seeds and fertilizer in the supplies cabinet: both fit. Leave the outpost, come back, and check the cabinet holds the same items and nothing more.
- [ ] Each hatch, door and ladder can be used, and nothing blocks them.
- [ ] No two identical posters hang in one room.
- [ ] The left part of the upper left room is empty floor (only the bilge pump and water detector stand there).
- [ ] Place a farmer's workstation there with the catalogue. It fits between the wall and the floor hatch, and the hatch and ladder stay usable.
- [ ] With the workstation placed, try to select the bilge pump and repair it (damage it first with the console if needed). Note whether it can still be reached.

## Furnished Bathhouse Module

- [ ] Build it. The cafe tables and chairs, the BATH CAFE, SHOWER and SAUNA signs, towel lockers, couches, plants, bucket and ladle are in place.
- [ ] The neon BATH CAFE letters hang in order and read correctly. Note whether they light up: they are copied without power wiring.
- [ ] Climb every staircase and pass every door and hatch: nothing stands in the way.
- [ ] No piece floats or leaves the walls.
- [ ] Pick up a cafe chair with the catalogue.

## Removing the mod

Use a copy of a save in which one furnished module is finished and another is
still under construction.

- [ ] Save, quit to the main menu, and disable Furnished Outpost Modules (keep Home & Harbor).
- [ ] Load the save. It loads without errors in the debug console.
- [ ] The finished furnished module is still in the outpost, with its furniture.
- [ ] The module that was under construction is gone (expected; the README warns about this).
- [ ] The bare modules can still be built from the build menu.
- [ ] Enable the mod again and load the save: it still loads.
