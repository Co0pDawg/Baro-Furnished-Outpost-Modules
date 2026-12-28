# Changelog

## 0.1.1 (2026-12-25)

- Furnished Farming Modules 1 to 4 are rebuilt from the farming modules Home & Harbor ships now. The DLC re-saved them for game version 1.15.38.1, after 0.1.0 was built from the 1.15.12.0 save. The three medium lamps in each module (`lightfluorescentm01`) are detachable, as in the bare modules since Home & Harbor 1.29.5.0; the other lamps stay fixed, as in the bare modules. The furniture, grow lights and wiring this mod adds are unchanged.
- Furnished Farming Modules 1, 3 and 4 also take the other changes the DLC made in that save: vents carry the infestable vent data, the intake vent links to `oxygentankrefiller` as well, OR components have a new `set_falseoutput` pin, and some decorations are tagged `decoration`. Module 2 already had those.
- Furnished Farming Module 2: Home & Harbor renumbered the module's entity IDs when it re-saved it, so its placement table (`tools/layouts/farming02.toml`) now uses the new numbers.
- Built for game version 1.15.41.0 and Home & Harbor 1.29.6.0. The other 26 furnished modules are unchanged.

## 0.1.0 (2026-12-15)

- Furnished Nightclub, Crew, Basin and Bathhouse modules, built from the Home & Harbor modules for game version 1.15.38.1.
- Furnished Basin Module 2: three hydroponic planters powered from an added junction box (the module's own junction box keeps its free pins for neighbouring modules), an empty supplies cabinet for seeds and fertilizer, and floor kept clear for a farmer's workstation. The added junction box cannot be picked up with the catalogue.
- Furnished Crew Module 3: a lounge in the upper right room that counts as a leisure room.
- Furnished Admin Module 1, built from admin module 01 with the vanilla Admin_G2's furniture, and floor kept clear for an HR workstation.
- Furnished names carry the bare module's number where several bare modules share a name.
- Furnished versions of the other Admin (2 to 4), Basin (1), Crew (1, 2 and 4), Engineering (1 to 6), Farming (1 to 4), Medical (1 to 4), Research (1 and 2) and Shipyard (1 and 2) modules, 30 furnished modules in all.
- Farming modules: three grow lights over planters, powered from two added junction boxes that cannot be picked up.
- Floor kept clear for the workstation each module is meant for, and no furniture in the space of the machines the engineering and medical modules can mount (new check).
- New checks: every added planter and grow light is wired to the module's power, and no added item keeps a tag that events can act on. Pieces on hidden event layers are refused.
- Draft tool (`tools/draft_layout.py`) that drafts a placement table from a bare module's vanilla twin, and `tools/module_table.py`, which writes the README module table.
- More furniture allowed (office, medical, research and shipyard pieces, storage built empty, painted backdrops that fit one room); planters and grow lights only in farming modules; added structures may not have a physics body; added containers keep no tag that makes items spawn in them.
- Generator (`tools/build_modules.py`), verifier (`tests/verify_modules.py`), plan renderer (`tools/render_plan.py`) and tests.
