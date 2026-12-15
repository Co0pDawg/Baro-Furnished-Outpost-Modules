# Changelog

## 0.1.0 (unreleased)

- Furnished Nightclub, Crew, Basin and Bathhouse modules, built from the Home & Harbor modules for game version 1.15.38.1.
- Basin: three hydroponic planters powered from an added junction box (the module's own junction box keeps its free pins for neighbouring modules), an empty supplies cabinet for seeds and fertilizer, and floor kept clear for a farmer's workstation. The added junction box cannot be picked up with the catalogue.
- Crew module: a lounge in the upper right room that counts as a leisure room.
- Furnished Admin Module 1, built from admin module 01 with the vanilla Admin_G2's furniture, and floor kept clear for an HR workstation.
- Furnished Crew Module and Furnished Basin Module are now "Furnished Crew Module 3" and "Furnished Basin Module 2": several bare modules share their names, so the furnished names carry the bare module's number.
- Draft tool (`tools/draft_layout.py`) that drafts a placement table from a bare module's vanilla twin, and `tools/module_table.py`, which writes the README module table.
- More furniture allowed (office, medical, research and shipyard pieces, storage built empty, painted backdrops that fit one room); planters and grow lights only in farming modules; added structures may not have a physics body; added containers keep no tag that makes items spawn in them.
- Generator (`tools/build_modules.py`), verifier (`tests/verify_modules.py`), plan renderer (`tools/render_plan.py`) and tests.
