"""The README module table: written from the tables, and stale when it differs."""

from __future__ import annotations

from pathlib import Path

import build_modules as bm
import module_table as mt
import pytest
import world


def _readme(table: str = "old") -> str:
    return f"# Mod\n\n{mt.START}\n{table}\n{mt.END}\n\nMore text.\n"


def test_table_has_one_row_per_module() -> None:
    lay = world.layout(lambda d: d.update(summary="a chair, a cabinet"))
    module = world.build(lay)
    assert mt.table([module], world.game()).splitlines() == [
        *mt.HEADER,
        "| Furnished Test Module | Test Module (`testmodule`) | 500 | "
        f"{world.PRICE} | a chair, a cabinet (4 pieces, 1 wire) |",
    ]


def test_replace_table_keeps_the_rest_of_the_readme() -> None:
    assert mt.replace_table(_readme(), "new") == _readme("new")


@pytest.mark.parametrize(
    "text",
    ["no markers", f"{mt.END}\n{mt.START}", f"{mt.START}\n{mt.START}\n{mt.END}"],
)
def test_readme_without_one_pair_of_markers_is_refused(text: str) -> None:
    with pytest.raises(bm.BuildError, match="module-table start marker"):
        mt.replace_table(text, "new")


def test_stale_table_is_found(tmp_path: Path) -> None:
    module = world.build()
    readme = tmp_path / "README.md"
    readme.write_text(_readme(), encoding="utf-8")
    assert mt.stale(readme, [module], world.game())
    readme.write_text(_readme(mt.table([module], world.game())), encoding="utf-8")
    assert not mt.stale(readme, [module], world.game())
