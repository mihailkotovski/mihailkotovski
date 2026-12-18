"""Build the profile cards with Python 3.10+ and the GitHub GraphQL API."""
from base64 import b64encode
from collections import Counter
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
import json
import os
import textwrap
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "design"
ASSETS = ROOT / "assets"
USER = "mihailkotovski"
HOME = "https://github.com/" + USER
PROJECTS = json.loads((DESIGN / "projects.json").read_text("utf-8"))
ICONS = json.loads((DESIGN / "icons.json").read_text("utf-8"))
COLORS = {
    # background, surface, inset, heading, body, primary, secondary, on-primary
    "dark": ("#262320", "#24211f", "#38312b", "#fff6e5", "#d8cbbf", "#ff8f46", "#ffe4b2", "#271d16"),
    "light": ("#fff0d9", "#fff6e8", "#f5e1c4", "#382617", "#674e39", "#b44006", "#7d501a", "#fff6e3"),
}
STACK = [
    ("Desktop", ["Qt", ".NET 8", "WPF"]),
    ("Android", ["Java", "Android SDK"]),
    ("Graphics", ["Direct3D 11", "HLSL"]),
    ("Tools", ["Git", "CMake", "Gradle"]),
]


def github():
    query = """
    query($user: String!, $after: String) {
      user(login: $user) {
        followers { totalCount }
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount contributionLevel } }
          }
        }
        repositories(first: 50, after: $after, privacy: PUBLIC, ownerAffiliations: OWNER) {
          pageInfo { endCursor hasNextPage }
          nodes {
            name isFork stargazerCount
            languages(first: 30, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name } }
            }
          }
        }
      }
    }"""
    after = None
    repos = []
    while True:
        body = json.dumps(dict(query=query, variables=dict(user=USER, after=after))).encode()
        request = Request("https://api.github.com/graphql", data=body, headers={
            "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
            "Content-Type": "application/json", "User-Agent": "profile-cards",
        })
        with urlopen(request, timeout=40) as response:
            result = json.load(response)
        if result.get("errors"):
            raise RuntimeError([e["message"] for e in result["errors"]])
        user = result["data"]["user"]
        repos.extend(user["repositories"]["nodes"])
        page = user["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        after = page["endCursor"]
    stars, languages = {}, Counter()
    for repo in repos:
        if repo["isFork"]:
            continue
        stars[repo["name"]] = repo["stargazerCount"]
        if repo["name"] != USER:
            for edge in repo["languages"]["edges"]:
                languages[edge["node"]["name"]] += edge["size"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]]
    active = "".join("1" if d["contributionCount"] else "0" for d in days)
    runs = active.removesuffix("0").split("0")
    metrics = [sum(stars.values()), calendar["totalContributions"], len(repos), user["followers"]["totalCount"]]
    print("Public stats:", metrics)
    return dict(stars=stars, metrics=metrics, languages=languages,
                streak=[len(runs[-1]), max(map(len, runs)), active.count("1")],
                weeks=calendar["weeks"][-12:])


def avatar():
    # Keep a copy of the public profile avatar inside the SVG so it works as an image.
    with urlopen(f"https://github.com/{USER}.png?size=320", timeout=30) as resp:
        media = resp.headers.get_content_type()
        if media not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
            raise ValueError("Unexpected avatar format")
        return "data:" + media + ";base64," + b64encode(resp.read()).decode("ascii")


def box(x, y, w, h, r, color):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>'


def text(x, y, value, size, color, weight=400, align="start", spacing=0):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{align}" letter-spacing="{spacing}">{escape(str(value))}</text>')


def icon(key, x, y, size, color):
    return (f'<g transform="translate({x} {y}) scale({size/24:.4f})" color="{color}" '
            'fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
            f'stroke-linejoin="round">{ICONS[key]}</g>')


def wave(x, y, n, color):
    d = f'M{x} {y}q9 -10 18 0' + 't18 0' * (n - 1)
    return f'<path d="{d}" fill="none" stroke="{color}" opacity=".72" stroke-width="3" stroke-linecap="round"/>'


def pill(x, y, width, value, color, bg, size=16):
    return box(x, y, width, 31, 16, bg) + text(x+width/2, y+21, value, size, color, 600, "middle")


class Cards:
    def __init__(self, mode):
        self.mode = mode
        self.dark = mode == "dark"
        self.base, self.face, self.inner, self.ink, self.dim, self.a, self.b, self.disc = COLORS[mode]

    def save(self, name, width, height, parts):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
               f'viewBox="0 0 {width} {height}" font-family="Arial, Liberation Sans, sans-serif">\n'
               + "\n".join(parts) + "\n</svg>\n")
        ET.fromstring(svg)
        (ASSETS / f"{name}-{self.mode}.svg").write_text(svg, encoding="utf-8", newline="\n")

    def heading(self, key, label):
        return icon(key, 28, 27, 26, self.a) + text(65, 49, label, 26, self.ink, 700, spacing=-0.9)

    def hero(self, photo, compact=False):
        art = (DESIGN / "kitten.svg").read_text("utf-8").split(">", 1)[1].split("</svg>")[0]
        for name, value in [("a", self.a), ("b", self.b), ("disc", self.disc)]:
            art = art.replace(f"var(--{name})", value)
        w, h = (448, 218) if compact else (804, 224)
        scale = .68 if compact else 1.08
        x, y = (257, 25) if compact else (497, 3)
        left = 22 if compact else 35
        size = 32 if compact else 49
        parts = [
            '<defs><radialGradient id="glow" cx=".82" cy=".55" r=".49">'
            f'<stop stop-color="{self.a}" stop-opacity=".2"/><stop offset="1" stop-color="{self.a}" stop-opacity="0"/>'
            f'</radialGradient><clipPath id="crop">{box(left, 23, 30, 30, 15, "white")}</clipPath></defs>',
            box(0, 0, w, h, 32, self.base), box(0, 0, w, h, 32, "url(#glow)"),
            f'<image href="{photo}" x="{left}" y="23" height="30" width="30" clip-path="url(#crop)"/>',
            text(left+39, 44, "@"+USER, 16, self.b, 600),
            f'<text x="{left}" y="{93 if compact else 108}" font-size="{size}" font-weight="700" '
            f'letter-spacing="{-1.4 if compact else -2.3}" fill="{self.ink}">Hey, I’m <tspan fill="{self.a}">Misha</tspan></text>',
            f'<g transform="translate({x} {y}) scale({scale})">{art}</g>',
        ]
        lines = ["I build Windows apps", "and Telegram clients."] if compact else ["I build Windows apps and Telegram clients."]
        for i, line in enumerate(lines):
            parts.append(text(left, (121 if compact else 143)+i*23, line, 19, self.ink))
        for i, (label, length) in enumerate([("C#", 57), ("C++", 66), ("Lua", 60), ("Java", 65)]):
            parts.append(pill(left, 166 if compact else 168, length, label,
                              self.b if i%2 else self.a, self.inner if i%2 else ("#472f20" if self.dark else "#f9d6b7")))
            left += length+8
        self.save("hero-small" if compact else "hero", w, h, parts)

    def intro(self):
        parts = [box(0, 0, 396, 246, 30, self.face), self.heading("heart", "About me")]
        for i, line in enumerate(["Just a regular guy who loves cats", "and listening to music.", "Please don’t give me too much shit."]):
            parts.append(text(28, 94+i*29+(15 if i==2 else 0), line, 19, self.b if i==2 else self.dim))
        self.save("about", 396, 246, parts)
        parts = [box(0, 0, 396, 246, 30, self.face), self.heading("code", "Tech stack")]
        for i, (label, tags) in enumerate(STACK):
            y = 73 + i*39
            parts.append(text(27, y+21, label, 16, self.dim))
            x = 119
            for tag in tags:
                width = 25 + len(tag)*9
                parts.append(pill(x, y, width, tag, self.b, self.inner, 15))
                x += width+6
        self.save("stack", 396, 246, parts)
        self.save("projects", 804, 70, [box(0, 0, 804, 70, 27, self.base), icon("grid", 29, 22, 26, self.a),
                  text(66, 44, "Selected projects", 26, self.ink, 700, spacing=-.8), wave(294, 35, 26, self.a)])
        self.save("projects-small", 448, 70, [box(0, 0, 448, 70, 27, self.base), icon("grid", 29, 22, 26, self.a),
                  text(66, 44, "Selected projects", 26, self.ink, 700, spacing=-.8), wave(294, 35, 7, self.a)])
        for width, n in [(804, 13), (448, 3)]:
            mid = width // 2
            self.save("more" if width==804 else "more-small", width, 84, [
                box(0, 0, width, 84, 42, self.base), wave(mid-139-18*n, 42, n, self.a),
                wave(mid+139, 42, n, self.a), box(mid-118, 16, 236, 52, 26, self.a),
                icon("book", mid-96, 32, 20, self.disc), text(mid, 48, "All repositories", 18, self.disc, 700, "middle"),
                icon("arrow", mid+76, 32, 20, self.disc)])

    def project(self, i, project, stars):
        name, slug = project["name"], project["icon"]
        warm = i in (0, 2, 5)
        accent = self.a if warm else self.b
        tile = "#ff9957" if warm else "#ffe1aa"
        scale = .91 if i < 2 else 1
        art = ICONS[slug].replace("var(--tile)", tile)
        parts = [
            f'<defs><linearGradient id="shade" x2=".8" y2=".6"><stop stop-color="{accent}" stop-opacity=".1"/>'
            f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></linearGradient></defs>',
            box(0, 0, 396, 268, 22, self.face), box(0, 0, 396, 268, 22, "url(#shade)"),
            box(27, 24, 58, 58, 19 if warm else 29, tile),
            f'<g color="#322216" transform="translate(56 53) scale({scale}) translate({-26 if i<2 else -28} {-26 if i<2 else -28})">{art}</g>',
            icon("arrow", 346, 28, 23, accent),
            text(27, 118, name, 26, self.ink, 700, spacing=-.85),
        ]
        if project["url"].startswith("https://t.me/"):
            parts.append(text(329, 46, "Telegram", 16, self.dim, 600, "end"))
        elif name in stars:
            value = str(stars[name])
            parts += [icon("star", 305-9*len(value), 31, 17, self.b), text(329, 46, value, 16, self.dim, 600, "end")]
        lines = min((textwrap.wrap(project["description"], width=k) for k in range(26, 40)),
                    key=lambda lines: (len(lines), max(map(len, lines)) - min(map(len, lines))))
        if len(lines)>3:
            raise ValueError(f"Shorten description for {name}")
        for j, line in enumerate(lines):
            parts.append(text(27, 148+j*23, line, 17, self.dim))
        width = 31 + len(project["language"])*10
        parts += [pill(27, 216, width, project["language"], accent, self.inner, 15),
                  text(40+width, 237, project["tool"], 16, self.dim)]
        self.save(slug, 396, 268, parts)

    def stats(self, data, compact=False):
        w, h = (448, 775) if compact else (804, 506)
        parts = [box(0, 0, w, h, 32, self.face), self.heading("pulse", "GitHub activity")]
        cols = 2 if compact else 4
        cell = (w-56-(cols-1)*6)/cols
        labels = ["Stars earned", "Contributions · 1y", "Public repos", "Followers"]
        for i, (n, label) in enumerate(zip(data["metrics"], labels)):
            x, y = 28+(i%cols)*(cell+6), 74+(i//cols)*105
            parts += [box(x, y, cell, 98, 18, self.inner),
                      text(x+cell/2, y+49, n, 38, self.b if i%2 else self.a, 700, "middle", -1.3),
                      text(x+cell/2, y+78, label, 16, self.dim, 400, "middle")]
        top = 322 if compact else 221
        parts.append(text(28, top, "Last 12 weeks", 21, self.ink, 700))
        levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
        fills = [self.inner, "#965d36" if self.dark else "#ebbc91",
                 "#cd763f" if self.dark else "#d57d46", self.a, self.b]
        step = 33 if compact else 28
        for col, week in enumerate(data["weeks"]):
            for row, day in enumerate(week["contributionDays"]):
                fill = fills[levels.index(day["contributionLevel"])]
                parts.append(box(28+col*step, top+17+row*20, step-5, 15, 4, fill))
        left = 28 if compact else 427
        if compact:
            top += 194
        parts += [icon("flame", left, top-19, 22, self.a),
                  text(left+30, top, "Contribution streak", 21, self.ink, 700)]
        for i, (label, value) in enumerate(zip(["Current", "Best this year", "Active days"], data["streak"])):
            y = top + 50 + i*44
            suffix = "" if i==2 else (" day" if value==1 else " days")
            parts += [text(left, y, label, 18, self.dim), text(w-28, y, str(value)+suffix, 20,
                      self.a if i==1 else self.b, 700, "end")]
        y = top + 191
        parts.append(text(28, y, "Languages", 21, self.ink, 700))
        lang = data["languages"]
        total = sum(lang.values())
        top4 = lang.most_common(4)
        other = total - sum(val for _,val in top4)
        if other:
            top4.append(("Other", other))
        colors = [self.a, "#ffdb98" if self.dark else "#b57611", "#e48a81" if self.dark else "#ba5a68",
                  "#bc825a" if self.dark else "#603c21", "#9d9993" if self.dark else "#857b73"]
        x = 28
        for i, (name, value) in enumerate(top4):
            length = round((w-56-2*(len(top4)-1))*value/total, 2)
            parts.append(box(x, y+16, length, 14, 4, colors[i]))
            x += length+2
            lx = (28, 180, 328, 482, 626)[i] if not compact else (28, 169, 306, 28, 169)[i]
            ly = y+62+(28 if compact and i>2 else 0)
            parts += [box(lx, ly-11, 10, 10, 5, colors[i]),
                      text(lx+17, ly, f"{name} {value/total:.1%}", 15, self.ink, 600)]
        self.save("activity-small" if compact else "activity", w, h, parts)


def picture(name, alt, width="100%", link=None, compact=False):
    tags = ["<picture>"]
    if compact:
        for mode, media in [("dark", " and (prefers-color-scheme: dark)"), ("light", "")]:
            tags.append(f'<source media="(max-width: 600px){media}" srcset="assets/{name}-small-{mode}.svg">')
    tags += [f'<source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">',
             f'<img src="assets/{name}-light.svg" width="{width}" alt="{escape(alt)}"></picture>']
    result = "".join(tags)
    return f'<a href="{escape(link)}">{result}</a>' if link else result


def readme():
    rows = [picture("hero", "Hey, I’m Misha. I build Windows apps and Telegram clients.", compact=True),
            picture("about", "Just a regular guy who loves cats and listening to music. Please don’t give me too much shit.", 396)
            + " " + picture("stack", "Tech stack • " + " · ".join(", ".join(tags) for _, tags in STACK), 396),
            picture("projects", "Selected projects", compact=True)]
    cards = [picture(p["icon"], p["name"] + " — " + p["description"], 396, p["url"]) for p in PROJECTS]
    rows.extend(" ".join(cards[i:i+2]) for i in range(0, len(cards), 2))
    rows += [picture("activity", "GitHub activity, contribution streak and languages", compact=True),
             picture("more", "All repositories", link=HOME+"?tab=repositories", compact=True)]
    return '<div align="center">\n\n' + "\n\n".join(rows) + "\n\n</div>\n"


if __name__ == "__main__":
    data = github()
    photo = avatar()
    ASSETS.mkdir(exist_ok=True)
    for mode in COLORS:
        cards = Cards(mode)
        for compact in [False, True]:
            cards.hero(photo, compact)
            cards.stats(data, compact)
        cards.intro()
        for i, project in enumerate(PROJECTS):
            cards.project(i, project, data["stars"])
    (ROOT / "README.md").write_text(readme(), encoding="utf-8", newline="\n")
