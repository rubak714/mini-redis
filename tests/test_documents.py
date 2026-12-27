"""The documents make promises too, so they are tested like the code."""

import re
from pathlib import Path

import pytest

from miniredis.commands import COMMANDS
from scripts.badges import BADGES, FOLDER, badge

ROOT = Path(__file__).resolve().parent.parent
PAGES = [
    ROOT / "README.md",
    ROOT / "SECURITY.md",
    ROOT / "CHANGELOG.md",
    *ROOT.glob("docs/**/*.md"),
]


def anchors(page: Path) -> set[str]:
    """The jump targets that GitHub makes from the headings."""
    text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.DOTALL)
    headings = re.findall(r"^#+ (.*)$", text, flags=re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.relative_to(ROOT).as_posix())
def test_links_and_pictures_lead_somewhere(page):
    text = page.read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)]+)\)", text) + re.findall(r'href="([^"]+)"', text)
    for target in links:
        if target.startswith(("http:", "https:")):
            continue
        path, _, anchor = target.partition("#")
        destination = page.parent / path if path else page
        assert destination.exists(), target
        if anchor:
            assert anchor in anchors(destination), target


def test_readme_lists_exactly_the_commands_that_exist():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    table = readme.split("<!-- commands:start -->")[1].split("<!-- commands:end -->")[0]
    listed = re.findall(r"<code>([A-Z]+)</code>", table)
    assert sorted(listed) == sorted(name.decode() for name in COMMANDS)
    assert f"![{len(COMMANDS)} commands]" in readme


def test_badges_are_up_to_date():
    for name, content in BADGES.items():
        assert (FOLDER / f"{name}.svg").read_text(encoding="utf-8") == badge(*content), name


def test_all_tables_in_the_readme_have_the_same_columns():
    tables = (ROOT / "README.md").read_text(encoding="utf-8").split("<table>")[1:]
    assert len({tuple(re.findall(r'<th width="(\d+)"', table)) for table in tables}) == 1
