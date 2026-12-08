#!/usr/bin/env python3
"""Generate local Shields.io-style flat-square SVG badges and update README.md."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import unicodedata
from urllib.error import URLError
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = REPO_ROOT / "assets" / "badges"
DEFAULT_ICONS_PATH = Path(__file__).resolve().parent / "badge_icons.json"
DEFAULT_README_PATH = REPO_ROOT / "README.md"

BADGE_HEIGHT = 20
LABEL_BG = "#555"
LOGO_SIZE = 14
LOGO_PADDING = 3
HORIZONTAL_PADDING = 5
FONT_FAMILY = "Verdana,Geneva,DejaVu Sans,sans-serif"

# Approximate Verdana 11px glyph widths in pixels (derived from standard metrics).
_ASCII_WIDTHS: dict[str, float] = {
    " ": 3.9,
    "!": 4.3,
    '"': 5.0,
    "#": 9.0,
    "$": 7.0,
    "%": 11.8,
    "&": 8.0,
    "'": 3.0,
    "(": 5.0,
    ")": 5.0,
    "*": 7.0,
    "+": 9.0,
    ",": 4.0,
    "-": 5.0,
    ".": 4.0,
    "/": 5.0,
    "0": 7.0,
    "1": 7.0,
    "2": 7.0,
    "3": 7.0,
    "4": 7.0,
    "5": 7.0,
    "6": 7.0,
    "7": 7.0,
    "8": 7.0,
    "9": 7.0,
    ":": 5.0,
    ";": 5.0,
    "<": 9.0,
    "=": 9.0,
    ">": 9.0,
    "?": 6.0,
    "@": 11.0,
    "A": 7.5,
    "B": 7.5,
    "C": 7.7,
    "D": 8.5,
    "E": 7.0,
    "F": 6.3,
    "G": 8.5,
    "H": 8.3,
    "I": 4.6,
    "J": 5.0,
    "K": 7.6,
    "L": 6.1,
    "M": 9.3,
    "N": 8.2,
    "O": 8.7,
    "P": 6.6,
    "Q": 8.7,
    "R": 7.6,
    "S": 7.5,
    "T": 6.8,
    "U": 8.1,
    "V": 7.5,
    "W": 10.9,
    "X": 7.5,
    "Y": 6.8,
    "Z": 7.5,
    "[": 5.0,
    "\\": 5.0,
    "]": 5.0,
    "^": 9.0,
    "_": 7.0,
    "`": 7.0,
    "a": 6.6,
    "b": 6.9,
    "c": 5.7,
    "d": 6.9,
    "e": 6.6,
    "f": 3.9,
    "g": 6.9,
    "h": 7.0,
    "i": 3.0,
    "j": 3.8,
    "k": 6.5,
    "l": 3.0,
    "m": 10.7,
    "n": 7.0,
    "o": 6.7,
    "p": 6.9,
    "q": 6.9,
    "r": 4.7,
    "s": 5.7,
    "t": 4.3,
    "u": 7.0,
    "v": 6.5,
    "w": 9.0,
    "x": 6.5,
    "y": 6.5,
    "z": 5.8,
    "{": 7.0,
    "|": 5.0,
    "}": 7.0,
    "~": 9.0,
}

_NAMED_COLORS: dict[str, str] = {
    "white": "#ffffff",
    "black": "#000000",
}


@dataclass(frozen=True)
class BadgeSpec:
    slug: str
    label: str
    message: str
    color: str
    alt: str
    logo: str | None = None
    logo_color: str = "white"
    href: str | None = None


@dataclass(frozen=True)
class ToolboxCategory:
    name: str
    badges: tuple[BadgeSpec, ...]


TOOLBOX: tuple[ToolboxCategory, ...] = (
    ToolboxCategory(
        "OS",
        (
            BadgeSpec("cachyos-laptop", "CachyOS", "laptop", "00AA88", "CachyOS laptop badge", logo="cachyos"),
            BadgeSpec("cachyos-desktop", "CachyOS", "desktop", "00AA88", "CachyOS desktop badge", logo="cachyos"),
            BadgeSpec("ubuntu", "Ubuntu", "AI dev", "E95420", "Ubuntu badge", logo="ubuntu"),
        ),
    ),
    ToolboxCategory(
        "Desktop Stack",
        (
            BadgeSpec("niri", "niri", "Wayland compositor", "D55C44", "niri badge", href="https://github.com/YaLTeR/niri"),
            BadgeSpec("noctalia", "noctalia", "Wayland shell", "5A6788", "noctalia badge", href="https://github.com/noctalia-dev/noctalia-shell"),
            BadgeSpec("zen", "Zen", "browser", "2F7D8C", "Zen browser badge", logo="zenbrowser", href="https://github.com/zen-browser/desktop"),
        ),
    ),
    ToolboxCategory(
        "Languages",
        (
            BadgeSpec("python", "Python", "main language", "3776AB", "Python badge", logo="python"),
            BadgeSpec("go", "Go", "favorite language", "00ADD8", "Go badge", logo="go"),
            BadgeSpec("c", "C", "systems curiosity", "A8B9CC", "C badge", logo="c", logo_color="black"),
            BadgeSpec("java", "Java", "backend development", "E76F00", "Java badge", logo="openjdk"),
        ),
    ),
    ToolboxCategory(
        "IDE",
        (
            BadgeSpec("zed", "Zed", "code editor", "084CCF", "Zed badge", logo="zedindustries"),
            BadgeSpec("intellij-idea", "IntelliJ IDEA", "IDE", "000000", "IntelliJ IDEA badge", logo="intellijidea"),
        ),
    ),
    ToolboxCategory(
        "Agent",
        (
            BadgeSpec("command-code", "Command Code", "Coding plan", "8E6AC8", "Command Code badge", href="https://commandcode.ai/"),
            BadgeSpec("oh-my-pi", "Oh My Pi", "agent harness", "E87722", "Oh My Pi badge", href="https://github.com/can1357/oh-my-pi"),
            BadgeSpec("pi", "pi", "Oh My Pi native agent", "D97706", "pi badge", href="https://github.com/can1357/oh-my-pi"),
            BadgeSpec("orca", "Orca", "agent workspace", "0284C7", "Orca badge", href="https://github.com/stablyai/orca"),
        ),
    ),
    ToolboxCategory(
        "Tools",
        (
            BadgeSpec("git", "Git", "version control", "F05032", "Git badge", logo="git"),
            BadgeSpec("uv", "uv", "Python package manager", "DE5FE9", "uv badge", logo="uv"),
            BadgeSpec("docker", "Docker", "reproducible envs", "2496ED", "Docker badge", logo="docker"),
            BadgeSpec("neovim", "Neovim", "text editor", "57A143", "Neovim badge", logo="neovim"),
            BadgeSpec("emacs", "Emacs", "extensible editor", "7F5AB6", "Emacs badge", logo="gnuemacs"),
            BadgeSpec("typora", "Typora", "Markdown editor", "4BADE8", "Typora badge"),
            BadgeSpec("obsidian", "Obsidian", "knowledge base", "7C3AED", "Obsidian badge", logo="obsidian"),
            BadgeSpec("yazi", "yazi", "file manager", "F59E0B", "yazi badge"),
            BadgeSpec("qbittorrent", "qBittorrent", "BitTorrent client", "2F67BA", "qBittorrent badge", logo="qbittorrent"),
        ),
    ),
    ToolboxCategory(
        "AI",
        (
            BadgeSpec("deepseek", "DeepSeek", "LLM", "4D6BFE", "DeepSeek badge", logo="deepseek", href="https://chat.deepseek.com/"),
            BadgeSpec("chatgpt", "ChatGPT", "AI assistant", "10A37F", "ChatGPT badge", href="https://chatgpt.com/"),
        ),
    ),
    ToolboxCategory(
        "Research",
        (
            BadgeSpec("probability", "Probability", "theory", "4B8BBE", "Probability theory badge"),
            BadgeSpec("distributed", "Distributed", "computing", "00A98F", "Distributed computing badge"),
            BadgeSpec("deep-learning", "Deep Learning", "neural networks", "6C5CE7", "Deep Learning badge"),
        ),
    ),
    ToolboxCategory(
        "VM",
        (
            BadgeSpec("qemu", "QEMU", "emulator", "FF6600", "QEMU badge", logo="qemu"),
            BadgeSpec("kvm", "KVM", "hypervisor", "E8482C", "KVM badge"),
            BadgeSpec("virt-viewer", "virt-viewer", "VM viewer", "3182CE", "virt-viewer badge"),
            BadgeSpec("virt-manager", "virt-manager", "VM manager", "2B6CB0", "virt-manager badge"),
        ),
    ),
    ToolboxCategory(
        "Compatibility",
        (
            BadgeSpec("proton", "Proton", "compatibility layer", "66C0F4", "Proton badge"),
            BadgeSpec("lutris", "Lutris", "game launcher", "FF9900", "Lutris badge", logo="lutris"),
            BadgeSpec("wine", "Wine", "Windows compatibility", "800000", "Wine badge", logo="wine"),
        ),
    ),
    ToolboxCategory(
        "Reader",
        (
            BadgeSpec("lektra", "lektra", "PDF reader (dev)", "81A1C1", "lektra badge", href="https://github.com/dheerajshenoy/lektra"),
            BadgeSpec("sioyek", "sioyek", "PDF reader", "5E81AC", "sioyek badge", href="https://github.com/ahrm/sioyek"),
            BadgeSpec("zathura", "zathura", "PDF reader", "4C566A", "zathura badge", href="https://github.com/pwmt/zathura"),
            BadgeSpec("foliate", "foliate", "ePub reader", "D97706", "foliate badge", href="https://github.com/johnfactotum/foliate"),
            BadgeSpec("readest", "readest", "eBook reader", "2563EB", "readest badge", href="https://github.com/readest/readest"),
            BadgeSpec("koreader", "KOReader", "eBook reader", "6B7280", "KOReader badge", href="https://github.com/koreader/koreader"),
        ),
    ),
    ToolboxCategory(
        "Games",
        (
            BadgeSpec("slay-the-spire", "Slay the Spire", "card climber", "BB3131", "Slay the Spire badge"),
            BadgeSpec("counter-strike-2", "Counter-Strike 2", "tactical FPS", "000000", "Counter-Strike 2 badge", logo="counterstrike"),
            BadgeSpec("galgame", "galgame", "visual novels", "F06292", "galgame badge"),
        ),
    ),
    ToolboxCategory(
        "Oshi",
        (
            BadgeSpec("yuri", "Yuri", "enthusiast", "FF69B4", "Yuri enthusiast badge"),
            BadgeSpec("touhou-hifuu", "東方Project", "秘封倶楽部が好き", "8E6AC8", "Touhou Project Hifuu Club badge"),
            BadgeSpec("komari-chika", "負けヒロイン", "小鞠知花推し", "F08AB3", "Chika Komari badge"),
            BadgeSpec("shuu-kura", "週に一度クラスメイトを買う話", "最推し軽小説", "E75480", "Shuu ni Ichido Classmate wo Kau Hanashi badge"),
            BadgeSpec("yagate-kimi-ni-naru", "やがて君になる", "推し", "6FA8DC", "Yagate Kimi ni Naru badge"),
            BadgeSpec("adachi-to-shimamura", "安達としまむら", "推し", "F79AC0", "Adachi to Shimamura badge"),
        ),
    ),
)


def normalize_color(color: str) -> str:
    lowered = color.strip().lower()
    if lowered in _NAMED_COLORS:
        return _NAMED_COLORS[lowered]
    cleaned = color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(ch * 2 for ch in cleaned)
    return f"#{cleaned.lower()}"


def text_color_for_background(hex_color: str) -> str:
    cleaned = normalize_color(hex_color).lstrip("#")
    r, g, b = (int(cleaned[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    # Perceived brightness (Shields.io threshold ~ 0.69)
    brightness = 0.299 * r + 0.587 * g + 0.114 * b
    return "#333" if brightness > 0.69 else "#fff"


def measure_text(text: str) -> tuple[float, bool]:
    """Return (width_px, is_ascii_only) for Verdana 11px."""
    total = 0.0
    ascii_only = True
    for ch in text:
        if ch in _ASCII_WIDTHS:
            total += _ASCII_WIDTHS[ch]
        elif unicodedata.east_asian_width(ch) in ("W", "F"):
            total += 11.4
            ascii_only = False
        else:
            total += 7.0
            if ord(ch) >= 128:
                ascii_only = False
    # Round up to an odd integer like Shields.io for crisp pixel alignment.
    rounded = int(total + 0.99)
    if rounded % 2 == 0:
        rounded += 1
    return float(rounded), ascii_only


def render_badge_svg(spec: BadgeSpec, icon_path: str | None = None) -> str:
    label_text_w, label_ascii = measure_text(spec.label)
    msg_text_w, msg_ascii = measure_text(spec.message)

    has_logo = bool(icon_path)
    logo_space = (LOGO_SIZE + LOGO_PADDING) if has_logo else 0

    left_width = int(label_text_w) + HORIZONTAL_PADDING * 2 + logo_space
    right_width = int(msg_text_w) + HORIZONTAL_PADDING * 2
    total_width = left_width + right_width

    label_x = int(((left_width + logo_space) / 2.0) * 10)
    msg_x = int((left_width + right_width / 2.0) * 10)

    msg_bg = normalize_color(spec.color)
    msg_fg = text_color_for_background(msg_bg)
    logo_fill = normalize_color(spec.logo_color)

    title = escape(f"{spec.label}: {spec.message}")
    label_escaped = escape(spec.label)
    msg_escaped = escape(spec.message)

    logo_element = ""
    if has_logo and icon_path:
        scale = LOGO_SIZE / 24.0
        logo_element = (
            f'  <g transform="translate({HORIZONTAL_PADDING}, 3) scale({scale:.6f})">\n'
            f'    <path fill="{logo_fill}" d="{escape(icon_path)}"/>\n'
            f"  </g>\n"
        )

    label_len_attr = f' textLength="{int(label_text_w * 10)}"' if label_ascii else ""
    msg_len_attr = f' textLength="{int(msg_text_w * 10)}"' if msg_ascii else ""

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_width}" height="{BADGE_HEIGHT}" role="img" aria-label="{title}">\n'
        f"  <title>{title}</title>\n"
        f'  <g shape-rendering="crispEdges">\n'
        f'    <rect width="{left_width}" height="{BADGE_HEIGHT}" fill="{LABEL_BG}"/>\n'
        f'    <rect x="{left_width}" width="{right_width}" height="{BADGE_HEIGHT}" fill="{msg_bg}"/>\n'
        f"  </g>\n"
        f"{logo_element}"
        f'  <g fill="#fff" text-anchor="middle" font-family="{FONT_FAMILY}" text-rendering="geometricPrecision" font-size="110">\n'
        f'    <text x="{label_x}" y="140" transform="scale(.1)" fill="#fff"{label_len_attr}>{label_escaped}</text>\n'
        f'    <text x="{msg_x}" y="140" transform="scale(.1)" fill="{msg_fg}"{msg_len_attr}>{msg_escaped}</text>\n'
        f"  </g>\n"
        f"</svg>\n"
    )


def load_icons(icons_path: Path) -> dict[str, str]:
    if not icons_path.exists():
        return {}
    return json.loads(icons_path.read_text(encoding="utf-8"))


def fetch_missing_icons(icons_path: Path) -> dict[str, str]:
    icons = load_icons(icons_path)
    needed = sorted({badge.logo for cat in TOOLBOX for badge in cat.badges if badge.logo})
    missing = [slug for slug in needed if slug not in icons]
    if not missing:
        return icons

    path_re = re.compile(r'<path[^>]*\bd="([^"]+)"')
    for slug in missing:
        url = f"https://cdn.simpleicons.org/{slug}"
        req = Request(url, headers={"User-Agent": "Eurekaimer-Badge-Generator/1.0"})
        try:
            with urlopen(req, timeout=15) as resp:
                svg_text = resp.read().decode("utf-8")
        except URLError as exc:
            raise RuntimeError(f"Failed to fetch Simple Icons SVG for '{slug}': {exc}") from exc
        match = path_re.search(svg_text)
        if not match:
            raise RuntimeError(f"No <path d='...'> found in Simple Icons SVG for '{slug}'")
        icons[slug] = match.group(1)

    icons_path.write_text(
        json.dumps(dict(sorted(icons.items())), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return icons


def render_toolbox_markdown(badge_dir_rel: str = "./assets/badges") -> str:
    lines = [
        "| Category | Badges |",
        "| :---: | :---: |",
    ]
    for category in TOOLBOX:
        rendered_items: list[str] = []
        for badge in category.badges:
            img = f'<img src="{badge_dir_rel}/{badge.slug}.svg" alt="{badge.alt}">'
            if badge.href:
                rendered_items.append(f'<a href="{badge.href}">{img}</a>')
            else:
                rendered_items.append(img)
        lines.append(f"| **{category.name}** | {' '.join(rendered_items)} |")
    return "\n".join(lines)


def update_readme_toolbox(readme_path: Path, badge_dir_rel: str = "./assets/badges") -> bool:
    content = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"(## My toolbox\n\n)(\| Category \| Badges \|\n\| :---: \| :---: \|\n(?:\| \*\*[^\n]+\n)+)",
        re.MULTILINE,
    )
    match = pattern.search(content)
    if not match:
        raise RuntimeError(f"Could not find '## My toolbox' table in {readme_path}")

    new_table = render_toolbox_markdown(badge_dir_rel) + "\n"
    updated = content[: match.start(2)] + new_table + content[match.end(2) :]
    if updated == content:
        return False
    readme_path.write_text(updated, encoding="utf-8")
    return True


def generate_all_badges(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    icons_path: Path = DEFAULT_ICONS_PATH,
    readme_path: Path | None = DEFAULT_README_PATH,
    fetch_icons: bool = False,
) -> list[Path]:
    icons = fetch_missing_icons(icons_path) if fetch_icons else load_icons(icons_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    expected_files: set[str] = set()
    written: list[Path] = []
    for category in TOOLBOX:
        for badge in category.badges:
            filename = f"{badge.slug}.svg"
            expected_files.add(filename)
            icon_path = icons.get(badge.logo) if badge.logo else None
            svg = render_badge_svg(badge, icon_path=icon_path)
            out_path = output_dir / filename
            out_path.write_text(svg, encoding="utf-8")
            written.append(out_path)

    # Remove stale generated SVGs no longer in TOOLBOX.
    for existing in output_dir.glob("*.svg"):
        if existing.name not in expected_files:
            existing.unlink()

    if readme_path is not None:
        update_readme_toolbox(readme_path)

    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate local toolbox SVG badges.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--icons-path", type=Path, default=DEFAULT_ICONS_PATH)
    parser.add_argument("--readme", type=Path, default=DEFAULT_README_PATH)
    parser.add_argument("--no-readme", action="store_true", help="Do not update README.md")
    parser.add_argument("--fetch-icons", action="store_true", help="Fetch missing Simple Icons SVG paths")
    args = parser.parse_args()

    written = generate_all_badges(
        output_dir=args.output_dir,
        icons_path=args.icons_path,
        readme_path=None if args.no_readme else args.readme,
        fetch_icons=args.fetch_icons,
    )
    print(f"Generated {len(written)} badges in {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
