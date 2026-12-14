"""OpenDesigner: the inventory, a tree of every design value the code uses today (engine.py inventory).

It is the first thing a person sees after installing OpenDesigner in a project that already has a front end: every colour,
type size, weight, font, line height, space, corner, shadow and duration the code writes, as one tree. Each branch says how
many values it holds today and how many remain once look-alikes merge, so the person sees what is scattered and what one
set of tokens would unify. It reads only; nothing in the code changes.

    engine.py inventory [--project <folder>] [--open] [--json] [--out <file>]     opendesigner/inventory.html

Works with no system (the first run) and with one: once opendesigner/state.json exists, each group also names the token it
maps to, so the same tree shows what was unified and what is still raw.

What counts as a token: a CSS custom property (--name: value) the code defines, a var(--name) use, and a Tailwind class
whose value comes from a theme (bg-blue-500, p-4, rounded-lg). What counts as raw: a value written by hand in a declaration,
a style object, or a Tailwind arbitrary value (p-[13px], bg-[#1a2b3c]).

The engine module is passed in (eng), so this file never imports engine.py itself. Standard library only, no network.
"""
import collections
import json
import os
import re

TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "templates", "inventory.html")
WHERE_CAP = 6           # file:line places kept per value (the count is always the full count)
NEAR_COLOR = 0.03       # OKLab distance (colour axes counted twice) under which two colours are hard to tell apart side by side [inferred: about 1.5x the 0.02 just-noticeable step]
NEAR_SIZE = 0.06        # two sizes within 6% (and at least 1 px) of each other read as one step [inferred]

# property -> (category, role). A property not here is not a design value (width, top, z-index...).
PROPS = {
    "color": ("colour", "text"), "background": ("colour", "background"), "background-color": ("colour", "background"),
    "border": ("colour", "border"), "border-color": ("colour", "border"), "border-top": ("colour", "border"),
    "border-bottom": ("colour", "border"), "border-left": ("colour", "border"), "border-right": ("colour", "border"),
    "border-top-color": ("colour", "border"), "border-bottom-color": ("colour", "border"), "outline": ("colour", "border"),
    "outline-color": ("colour", "border"), "fill": ("colour", "icon"), "stroke": ("colour", "icon"),
    "accent-color": ("colour", "other"), "caret-color": ("colour", "other"), "text-decoration-color": ("colour", "other"),
    "font-size": ("size", None), "font-weight": ("weight", None), "font-family": ("family", None), "line-height": ("leading", None),
    "padding": ("space", None), "margin": ("space", None), "gap": ("space", None), "row-gap": ("space", None), "column-gap": ("space", None),
    "padding-top": ("space", None), "padding-bottom": ("space", None), "padding-left": ("space", None), "padding-right": ("space", None),
    "padding-inline": ("space", None), "padding-block": ("space", None), "margin-top": ("space", None), "margin-bottom": ("space", None),
    "margin-left": ("space", None), "margin-right": ("space", None), "margin-inline": ("space", None), "margin-block": ("space", None),
    "border-radius": ("radius", None), "border-top-left-radius": ("radius", None), "border-top-right-radius": ("radius", None),
    "border-bottom-left-radius": ("radius", None), "border-bottom-right-radius": ("radius", None),
    "box-shadow": ("shadow", None),
    "transition": ("motion", None), "transition-duration": ("motion", None), "animation": ("motion", None),
    "animation-duration": ("motion", None),
}
CATEGORIES = [  # id, name, plain words (what the branch is), the token family it becomes
    ("colour", "Colours", "Every colour the code paints with: text, backgrounds, borders and icons.", "color"),
    ("size", "Type sizes", "How big text is.", "font.size"),
    ("weight", "Type weights", "How bold text is.", "font.weight"),
    ("family", "Typefaces", "The fonts the code asks for.", "font.family"),
    ("leading", "Line heights", "The space between lines of text.", "font.lineHeight"),
    ("space", "Spacing", "Padding, margins and gaps: the room between things.", "space"),
    ("radius", "Corners", "How round the corners are.", "radius"),
    ("shadow", "Shadows", "The shadows that lift things off the page.", "elevation"),
    ("motion", "Motion", "How long things take to move or fade.", "motion.duration"),
]
CAT_NAME = {c[0]: c[1] for c in CATEGORIES}

RX_DECL = re.compile(r"(?<![\w$.-])([a-zA-Z-]{3,40})\s*:\s*([^;{}\n]{1,300})")  # css `color: x` and js `color: 'x'`
RX_DECL_JS = re.compile(r"""(?<![\w$.-])([a-zA-Z-]{3,40})\s*:\s*('[^'\n]*'|"[^"\n]*"|`[^`\n]*`|-?\d*\.?\d+(?:px|rem|em|ms|s)?\b)""")  # style objects
RX_CAMEL = re.compile(r"([a-z])([A-Z])")
RX_HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
RX_FNCOL = re.compile(r"\b(?:rgba?|hsla?|oklch)\([^()]*\)", re.I)
RX_LEN = re.compile(r"(?<![\w.#-])(-?\d*\.?\d+)(px|rem|em)?(?![\w%])")
RX_TIME = re.compile(r"(?<![\w.])(\d*\.?\d+)(ms|s)\b")
RX_VAR = re.compile(r"var\(\s*(--[\w-]+)")
RX_PROPDEF = re.compile(r"(?<![\w-])(--[\w-]+)\s*:\s*([^;{}\n]+)")
RX_CLASSATTR = re.compile(r"""\b(?:class|className|:class|class:list)\s*=\s*(?:\{\s*)?(?:`([^`]*)`|"([^"]*)"|'([^']*)')""")
RX_CN = re.compile(r"""\b(?:cn|clsx|cva|twMerge|classNames|tw)\(([^()]{0,600})\)""")
RX_STRING = re.compile(r"""["'`]([^"'`]{2,400})["'`]""")
COMMENT_LINE = re.compile(r"^\s*(//|/\*|\*|<!--)")

# Tailwind's default scales (tailwindcss.com/docs: spacing is 0.25rem a step; font-size and border-radius names below)
TW_TEXT = {"xs": 12, "sm": 14, "base": 16, "lg": 18, "xl": 20, "2xl": 24, "3xl": 30, "4xl": 36, "5xl": 48, "6xl": 60, "7xl": 72, "8xl": 96, "9xl": 128}
TW_RADIUS = {"none": 0, "xs": 2, "sm": 2, "": 4, "md": 6, "lg": 8, "xl": 12, "2xl": 16, "3xl": 24, "4xl": 32, "full": "full"}
TW_WEIGHT = {"thin": 100, "extralight": 200, "light": 300, "normal": 400, "medium": 500, "semibold": 600, "bold": 700, "extrabold": 800, "black": 900}
TW_SHADOW = {"shadow-2xs", "shadow-xs", "shadow-sm", "shadow", "shadow-md", "shadow-lg", "shadow-xl", "shadow-2xl", "shadow-inner"}
TW_COLOR_PRE = ("bg", "text", "border", "ring", "fill", "stroke", "outline", "divide", "from", "via", "to", "accent", "caret", "decoration", "placeholder")
TW_SPACE_PRE = ("p", "px", "py", "pt", "pb", "pl", "pr", "ps", "pe", "m", "mx", "my", "mt", "mb", "ml", "mr", "ms", "me", "gap", "gap-x", "gap-y", "space-x", "space-y")
RX_TW = re.compile(r"(?<![\w:-])(?:[a-z0-9-]+:)*(-?[a-z][a-z0-9-]*?)(?:-(\[[^\]\s]+\]|[a-z0-9./-]+))?(?=$|\s)")
TW_PALETTE_WORDS = ("slate gray zinc neutral stone red orange amber yellow lime green emerald teal cyan sky blue indigo violet purple "
                    "fuchsia pink rose white black").split()


def _plural(n, word, many=None):
    return f"{n} {word if n == 1 else (many or word + 's')}"


def _num(x):
    return int(x) if float(x).is_integer() else round(float(x), 2)


def _px(v, unit, base=16):
    v = float(v)
    return _num(v * base) if unit in ("rem", "em") else _num(v)


# ---------------------------------------------------------------------------------------------- colours

def _hsl(h, s, l):
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = l - c / 2
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return r + m, g + m, b + m


def colour_hex(eng, tok, scan=None):
    """'#abc', 'rgb()', 'hsl()', 'oklch()' -> '#rrggbb' (alpha dropped: the inventory groups by colour), or None."""
    t = tok.strip().lower()
    if scan is not None:
        try:
            c = scan.parse_color(t)
            return c[0] if c and c[1] > 0 else None
        except Exception:
            return None
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h[:3])
        return "#" + h[:6] if len(h) in (6, 8) else None
    m = re.match(r"(rgba?|hsla?)\(([^()]*)\)", t)
    if not m:
        return None
    parts = [p for p in re.split(r"[\s,/]+", m.group(2)) if p]
    try:
        if m.group(1).startswith("rgb"):
            rgb = [float(p[:-1]) / 100 if p.endswith("%") else float(p) / 255 for p in parts[:3]]
        else:
            rgb = _hsl(float(parts[0].replace("deg", "")) % 360, float(parts[1].rstrip("%")) / 100, float(parts[2].rstrip("%")) / 100)
    except (ValueError, IndexError):
        return None
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in rgb)


def _lab(eng, hx):
    return eng.oklch_to_oklab(*eng.hex_to_oklch(hx))


def _near(a, b):
    return ((a[0] - b[0]) ** 2 + 4 * ((a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)) ** 0.5


def hue_family(eng, hx):
    """A plain colour name for grouping: Neutrals, Reds, Oranges, Yellows, Greens, Teals, Blues, Purples, Pinks."""
    L, C, H = eng.hex_to_oklch(hx)
    if C < 0.03:
        return "Neutrals"
    for top, name in ((20, "Pinks"), (55, "Reds"), (80, "Oranges"), (115, "Yellows"), (165, "Greens"), (215, "Teals"),
                      (275, "Blues"), (330, "Purples"), (361, "Pinks")):
        if H < top:
            return name
    return "Pinks"


# ---------------------------------------------------------------------------------------------- Tailwind

def tailwind_palette(project):
    """Tailwind's own colour palette, read from the project's node_modules when it is installed (v4 theme.css or v3
    colors.js), so a class such as bg-blue-500 gets its real colour. {} when Tailwind is not installed: the class is still
    counted, without a swatch."""
    out = {}
    base = os.path.join(project, "node_modules", "tailwindcss")
    v4 = os.path.join(base, "theme.css")
    v3 = os.path.join(base, "lib", "public", "colors.js")
    try:
        if os.path.exists(v4):
            with open(v4, encoding="utf-8") as f:
                for name, val in re.findall(r"--color-([a-z]+-\d+)\s*:\s*([^;]+);", f.read()):
                    out[name] = val.strip()
        elif os.path.exists(v3):
            with open(v3, encoding="utf-8") as f:
                text = f.read()
            for fam, body in re.findall(r"""["']?([a-z]+)["']?\s*:\s*\{([^{}]*)\}""", text):
                for shade, hx in re.findall(r"""["']?(\d+)["']?\s*:\s*["'](#[0-9a-fA-F]{6})["']""", body):
                    out[f"{fam}-{shade}"] = hx
    except OSError:
        pass
    return out


def tailwind_hits(cls):
    """One class -> [(category, role, value, is_token, label)]. Unknown classes give []."""
    cls = cls.split(":")[-1].lstrip("!")
    m = re.fullmatch(r"(-?)([a-z]+(?:-[xy])?)(?:-(.+))?", cls)
    if not m:
        return []
    neg, pre, rest = m.group(1), m.group(2), m.group(3) or ""
    arb = re.fullmatch(r"\[(.+)\]", rest)
    out = []
    if pre in TW_COLOR_PRE:
        role = {"bg": "background", "text": "text", "border": "border", "ring": "border", "outline": "border", "divide": "border",
                "fill": "icon", "stroke": "icon"}.get(pre, "other")
        if arb and re.match(r"#|rgb|hsl|oklch", arb.group(1)):
            return [("colour", role, arb.group(1).replace("_", " "), False, cls)]
        cm = re.fullmatch(r"([a-z]+)-(\d{2,3})(?:/\d+)?", rest)
        if cm and cm.group(1) in TW_PALETTE_WORDS:
            return [("colour", role, f"tw:{cm.group(1)}-{cm.group(2)}", True, cls)]
        if rest in ("white", "black"):
            return [("colour", role, "#ffffff" if rest == "white" else "#000000", True, cls)]
        if pre == "text":
            if rest in TW_TEXT:
                return [("size", None, TW_TEXT[rest], True, cls)]
            if arb and re.fullmatch(r"\d*\.?\d+(px|rem)", arb.group(1)):
                v = re.fullmatch(r"(\d*\.?\d+)(px|rem)", arb.group(1))
                return [("size", None, _px(v.group(1), v.group(2)), False, cls)]
        return []
    if pre in TW_SPACE_PRE:
        if arb:
            v = re.fullmatch(r"(-?\d*\.?\d+)(px|rem)", arb.group(1))
            return [("space", None, _px(v.group(1), v.group(2)), False, cls)] if v else []
        if re.fullmatch(r"\d+(\.5)?", rest):
            return [("space", None, _num(float(rest) * 4), True, cls)]
        if rest == "px":
            return [("space", None, 1, True, cls)]
        return []
    if pre == "rounded" or pre.startswith("rounded"):
        key = re.sub(r"^(?:[trblse]{1,2}-)", "", rest) if rest else ""
        if arb:
            v = re.fullmatch(r"(\d*\.?\d+)(px|rem)", arb.group(1))
            return [("radius", None, _px(v.group(1), v.group(2)), False, cls)] if v else []
        if key in TW_RADIUS:
            return [("radius", None, TW_RADIUS[key], True, cls)]
        return []
    if pre == "font":
        if rest in TW_WEIGHT:
            return [("weight", None, TW_WEIGHT[rest], True, cls)]
        if arb and re.fullmatch(r"\d{3}", arb.group(1)):
            return [("weight", None, int(arb.group(1)), False, cls)]
        return []
    if pre == "leading" and arb:
        return [("leading", None, arb.group(1), False, cls)]
    if pre == "shadow":
        if cls in TW_SHADOW:
            return [("shadow", None, f"tw:{cls}", True, cls)]
        if arb:
            return [("shadow", None, arb.group(1).replace("_", " "), False, cls)]
        return []
    if pre == "duration":
        if re.fullmatch(r"\d+", rest):
            return [("motion", None, int(rest), True, cls)]
        if arb:
            v = re.fullmatch(r"(\d*\.?\d+)(ms|s)", arb.group(1))
            return [("motion", None, _num(float(v.group(1)) * (1000 if v.group(2) == "s" else 1)), False, cls)] if v else []
    return out


def _class_strings(line):
    out = []
    for m in RX_CLASSATTR.finditer(line):
        out.append(next(g for g in m.groups() if g is not None))
    for m in RX_CN.finditer(line):
        out += [s.group(1) for s in RX_STRING.finditer(m.group(1))]
    return out


# ---------------------------------------------------------------------------------------------- the scan

def _values(cat, prop, val, eng, scan):
    """A declaration's design values: [(value, is_token)]. A var(--x) is a token use (its value is the token's)."""
    out = []
    if "var(--" in val:
        for name in RX_VAR.findall(val):
            out.append((name, True))
        if cat != "colour" or not (RX_HEX.search(val) or RX_FNCOL.search(val)):
            return out  # var(--a, 12px): the fallback is not a value the code chose
    if cat == "colour":
        for tok in RX_HEX.findall(val) + RX_FNCOL.findall(val):
            hx = colour_hex(eng, tok, scan)
            if hx:
                out.append((hx, False))
    elif cat in ("size", "space", "radius"):
        if cat == "radius" and re.search(r"\b(9999|999)px\b|50%|100%", val):
            return out + [("full", False)]
        for v, u in RX_LEN.findall(val):
            if u in ("px", "rem", "em") or (prop.startswith(("font", "padding", "margin", "gap", "border")) and v and u == "" and float(v) != 0 and not prop.startswith("font-w")):
                n = _px(v, u or "px")
                if cat == "space" and not (0 < abs(n) <= 200):
                    continue
                if cat == "size" and not (6 <= n <= 160):
                    continue
                out.append((abs(n) if cat == "space" else n, False))
                if cat == "size":
                    break
    elif cat == "weight":
        m = re.search(r"\b([1-9]00)\b|\b(bold|normal|lighter|bolder)\b", val)
        if m:
            out.append((int(m.group(1)) if m.group(1) else {"bold": 700, "normal": 400}.get(m.group(2), m.group(2)), False))
    elif cat == "family":
        first = re.split(r",", val)[0].strip().strip("'\"` ")
        if first and not first.startswith(("inherit", "var(", "$", "{")) and len(first) < 60:
            out.append((first, False))
    elif cat == "leading":
        m = re.match(r"\s*['\"]?(\d*\.?\d+)(px|rem|em|%)?", val)
        if m:
            out.append((m.group(1) + (m.group(2) or ""), False))
    elif cat == "shadow":
        v = val.strip().strip("'\"`,").strip()
        if v and v not in ("none", "0", "inherit", "initial", "unset"):
            out.append((re.sub(r"\s+", " ", v)[:120], False))
    elif cat == "motion":
        for v, u in RX_TIME.findall(val):
            ms = _num(float(v) * (1000 if u == "s" else 1))
            if ms > 0:
                out.append((ms, False))
    return out


def scan(eng, d, project):
    """{hits: [(cat, role, value, is_token, file, line)], defs: {--name: (value, file, line)}, uses: Counter, files, notes}"""
    targets, base, notes = eng.review_targets(project, os.path.abspath(d))
    css_scan = eng._css_scan_module() if hasattr(eng, "_css_scan_module") else None
    hits, defs, uses, scanned = [], {}, collections.Counter(), 0
    for path in targets:
        try:
            if os.path.getsize(path) > 1_000_000:
                continue
            with open(path, encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
        except OSError:
            continue
        if eng.generated_file(lines[:12]):
            continue
        scanned += 1
        rel = os.path.relpath(path, base)
        ext = os.path.splitext(path)[1].lower()
        for i, line in enumerate(lines, 1):
            if COMMENT_LINE.match(line) or "od-ignore" in line:
                continue
            line = line[:2000]
            for name, val in RX_PROPDEF.findall(line):
                defs.setdefault(name, (val.strip().rstrip(",").strip("'\""), rel, i))
            for name in RX_VAR.findall(line):
                uses[name] += 1
            if ext not in (".css", ".scss", ".sass", ".less"):
                for s in _class_strings(line):
                    for cls in s.split():
                        for cat, role, val, tok, label in tailwind_hits(cls):
                            if cat == "colour" and not tok:
                                val = colour_hex(eng, val, css_scan)
                                if not val:
                                    continue
                            hits.append((cat, role, val, tok, rel, i, label))
            markup = ext in (".css", ".scss", ".sass", ".less", ".html", ".htm", ".vue", ".svelte", ".astro")
            for prop, val in (RX_DECL if markup else RX_DECL_JS).findall(line):
                if prop.startswith("--"):
                    continue
                key = RX_CAMEL.sub(r"\1-\2", prop).lower()
                if key not in PROPS:
                    continue
                cat, role = PROPS[key]
                val = val.strip()
                if not markup:
                    val = val.strip("'\"`")  # in a script only literals count: `color: theme.primary` is code, not a value
                for v, tok in _values(cat, key, val, eng, css_scan):
                    hits.append((cat, role, v, tok, rel, i, key))
    return {"hits": hits, "defs": defs, "uses": uses, "files": scanned, "base": base, "notes": notes, "targets": len(targets)}


# ---------------------------------------------------------------------------------------------- the tree

def _sort_key(cat, v):
    if isinstance(v, (int, float)):
        return (0, v, "")
    return (1, 0, str(v))


def _leaf(value, rows, token=False, label=None, swatch=None, extra=None):
    places = sorted({(f, ln) for f, ln in rows})
    leaf = {"value": value, "count": len(rows), "files": len({f for f, _ in rows}), "token": token,
            "where": [f"{f}:{ln}" for f, ln in places[:WHERE_CAP]], "more": max(0, len(places) - WHERE_CAP)}
    if label:
        leaf["label"] = label
    if swatch:
        leaf["swatch"] = swatch
    if extra:
        leaf.update(extra)
    return leaf


def _size_groups(counts):
    """{number: uses} -> groups of look-alikes [[v, ...]]. The most used value anchors its group and a value joins the first
    anchor within NEAR_SIZE (and 1 px) of it, so groups never chain (10, 11, 12, 13 are not one size)."""
    groups = []
    for v, _n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        for g in groups:
            if abs(v - g[0]) <= max(1, NEAR_SIZE * max(abs(v), abs(g[0]))):
                g.append(v)
                break
        else:
            groups.append([v])
    return groups


def _alike(cat, v):
    """The look-alike key of a line height or shadow (other kinds: the value itself).
    Line heights: unitless and % become a ratio rounded to 0.05; px rounds to 2 px (1.5, 150% and 1.52 are one).
    Shadows: the offsets and blur rounded to 2 px, with the colour left out (the same lift in two greys is one shadow)."""
    if cat == "leading":
        m = re.fullmatch(r"(\d*\.?\d+)(px|rem|em|%)?", str(v))
        if not m:
            return str(v)
        n, u = float(m.group(1)), m.group(2) or ""
        if u in ("", "em"):
            return f"{round(n * 20) / 20:g}"
        if u == "%":
            return f"{round(n / 5) / 20:g}"
        return f"{round(n * (16 if u == 'rem' else 1) / 2) * 2:g}px"
    if cat == "shadow" and isinstance(v, str) and not v.startswith("tw:"):
        geo = re.sub(r"(?:rgba?|hsla?|oklch|lch|lab)\([^()]*\)|#[0-9a-fA-F]{3,8}\b|var\([^()]*\)|\b[a-z]+\b(?<!inset)", " ", v.lower())
        nums = [round(float(x) / 2) * 2 for x in re.findall(r"-?\d*\.?\d+", geo)]
        return ("inset " if "inset" in v else "") + " ".join(f"{x:g}" for x in nums)
    return v


ROLE_COLOR = ("color.text.", "color.bg.", "color.surface.", "color.border.", "color.icon.", "color.brand", "color.accent.")


def _token_of(eng, light, prefix, cat, value):
    """The system token a group maps to, once a system exists: (path, css var) or None. Colours prefer role tokens
    (color.text.*, color.bg.*...) over palette steps; sizes take the nearest step within NEAR_SIZE."""
    if not light:
        return None
    fam = dict((c[0], c[3]) for c in CATEGORIES)[cat]
    best = None
    for p, t in light.items():
        if not p.startswith(fam + "."):
            continue
        r = t.get("resolved")
        if cat == "colour":
            try:
                hx = (r.get("hex") if isinstance(r, dict) else eng.hex_of(r)).lower()
                dist = _near(_lab(eng, value), _lab(eng, hx))
            except Exception:
                continue
            rank = 0 if p.startswith(ROLE_COLOR) else 1
            if dist < NEAR_COLOR and (best is None or (rank, dist) < best[0]):
                best = ((rank, dist), p)
        elif isinstance(value, (int, float)):
            try:
                if cat == "motion":
                    tv = float(eng.duration_ms(r))
                elif isinstance(r, dict) and "value" in r:
                    tv = float(r["value"]) * (16 if r.get("unit") == "rem" else 1)
                else:
                    tv = float(str(r).replace("px", ""))
            except Exception:
                continue
            dist = abs(tv - value)
            if dist <= max(1, NEAR_SIZE * max(tv, value)) and (best is None or dist < best[0]):
                best = (dist, p)
    return (best[1], eng.css_var(prefix, best[1])) if best else None


def inventory_data(eng, d, project=None):
    if project is None:
        project = os.path.dirname(os.path.abspath(d)) if os.path.basename(os.path.abspath(d)) == getattr(eng, "DEFAULT_DIR", "opendesigner") else os.getcwd()
    project = os.path.abspath(project)
    S = scan(eng, d, project)
    palette = tailwind_palette(project if os.path.isdir(project) else os.path.dirname(project))
    state_light, prefix, bound = None, "ds", False
    if os.path.exists(os.path.join(d, getattr(eng, "STATE_FILE", "state.json"))):
        try:  # the same resolution cmd_review uses
            files_, meta, _ = eng.generate_system(eng.load_state(d))
            prefix = eng.slug(meta.get("prefix") or "ds").replace("-", "")
            mods = files_["opendesigner.resolver.json"].get("modifiers", {})
            state_light = eng.resolve_all(files_, {"theme": meta["modes"][0]} if "theme" in mods else {})
            bound = True
        except Exception:
            state_light = None

    by_cat = collections.defaultdict(list)
    for cat, role, v, tok, f, ln, label in S["hits"]:
        by_cat[cat].append((role, v, tok, f, ln, label))

    # custom properties: the tokens the code already has, by what their value is
    def_cat = {}
    for name, (val, f, ln) in S["defs"].items():
        low = name.lower()
        if RX_HEX.search(val) or RX_FNCOL.search(val) or re.search(r"color|colour|bg|fg|text|border|brand|accent|primary", low):
            def_cat[name] = "colour"
        elif re.search(r"radius|round", low):
            def_cat[name] = "radius"
        elif re.search(r"shadow|elevation", low):
            def_cat[name] = "shadow"
        elif re.search(r"duration|speed|ease|transition|motion", low):
            def_cat[name] = "motion"
        elif re.search(r"weight", low):
            def_cat[name] = "weight"
        elif re.search(r"font-?family|font-?sans|font-?serif|font-?mono|family", low):
            def_cat[name] = "family"
        elif re.search(r"line-?height|leading", low):
            def_cat[name] = "leading"
        elif re.search(r"font-?size|text-|size", low):
            def_cat[name] = "size"
        elif re.search(r"space|spacing|gap|pad|margin|gutter|inset", low):
            def_cat[name] = "space"

    branches, total_written, total_after = [], 0, 0
    for cid, cname, plain, fam in CATEGORIES:
        rows = by_cat.get(cid, [])
        var_rows = [r for r in rows if isinstance(r[1], str) and r[1].startswith("--")]
        val_rows = [r for r in rows if r not in var_rows]
        tokens_here = sorted(n for n, c in def_cat.items() if c == cid)
        if not val_rows and not var_rows and not tokens_here:
            continue
        groups = []  # each group is one future token: {label, children: [leaf], count, swatch}
        if cid == "colour":
            hexes = collections.defaultdict(list)
            tw = collections.defaultdict(list)
            for role, v, tok, f, ln, label in val_rows:
                if isinstance(v, str) and v.startswith("tw:"):
                    tw[v[3:]].append((f, ln))
                    hx = colour_hex(eng, palette[v[3:]], None) if v[3:] in palette and palette[v[3:]].startswith("#") else None
                    if not hx and v[3:] in palette:
                        cs = eng._css_scan_module() if hasattr(eng, "_css_scan_module") else None
                        hx = colour_hex(eng, palette[v[3:]], cs) if cs else None
                    if hx:
                        hexes[hx].append((f, ln, "tw:" + v[3:]))
                    continue
                hexes[v].append((f, ln, None))
            counted = collections.Counter({h: len(r) for h, r in hexes.items()})
            lab = {}
            for h in counted:
                try:
                    lab[h] = _lab(eng, h)
                except Exception:
                    lab[h] = (0, 0, 0)
            clusters = []
            for h, _ in counted.most_common():
                for c in clusters:
                    if _near(lab[h], lab[c[0]]) < NEAR_COLOR:
                        c.append(h)
                        break
                else:
                    clusters.append([h])
            by_family = collections.defaultdict(list)
            for c in clusters:
                kids = []
                for h in c:
                    rs = hexes[h]
                    names = sorted({x[2][3:] for x in rs if x[2]})
                    kids.append(_leaf(h, [(f, ln) for f, ln, _ in rs], token=bool(names) and len(names) == len({1 for x in rs}) and all(x[2] for x in rs),
                                      label=(" · ".join(names) if names else None), swatch=h))
                g = {"label": c[0], "swatch": c[0], "children": kids, "count": sum(k["count"] for k in kids),
                     "variants": len(c), "family": hue_family(eng, c[0])}
                tok = _token_of(eng, state_light, prefix, "colour", c[0])
                if tok:
                    g["token"] = {"path": tok[0], "var": tok[1]}
                by_family[g["family"]].append(g)
            order = ["Neutrals", "Blues", "Purples", "Pinks", "Reds", "Oranges", "Yellows", "Greens", "Teals"]
            for fname in sorted(by_family, key=lambda x: order.index(x) if x in order else 99):
                gs = sorted(by_family[fname], key=lambda g: (eng.hex_to_oklch(g["swatch"])[0]))
                groups.append({"label": fname, "kind": "family", "children": gs, "count": sum(g["count"] for g in gs),
                               "written": sum(g["variants"] for g in gs), "after": len(gs)})
            written, after = len(hexes), len(clusters)
            tw_unresolved = {k: v for k, v in tw.items() if k not in palette}
            if tw_unresolved:
                kids = [_leaf(k, v, token=True, label="Tailwind class") for k, v in sorted(tw_unresolved.items(), key=lambda kv: -len(kv[1]))]
                groups.append({"label": "Tailwind colours", "kind": "family", "children": kids, "count": sum(k["count"] for k in kids),
                               "written": len(kids), "after": len(kids),
                               "note": "Tailwind is not installed here, so these classes have no swatch."})
                written += len(kids)
                after += len(kids)
        elif cid in ("size", "space", "radius", "motion"):
            vals = collections.defaultdict(list)
            labels = collections.defaultdict(set)
            tokflag = collections.defaultdict(list)
            for role, v, tok, f, ln, label in val_rows:
                vals[v].append((f, ln))
                tokflag[v].append(tok)
                if tok and label:
                    labels[v].add(label)
            nums = {v: len(vals[v]) for v in vals if isinstance(v, (int, float))}
            for grp in _size_groups(nums):
                grp = sorted(grp, key=lambda v: -len(vals[v]))
                unit = "ms" if cid == "motion" else "px"
                kids = [_leaf(f"{_num(v)}{unit}", vals[v], token=all(tokflag[v]), label=" · ".join(sorted(labels[v])[:3]) or None,
                              extra={"n": v, "tokenUses": sum(tokflag[v])}) for v in grp]
                g = {"label": f"{_num(grp[0])}{unit}", "children": kids, "count": sum(k["count"] for k in kids), "variants": len(grp), "n": min(grp)}
                tok = _token_of(eng, state_light, prefix, cid, grp[0])
                if tok:
                    g["token"] = {"path": tok[0], "var": tok[1]}
                groups.append(g)
            groups.sort(key=lambda g: g["n"])
            others = [v for v in vals if not isinstance(v, (int, float))]
            for v in others:
                groups.append({"label": str(v), "children": [_leaf(str(v), vals[v])], "count": len(vals[v]), "variants": 1})
            written = len(vals)
            after = len(groups)
        else:  # weight, family, leading, shadow: every distinct value is its own group
            vals = collections.defaultdict(list)
            tokflag = collections.defaultdict(list)
            disp = {}
            for role, v, tok, f, ln, label in val_rows:
                key = v.lower() if cid == "family" and isinstance(v, str) else v
                disp.setdefault(key, v)  # a typeface keeps the spelling the code first used
                vals[key].append((f, ln))
                tokflag[key].append(tok)
            buckets = collections.OrderedDict()  # look-alike key -> [values]; weights and typefaces never merge
            for v in sorted(vals, key=lambda x: (-len(vals[x]), _sort_key(cid, x))):
                buckets.setdefault(_alike(cid, v), []).append(v)
            for key, members in sorted(buckets.items(), key=lambda kv: _sort_key(cid, kv[1][0] if cid != "leading" else kv[0])):
                kids = []
                for v in members:
                    shown = v[3:] if isinstance(v, str) and v.startswith("tw:") else disp.get(v, v)
                    kids.append(_leaf(str(shown), vals[v], token=all(tokflag[v])))
                lead = kids[0]["value"]
                g = {"label": lead, "children": kids, "count": sum(k["count"] for k in kids), "variants": len(kids)}
                tok = _token_of(eng, state_light, prefix, cid, members[0]) if cid == "weight" and isinstance(members[0], int) else None
                if tok:
                    g["token"] = {"path": tok[0], "var": tok[1]}
                groups.append(g)
            written, after = len(vals), len(buckets)
        token_uses = sum(1 for r in var_rows)
        defined = [{"name": n, "value": S["defs"][n][0][:60], "at": f"{S['defs'][n][1]}:{S['defs'][n][2]}", "uses": S["uses"].get(n, 0)}
                   for n in tokens_here]
        raw_uses = sum(1 for r in val_rows if not r[2])
        branch = {"id": cid, "name": cname, "plain": plain, "groups": groups, "written": written, "after": after,
                  "uses": len(val_rows) + token_uses, "rawUses": raw_uses, "tokenUses": token_uses + sum(1 for r in val_rows if r[2]),
                  "files": len({r[3] for r in rows}), "defined": defined, "unused": sum(1 for x in defined if not x["uses"])}
        branches.append(branch)
        total_written += written
        total_after += after

    comps = []
    try:
        import audit as audit_py  # noqa: the component reader lives in audit.py beside this file
        found = audit_py._components(eng, d, project)
        for kind, rules in sorted(found.items(), key=lambda kv: -len(kv[1])):
            looks = collections.defaultdict(list)
            for r in rules:
                sig = tuple(sorted((k, re.sub(r"\s+", " ", v)) for k, v in r["props"].items()))
                looks[sig].append(r)
            kids = [{"value": ", ".join(f"{k} {v}" for k, v in sig)[:120], "count": len(rs), "token": all("var(" in v for _k, v in sig),
                     "where": [f"{r['file']}:{r['line']}" for r in rs[:WHERE_CAP]], "more": max(0, len(rs) - WHERE_CAP),
                     "label": rs[0]["selector"]} for sig, rs in sorted(looks.items(), key=lambda kv: -len(kv[1]))]
            comps.append({"label": kind.capitalize() + "s" if not kind.endswith("s") else kind.capitalize(), "children": kids,
                          "count": len(rules), "written": len(looks), "after": 1 if looks else 0})
    except Exception:
        comps = []
    if comps:
        branches.append({"id": "components", "name": "Components", "plain": "The same kind of element drawn in different ways: each look below is "
                         "one set of styles for it.", "groups": comps, "written": sum(c["written"] for c in comps),
                         "after": sum(c["after"] for c in comps), "uses": sum(c["count"] for c in comps), "rawUses": None, "tokenUses": None,
                         "files": None, "defined": [], "unused": 0, "kinds": True})

    uses_total = sum(b["uses"] for b in branches if b["id"] != "components")
    raw_total = sum(b["rawUses"] or 0 for b in branches if b["id"] != "components")
    return {
        "project": os.path.basename(project.rstrip(os.sep)) or project,
        "path": project,
        "bound": bound,
        "filesScanned": S["files"],
        "notes": S["notes"],
        "summary": {"written": total_written, "after": total_after, "uses": uses_total, "raw": raw_total,
                    "tokens": len(S["defs"]), "tokenUses": uses_total - raw_total},
        "branches": branches,
        "next": ("Next: `engine.py sketch` makes one set of tokens from these, then `engine.py audit-page` shows each fix." if not bound
                 else "Next: `engine.py audit-page` lists each raw value with the token that replaces it."),
    }


def _fill(payload, dest):
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    blob = json.dumps(payload, indent=1, ensure_ascii=False).replace("</", "<\\/")
    html, n = re.subn(r'(<script type="application/json" id="od-data">).*?(</script>)',
                      lambda m: m.group(1) + "\n" + blob + "\n" + m.group(2), html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("inventory.html has no od-data block")
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(html)
    return dest


def inventory_page(eng, d, project=None, open_=False, as_json=False, out=None):
    data = inventory_data(eng, d, project)
    if as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    dest = out or os.path.join(d, "inventory.html")
    _fill(data, dest)
    s = data["summary"]
    print(f"Inventory: {s['written']} different values in {data['filesScanned']} files, used {s['uses']} times "
          f"({s['raw']} written by hand). Merging look-alikes leaves {s['after']}.")
    for b in data["branches"]:
        if b["id"] == "components":
            ways = ", ".join(c["label"].lower() + " drawn " + _plural(c["written"], "way") for c in b["groups"][:4])
            print(f"  Components: {ways}")
        else:
            print(f"  {b['name']}: {b['written']} → {b['after']}" + (f" ({_plural(len(b['defined']), 'token')} already defined)" if b["defined"] else ""))
    for n_ in data["notes"]:
        print(f"  {n_}.")
    rel = os.path.relpath(dest)
    print(f"Wrote {dest if rel.startswith('..') else rel}. {data['next']}")
    if open_:
        try:
            import webbrowser
            webbrowser.open("file://" + os.path.abspath(dest))
        except Exception:
            pass
    return 0
