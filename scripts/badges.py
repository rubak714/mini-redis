"""Draw the badges of the README as files, so that no other website has to answer.

    python -m scripts.badges

The number of commands comes from the server itself, so the badge cannot be out of date.
"""

from html import escape
from pathlib import Path

from miniredis.commands import COMMANDS

FOLDER = Path(__file__).resolve().parent.parent / "docs" / "badges"
BADGES = {
    "python": ("Python", "3.12 to 3.14", "#2563EB"),
    "protocol": ("protocol", "Redis RESP2", "#C2410C"),
    "commands": ("commands", str(len(COMMANDS)), "#6D28D9"),
    "dependencies": ("needs to install", "nothing", "#0F766E"),
    "systems": ("tested on", "Linux, Windows, macOS", "#A16207"),
    "license": ("license", "MIT", "#BE185D"),
}


def width_of(text: str) -> int:
    """About as wide as the text is in Verdana, size 12."""
    return round(sum(11 if c in "mwMW" else 4 if c in "il.,: I" else 7.4 for c in text))


def badge(label: str, value: str, color: str) -> str:
    """Fixed text lengths keep the text inside its box, whatever font the reader has."""
    left, right = width_of(label), width_of(value)
    split, width = left + 16, left + right + 32
    text = f"{escape(label)}: {escape(value)}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="24" role="img" '
        f'aria-label="{text}"><title>{text}</title>'
        f'<clipPath id="r"><rect width="{width}" height="24" rx="5"/></clipPath>'
        f'<g clip-path="url(#r)"><path fill="#334155" d="M0 0h{split}v24H0z"/>'
        f'<path fill="{color}" d="M{split} 0h{right + 16}v24H{split}z"/></g>'
        f'<g fill="#fff" font-family="Verdana, DejaVu Sans, sans-serif" font-size="12">'
        f'<text x="8" y="16" textLength="{left}">{escape(label)}</text>'
        f'<text x="{split + 8}" y="16" textLength="{right}">{escape(value)}</text></g></svg>\n'
    )


def main() -> None:
    FOLDER.mkdir(exist_ok=True)
    for name, content in BADGES.items():
        (FOLDER / f"{name}.svg").write_text(badge(*content), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
