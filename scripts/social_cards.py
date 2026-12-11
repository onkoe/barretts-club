"""Generate social preview images from the metadata in Zola's built pages."""

import argparse
from dataclasses import dataclass
from functools import cache
from html import escape
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from unicodedata import normalize

from fontTools.ttLib import TTFont  # type: ignore[import-untyped]
from PIL import Image, ImageDraw, ImageFont


WIDTH, HEIGHT = 1200, 630
LEFT, RIGHT = 90, 1137
BODY_WIDTH = RIGHT - LEFT
SUBTITLE_WIDTH = 970
FOOTER_RULE_Y = 514
FOOTER_BASELINE = 574
BACKGROUND = "#0c0f0a"
TITLE_COLOR = "#e0e4d9"
SECONDARY_COLOR = "#c5cbbf"
ACCENT_COLOR = "#b2d198"
FONT_DIR = Path(__file__).resolve().parents[1] / "static" / "webfonts"
LORA = "Lora-Bold.woff2"
INTER = "InterVariable.woff2"


@dataclass(frozen=True)
class SocialCard:
    image_url: str
    title: str
    site: str
    subtitle: str
    date_label: str


@dataclass(frozen=True)
class BundledFont:
    data: bytes
    codepoints: frozenset[int]


class PageImageTags(HTMLParser):
    """Read Zola's card data and preserve the image tags for replacement."""

    def __init__(self) -> None:
        super().__init__()
        self.open_graph: str | None = None
        self.twitter: str | None = None
        self.card: SocialCard | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return

        attributes = {name: value for name, value in attrs if value is not None}
        match attributes.get("property"):
            case "twitter:image" if self.twitter is None:
                self.twitter = self.get_starttag_text()
            case "og:image" if self.open_graph is None:
                self.open_graph = self.get_starttag_text()
                if "data-card-url" in attributes:
                    self.card = SocialCard(
                        image_url=attributes["data-card-url"],
                        title=attributes["data-card-title"],
                        site=attributes["data-card-site"],
                        subtitle=attributes.get("data-card-subtitle", ""),
                        date_label=attributes.get("data-card-date", ""),
                    )


@cache
def read_font(filename: str) -> BundledFont:
    with TTFont(FONT_DIR / filename) as font:
        # decode WOFF2 so FreeType can load the same fonts on every runner
        font.flavor = None
        data = BytesIO()
        font.save(data)
        cmap: dict[int, str] | None = font.getBestCmap()
        return BundledFont(data.getvalue(), frozenset(cmap or {}))


@cache
def load_font(
    filename: str, size: int, weight: int | None = None
) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(BytesIO(read_font(filename).data), size)
    if weight is not None:
        # Inter lists optical size before weight
        font.set_variation_by_axes([14, weight])
    return font


def wrap_text(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if line and font.getlength(candidate) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines


def ellipsize(text: str, font: ImageFont.FreeTypeFont, width: int) -> str:
    if font.getlength(text) <= width:
        return text
    while font.getlength(text + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


def limit_lines(
    lines: list[str], font: ImageFont.FreeTypeFont, width: int, limit: int
) -> list[str]:
    visible = lines[:limit]
    if len(lines) > limit:
        visible[-1] += "…"
    return [ellipsize(line, font, width) for line in visible]


def fit_title(title: str) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    for size in (88, 80, 72, 64, 56):
        font = load_font(LORA, size)
        lines = wrap_text(title, font, BODY_WIDTH)
        if len(lines) > 3 or any(font.getlength(line) > BODY_WIDTH for line in lines):
            continue
        if len(lines) == 3 and " " not in lines[-1]:
            continue
        return font, lines

    font = load_font(LORA, 48)
    lines = wrap_text(title, font, BODY_WIDTH)
    return font, limit_lines(lines, font, BODY_WIDTH, 3)


def fit_subtitle(subtitle: str, font: ImageFont.FreeTypeFont) -> list[str]:
    codepoints = read_font(INTER).codepoints
    # avoid missing-glyph boxes, for example when a description includes emoji
    subtitle = "".join(
        char
        for char in normalize("NFC", subtitle)
        if char.isspace() or ord(char) in codepoints
    )
    lines = wrap_text(subtitle, font, SUBTITLE_WIDTH)
    return limit_lines(lines, font, SUBTITLE_WIDTH, 2)


def render_card(card: SocialCard, path: Path) -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 29, HEIGHT - 1), fill=ACCENT_COLOR)

    title_font, title_lines = fit_title(card.title)
    subtitle_font = load_font(INTER, 42, 460)
    subtitle_lines = fit_subtitle(card.subtitle, subtitle_font)
    title_line_height = round(title_font.size * 1.11)
    subtitle_line_height = 57
    subtitle_gap = 25 if subtitle_lines else 0
    body_height = (
        title_line_height * len(title_lines)
        + subtitle_gap
        + subtitle_line_height * len(subtitle_lines)
    )
    body_top = (FOOTER_RULE_Y - body_height) // 2

    title_baseline = body_top + round(title_font.size * 0.76)
    for index, line in enumerate(title_lines):
        y = title_baseline + index * title_line_height
        draw.text((LEFT, y), line, font=title_font, fill=TITLE_COLOR, anchor="ls")

    subtitle_top = body_top + title_line_height * len(title_lines) + subtitle_gap
    subtitle_baseline = subtitle_top + 33
    for index, line in enumerate(subtitle_lines):
        y = subtitle_baseline + index * subtitle_line_height
        draw.text(
            (LEFT, y), line, font=subtitle_font, fill=SECONDARY_COLOR, anchor="ls"
        )

    draw.line((LEFT, FOOTER_RULE_Y, RIGHT, FOOTER_RULE_Y), fill="#30392c", width=3)
    site_font = load_font(INTER, 38, 660)
    date_font = load_font(INTER, 38, 450)
    draw.text(
        (LEFT, FOOTER_BASELINE),
        card.site,
        font=site_font,
        fill=ACCENT_COLOR,
        anchor="ls",
    )
    draw.text(
        (RIGHT, FOOTER_BASELINE),
        card.date_label,
        font=date_font,
        fill=SECONDARY_COLOR,
        anchor="rs",
    )
    image.save(path)


def image_meta(name: str, value: str | int) -> str:
    return f'<meta property="{name}" content="{escape(str(value), quote=True)}" />'


def build_card(page: Path) -> bool:
    """Return whether this page received a card."""
    html = page.read_text(encoding="utf-8")
    tags = PageImageTags()
    tags.feed(html.partition("</head>")[0])
    card = tags.card
    if card is None:
        return False
    if tags.open_graph is None or tags.twitter is None:
        raise ValueError(f"Missing social image tags in {page}")

    alt_text = " — ".join(part for part in (card.title, card.subtitle) if part)
    open_graph = (
        image_meta("og:image", card.image_url),
        image_meta("og:image:width", WIDTH),
        image_meta("og:image:height", HEIGHT),
        image_meta("og:image:alt", alt_text),
    )
    twitter = (
        image_meta("twitter:image", card.image_url),
        image_meta("twitter:image:alt", alt_text),
    )
    html = html.replace(tags.open_graph, "\n    ".join(open_graph), 1)
    html = html.replace(tags.twitter, "\n    ".join(twitter), 1)

    render_card(card, page.with_name("social-card.png"))
    page.write_text(html, encoding="utf-8")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path("public"))
    directory: Path = parser.parse_args().directory
    count = sum(build_card(page) for page in sorted(directory.rglob("index.html")))
    if not count:
        parser.error(
            f"No social card metadata found in {directory}. Build with Zola first."
        )
    print(f"Generated {count} social cards in {directory}.")


if __name__ == "__main__":
    main()
