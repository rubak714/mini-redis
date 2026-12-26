"""Draw a bar chart as an SVG file, without a drawing library."""

from html import escape
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "docs" / "diagrams"
COLORS = ("#257de0", "#f47230", "#00b894")


def bars(name: str, title: str, subtitle: str, rows: list[tuple[str, str, float]], text) -> None:
    """rows: (label, group, value). Every group has its own colour and a legend entry."""
    groups = list(dict.fromkeys(group for _, group, _ in rows))
    left, right, width, step, top = 250, 110, 860, 34, 112 if len(groups) > 1 else 84
    height = top + step * len(rows) + 16
    longest = max(value for _, _, value in rows) or 1
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{escape(title)}" font-family="Segoe UI, Helvetica, Arial, sans-serif">',
        f'<rect width="{width}" height="{height}" rx="14" fill="#ffffff" stroke="#CBD5E1"/>',
        f'<text x="24" y="36" font-size="19" font-weight="700" fill="#191919">'
        f"{escape(title)}</text>",
        f'<text x="24" y="60" font-size="14" fill="#666666">{escape(subtitle)}</text>',
    ]
    if len(groups) > 1:
        x = 24
        for group, color in zip(groups, COLORS):
            out.append(f'<rect x="{x}" y="78" width="12" height="12" rx="3" fill="{color}"/>')
            out.append(f'<text x="{x + 18}" y="89" font-size="14" fill="#191919">{group}</text>')
            x += 40 + 8 * len(group)
    for i, (label, group, value) in enumerate(rows):
        y, length = top + i * step, (width - left - right) * value / longest
        color = COLORS[groups.index(group)]
        out += [
            f'<text x="{left - 12}" y="{y + 16}" font-size="14" fill="#191919" '
            f'text-anchor="end">{escape(label)}</text>',
            f'<text x="{left + length + 8:.1f}" y="{y + 16}" font-size="14" '
            f'fill="#191919">{text(value)}</text>',
        ]
        if value:
            flat = max(length - 3, 0)
            out.append(
                f'<path d="M{left} {y}h{flat:.1f}q3 0 3 3v16q0 3 -3 3h-{flat:.1f}z" '
                f'fill="{color}"/>'
            )
    out += [f'<path d="M{left} {top - 6}V{height - 12}" stroke="#CBD5E1"/>', "</svg>"]
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / f"{name}.svg").write_text("\n".join(out) + "\n", encoding="utf-8")


def table(header: list[str], rows: list[list]) -> None:
    print("| " + " | ".join(header) + " |")
    print("|---|" + "---:|" * (len(header) - 1))
    for row in rows:
        print("| " + " | ".join(f"{v:,}" if isinstance(v, int) else str(v) for v in row) + " |")
