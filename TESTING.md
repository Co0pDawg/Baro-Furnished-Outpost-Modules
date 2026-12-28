# In-game checks

Run these in a single-player campaign with Home & Harbor and this mod enabled,
in an outpost where you can build modules. Use a **copy** of a save for every
step that builds or removes something, so the real campaign stays safe.

## Before you start

- [ ] Back up the save folder, and work on a copy of the campaign save.
- [ ] Enable Home & Harbor and Furnished Outpost Modules in the content package list, with Furnished Outpost Modules **above** Home & Harbor, and start or load the copied campaign.
- [ ] Open the outpost build menu. The 30 furnished modules are listed next to their bare versions, with their names and descriptions (not text tags such as `furnishedoutpostmodules.basin02.name`).
- [ ] The menu scrolls through all the modules, and opening it causes no long freeze.
- [ ] Each furnished module shows the price in the README table, and the same resources, research and build time as its bare version.
- [ ] Build one bare and one furnished module of the same type in the outpost and let both finish. In the outpost build view, hover or select each placed module and note the name it shows. Both names must be sensible: the bare module must not show as "Furnished", and neither may show the other's price.

## Every module: save and reload

A furnished module is saved under its bare module's name, so check that the
game brings it back with its furniture. Do this for at least
one module of each kind (admin, basin, bathhouse, crew, engineering, farming,
medical, nightclub, research, shipyard).

- [ ] Build the furnished module and wait until it is finished.
- [ ] Save, quit to the main menu, and load the save again (mod still enabled).
- [ ] The module is still there with all its furniture, not as the bare module.
- [ ] The build menu still lists both the bare and the furnished version.

## Furnished Nightclub Module

- [ ] Build it. After the build time it appears with the stage, bar, couches, chairs, planters and neon signs.
- [ ] Note whether the neon signs light up: they are copied without power wiring.
- [ ] Walk through it: the door, both staircases and the ladder can be used, and nothing stands in front of them.
- [ ] No piece floats in the air or sinks into the floor, and no piece sticks out of the walls.
- [ ] There are no free items: no drinks on the bar, no diving suits, oxygen tanks, extinguishers, weapons or filled lockers.
- [ ] Pick up a chair with the decoration catalogue: it can be detached and put back.

## Furnished Admin Module 1

- [ ] In the build menu it is listed as "Furnished Admin Module 1", next to the bare "Admin Module".
- [ ] Build it. The office shelf, screens and monitors, the bench, the metal chair, the secure steel cabinet, the HR signs, posters and painted backdrops are in place.
- [ ] Open the secure steel cabinet: it is **empty**. Leave the outpost, come back, and check it is still empty.
- [ ] The floor of the upper room left of the HR calendar is clear. Place an HR workstation there with the catalogue: it fits, and the hatch and ladder stay usable.
- [ ] The bare manager's workstation and its office chair in the lower right room can still be used.
- [ ] Each hatch, door and ladder can be used, and nothing blocks them; no piece floats or leaves the walls.
- [ ] Pick up the metal chair with the decoration catalogue.

## Furnished Crew Module 3

- [ ] Build it. The four bunk beds, the bench, the crate, posters, signs, flyers and the trash can are in place, and the upper right room has two couches and a table with a plant on it.
- [ ] Sit on both couches in the upper right room.
- [ ] With enough dwellers for happiness to matter, check the outpost happiness log: the upper right room counts as a leisure room.
- [ ] Lie in a bunk bed and sit on the bench.
- [ ] The doors can be used and nothing blocks them; no piece floats or leaves the walls. The flyers overlap the ladder; that is accepted.
- [ ] Pick up a bunk bed with the device catalogue.
- [ ] Try to pick up a poster or the crate: it cannot be picked up (the catalogues do not sell it).

## Furnished Basin Module 2

- [ ] Build it. The three hydroponic planters stand on the basin floor, with a junction box, a crate with a plant, the supplies cabinet, a garden planter, a seed shelf and a poster in the dry rooms.
- [ ] With the outpost powered, each hydroponic planter is powered (its light comes on when a plant grows in it). Plant a seed in each to check.
- [ ] Open the added junction box in the upper left room: its power output has 5 wires (from the module's own junction box, to the bilge pump and to the three planters).
- [ ] Open the module's own junction box in the lower right room: its power output has 2 wires, as in the bare module.
- [ ] Try to pick up the added junction box with the device catalogue: it cannot be picked up. A hydroponic planter can.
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
- [ ] Pick up a cafe chair with the decoration catalogue.

## Every other module

For each module below, build it and check all of these, then the extra steps
for its kind.

- [ ] The pieces named in its description are in place. None floats, sinks into the floor or leaves the walls.
- [ ] Each door, hatch, staircase and ladder can be used, and nothing blocks it.
- [ ] Every cabinet is **empty**, and still empty after you leave the outpost and come back.
- [ ] Note whether any neon lights in it light up: they are copied without power wiring.
- [ ] One chair or other catalogue piece can be picked up with its catalogue.

### Furnished Admin Modules 2, 3 and 4

- [ ] An HR workstation fits on the clear floor, and the doors and ladders stay usable.

### Furnished Basin Module 1

- [ ] The three hydroponic planters are powered: plant a seed in each to check.
- [ ] Build another module next to it at each door and hatch in turn: the neighbour gets power, and the debug console shows no "Failed to connect junction boxes" warning.
- [ ] The added junction box cannot be picked up with the device catalogue.
- [ ] A farmer's workstation fits on the clear floor.

### Furnished Crew Modules 1, 2 and 4

- [ ] Lie in each bunk bed and sit on each chair.
- [ ] A storefront workstation fits on the clear floor.
- [ ] With enough dwellers for happiness to matter, the happiness log counts the room with two seats and a table as a leisure room.

### Furnished Engineering Modules 1 to 6

- [ ] A mechanic's and an electrician's workstation both fit on the clear floor.
- [ ] Module 3: the electrician's workstation goes partly under the stairs. Check it can be used and the stairs can be climbed.
- [ ] Module 4: the electrician's workstation goes in front of two junction boxes. Note whether the boxes can still be opened and repaired.
- [ ] Mount a device on each mounting point, and a reactor on the reactor point: no furniture is in the way.

### Furnished Farming Modules 1 to 4

- [ ] With the outpost powered, all three grow lights are on, and a seed grows in each planter.
- [ ] Build another module next to it at each door and hatch in turn: the neighbour gets power, and the debug console shows no "Failed to connect junction boxes" warning.
- [ ] The two added junction boxes cannot be picked up with the device catalogue.
- [ ] A farmer's workstation fits on the clear floor.
- [ ] Lamps: build the bare farming module of the same number next to the furnished one, and try to detach each lamp in both (the decoration catalogue sells lamps). The bare module is the judge: a lamp must detach in the furnished module exactly when the same lamp detaches in the bare one. The three grow lights only the furnished module has are not part of this check. Home & Harbor 1.29.5.0 made the three medium lamps (`lightfluorescentm01`) in each farming module detachable, and every other lamp stays fixed in both. Module 1 also has three similar medium lamps that stay fixed: a `lightfluorescentm02` at the right end of the upper room, and two `lightfluorescentm03`, one in the left shaft and one near the right end of the room below. In Module 2 the three detachable lamps are the ones between the two LED lamps at the ends of the planting room.

### Furnished Medical Modules 1 to 4

- [ ] The hospital bed can be used.
- [ ] Mount a device on the mounting point: no furniture is in the way.
- [ ] Module 3: the bed stands partly in front of a painted door. Note whether it looks wrong.

### Furnished Research Modules 1 and 2

- [ ] The containment tanks stand on the floor.
- [ ] Module 2: the eight medical compartments open and are empty.

### Furnished Shipyard Modules 1 and 2

- [ ] The shipyard still works as in the bare module.

## Removing the mod

Use a copy of a save in which one furnished module is finished and another is
still under construction.

- [ ] Save, quit to the main menu, and disable Furnished Outpost Modules (keep Home & Harbor).
- [ ] Load the save. It loads. The debug console shows one error per unfinished furnished module, `Failed to place a pending outpost module. Could not find a module with the identifier "furnished_..."`, and no other errors.
- [ ] The finished furnished module is still in the outpost, with its furniture.
- [ ] The module that was under construction is gone, and its price and materials are not refunded (expected; the README warns about this).
- [ ] Save, quit to the main menu, and load the save once more. Note whether the "Failed to place a pending outpost module" error appears again (it may now name an empty identifier) and whether it stops once the build time is over.
- [ ] The bare modules can still be built from the build menu.
- [ ] Enable the mod again and load the save: it still loads.
