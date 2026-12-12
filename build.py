#!/usr/bin/env python3
"""Builds the static site from content.py and data/privacy.json. No dependencies.

    python3 build.py

Writes index.html (Bangla, the default), en/index.html (English), privacy/index.html (both languages),
404.html, sitemap.xml and robots.txt. Links between pages are relative, so the site
works on the custom domain and under any other address (a preview URL, a local server) alike.
"""
import datetime
import hashlib
import html
import json
import pathlib
import re

from content import BN, DEVELOPER, DEVELOPER_SITE, EMAIL, EN, GITHUB, SITE

ROOT = pathlib.Path(__file__).resolve().parent
# A short fingerprint on the stylesheet link, so a changed stylesheet is fetched at once despite the day-long cache.
CSS_VERSION = hashlib.sha256((ROOT / "assets/style.css").read_bytes()).hexdigest()[:8]
SHOT_SIZES = json.loads((ROOT / "assets/shots/manifest.json").read_text())  # written by scripts/optimize_shots.py
# The phone frames reserve their height in CSS (no inline styles are allowed), so the pictures must all match the ratio written there.
_phone = {tuple(v) for k, v in SHOT_SIZES.items() if not k.endswith("/gd")}
assert len(_phone) == 1, f"the phone screenshots differ in size: {_phone}"
assert (ROOT / "assets/style.css").read_text().count("aspect-ratio: %d / %d" % _phone.copy().pop()) >= 1, "update the aspect-ratio of .shot img in assets/style.css to the screenshots' size"
TODAY = "2026-10-23"
LOCALE = {"bn": "bn_BD", "en": "en_US"}
TILE_CLASS = {"message": "t-message", "number": "t-number", "family": "t-family", "hotline": "t-hotline", "sos": "t-sos", "learn": "t-learn"}
e = html.escape


def check_languages():
    missing = set(BN) ^ set(EN)
    assert not missing, f"keys differ between Bangla and English: {missing}"
    for k in BN:
        if isinstance(BN[k], (list, tuple, dict)):
            assert len(BN[k]) == len(EN[k]), f"'{k}' has a different number of items in Bangla and English"


def head(c, *, title, description, path, alt_links, base, og=True):
    """path is the page's address under SITE ('' for the root)."""
    alternates = "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{p}">' for l, p in alt_links)
    return f"""<!doctype html>
<html lang="{c['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{SITE}{path}">
{alternates}
<meta name="theme-color" content="#0b6e4f">
<link rel="icon" href="{base}assets/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{base}assets/fonts/NotoSansBengali.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{base}assets/style.css?v={CSS_VERSION}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(BN['name'])} / {e(EN['name'])}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:locale" content="{LOCALE[c['lang']]}">
{'<meta property="og:image" content="' + SITE + '/assets/og.png">' + chr(10) + '<meta name="twitter:card" content="summary_large_image">' if (ROOT / 'assets/og.png').exists() and og else '<meta name="twitter:card" content="summary">'}
</head>
"""


def latest_release():
    """The newest entry of data/releases.json (the release procedure in the app repo's AGENTS.md adds one after each release)."""
    releases = json.loads((ROOT / "data/releases.json").read_text(encoding="utf-8"))
    latest = releases[0]
    assert re.fullmatch(r"\d+\.\d+\.\d+", latest["version"]), "version must look like 1.2.3"
    datetime.date.fromisoformat(latest["date"])
    assert latest["en"] and len(latest["en"]) == len(latest["bn"]), "releases.json needs the same number of English and Bangla points"
    return latest


BN_MONTHS = "জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর".split()


def release_section(c):
    rel = latest_release()
    day = datetime.date.fromisoformat(rel["date"])
    if c["lang"] == "bn":
        date = f"{day.day} {BN_MONTHS[day.month - 1]} {day.year}".translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    else:
        date = f"{day.day} {day.strftime('%B %Y')}"
    version = rel["version"].translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if c["lang"] == "bn" else rel["version"]
    points = "".join(f"<li>{e(x)}</li>" for x in rel[c["lang"]])
    return (f'<section id="whats-new" aria-labelledby="new-h">\n<div class="wrap">\n<h2 id="new-h">{e(c["new_title"])}</h2>\n'
            f'<article class="release"><h3>{e(c["name"])} {e(version)}</h3><p class="small"><time datetime="{rel["date"]}">{e(date)}</time></p>'
            f'<ul class="checks">{points}</ul></article>\n</div>\n</section>\n')


def header(c, *, base, home, switch_href, nav=True):
    links = "".join(f'<a href="{home}#{i}">{e(t)}</a>' for i, t in c["nav"]) if nav else ""
    return f"""<body>
<a class="skip" href="#main">{e(c['skip'])}</a>
<header class="site-header">
<div class="wrap bar">
<a class="brand" href="{home}"><img src="{base}assets/logo.svg" alt="" width="40" height="40"><span>{e(c['name'])}</span></a>
<nav class="nav" aria-label="{e(c['name'])}">{links}</nav>
<a class="lang" href="{switch_href}" hreflang="{'en' if c['lang'] == 'bn' else 'bn'}" lang="{'en' if c['lang'] == 'bn' else 'bn'}" aria-label="{e(c['switch_aria'])}">{e(c['switch_label'])}</a>
</div>
</header>
"""


def footer(c, *, base, privacy_href):
    def href(h):
        return privacy_href if h == "/privacy/" else h
    links = "".join(f'<a href="{href(h)}">{e(t)}</a>' for t, h in c["footer_links"])
    return f"""<footer class="site-footer">
<div class="wrap">
<div class="foot">
<div><strong>{e(c['name'])}</strong><br>{e(c['copyright'])}</div>
<nav aria-label="{e(c['name'])}">{links}<a href="mailto:{EMAIL}">{e(c['contact'])}: {EMAIL}</a></nav>
</div>
<p class="small foot-note">{e(c['disclaimer'])}</p>
</div>
</footer>
</body>
</html>
"""


WARN_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 2 21h20L12 3Z" fill="none" stroke="currentColor" '
             'stroke-width="2.2" stroke-linejoin="round"/><path d="M12 10v5M12 18v.01" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>')
PHONE_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="2.5" width="12" height="19" rx="3" fill="none" stroke="currentColor" '
              'stroke-width="2.2"/><path d="m9.5 12 2 2 3.5-4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def phone(c, base):
    """The hero picture: two real screenshots (the result of a message check in front, the home screen behind) in phone
    frames on a green backdrop, with two short labels. width/height keep the layout still while the images load. The
    labels repeat the lead text, so they are hidden from screen readers; the front screenshot carries the description."""
    lang = c["lang"]

    def img(name, alt, extra=""):
        w, h = SHOT_SIZES[f"{lang}/{name}"]
        return f'<img src="{base}assets/shots/{lang}/{name}.webp" width="{w}" height="{h}" alt="{alt}" decoding="async"{extra}>'

    flags, local = c["hero_chips"]
    return (f'<div class="hero-visual"><div class="hero-stage">'
            f'<div class="device device-back">{img("home", "")}</div>'
            f'<div class="device device-front">{img("result", e(c["hero_alt"]), " fetchpriority=\"high\"")}</div>'
            f'<p class="chip chip-flags" aria-hidden="true"><span class="chip-icon">{WARN_ICON}</span>{e(flags)}</p>'
            f'<p class="chip chip-local" aria-hidden="true"><span class="chip-icon">{PHONE_ICON}</span>{e(local)}</p>'
            f'</div></div>')


def render_home(c, *, base, home, switch_href, privacy_href, path, alt_links):
    steps = "".join(f"<li><h3>{e(t)}</h3><p>{e(d)}</p></li>" for t, d in c["steps"])
    cards = "".join(
        f'<article class="card {TILE_CLASS[k]}"><img src="{base}assets/icons/{k}.svg" alt="" width="76" height="76"><h3>{e(t)}</h3><p>{e(d)}</p></article>'
        for k, t, d in c["features"])
    get_steps = "".join(f'<li><h3>{e(t)}</h3><p>{e(d)}</p><p><a class="btn btn-play" href="{u}">{e(l)}</a></p></li>' for t, d, l, u in c["get_steps"])
    also = "".join(f"<li>{e(x)}</li>" for x in c["also"])
    stats = "".join(f'<div class="stat"><b>{e(a)}</b>{e(b)}</div>' for a, b in c["stats"])
    scams = "".join(
        f'<article class="scam"><h3>{e(t)}</h3><div class="scam-body">'
        f'<div class="scam-example"><h4>{e(c["look"])}</h4><p>{e(l)}</p></div>'
        f'<div class="scam-advice"><h4>{e(c["do"])}</h4><p>{e(d)}</p></div>'
        '</div></article>'
        for t, l, d in c["scams"])
    def screenshot(name, alt):
        width, height = SHOT_SIZES[f"{c['lang']}/{name}"]
        src = f"{base}assets/shots/{c['lang']}/{name}.webp"
        return src, (f'<img src="{src}" width="{width}" height="{height}" '
                     f'alt="{e(alt)}" loading="lazy" decoding="async">')

    shots = []
    for name, title, text, alt in c["screens"]:
        src, img = screenshot(name, alt)
        caption = f'<strong>{e(title)}</strong><p>{e(text)}</p>'
        if name == "gd":
            gd_preview = (f'<figure class="gd-preview"><div class="paper">{img}</div>'
                          f'<figcaption>{caption}<a href="{src}">{e(c["gd_view"])}</a></figcaption></figure>')
        else:
            shots.append(f'<figure class="gallery-item"><div class="shot">{img}</div><figcaption>{caption}</figcaption></figure>')
    shots = "".join(shots)
    points = "".join(f"<li>{e(x)}</li>" for x in c["privacy_points"])
    digits = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯") if c["lang"] == "bn" else {}
    hotline_groups = []
    for title, lines in c["hotlines"]:
        links = "".join(
            f'<li><a class="hotline" href="tel:{e(number)}">{e(name)} '
            f'<span>{e(number.translate(digits))}</span><small> {e(purpose)}</small></a></li>'
            for name, number, purpose in lines
        )
        hotline_groups.append(f'<h3>{e(title)}</h3><ul class="hotline-grid" role="list">{links}</ul>')
    urgent_hotlines, *more_hotlines = hotline_groups
    hotlines = "".join(more_hotlines)
    help_steps = "".join(f"<li>{e(step)}</li>" for step in c["help_steps"])
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in c["faq"])
    return (
        head(c, title=c["title"], description=c["description"], path=path, alt_links=alt_links, base=base)
        + header(c, base=base, home=home, switch_href=switch_href)
        + f"""<main id="main">
<section class="hero">
<div class="wrap hero-grid">
<div class="hero-copy">
<h1>{e(c['hero_title'])}</h1>
<p class="lead">{e(c['hero_text'])}</p>
<div class="actions">
<a class="btn btn-play" href="#get">{e(c['install_action'])}</a>
<a class="btn btn-ghost" href="#help">{e(c['help_action'])}</a>
</div>
</div>
{phone(c, base)}
<div class="hero-how" id="how">
<h2>{e(c['how_title'])}</h2>
<ul>{steps}</ul>
</div>
</div>
</section>

<section id="help" class="tint-green hotline-section" aria-labelledby="help-h">
<div class="wrap">
<h2 id="help-h">{e(c['help_title'])}</h2>
<ol class="help-steps">{help_steps}</ol>
{urgent_hotlines}
<p><a href="#hotlines">{e(c['more_hotlines'])}</a></p>
</div>
</section>

<section id="get" aria-labelledby="get-h">
<div class="wrap">
<h2 id="get-h">{e(c['get_title'])}</h2>
<p>{e(c['get_intro'])}</p>
<ol class="steps get-steps">{get_steps}</ol>
<p class="small">{e(c['get_note'])}</p>
</div>
</section>

<section id="features" aria-labelledby="feat-h">
<div class="wrap">
<h2 id="feat-h">{e(c['features_title'])}</h2>
<div class="cards">{cards}</div>
<ul class="also">{also}</ul>
</div>
</section>

<section class="tint-green" aria-labelledby="why">
<div class="wrap">
<h2 id="why">{e(c['stats_title'])}</h2>
<div class="stats">{stats}</div>
<p class="small">{e(c['stats_source'])}</p>
</div>
</section>

<section id="screens" class="tint-green" aria-labelledby="shots-h">
<div class="wrap">
<h2 id="shots-h">{e(c['screens_title'])}</h2>
<div class="gallery">{shots}</div>
{gd_preview}
<p class="small">{e(c['screens_note'])}</p>
</div>
</section>

<section id="scams" class="tint-green" aria-labelledby="scam-h">
<div class="wrap">
<h2 id="scam-h">{e(c['scams_title'])}</h2>
<div class="scam-list">{scams}</div>
</div>
</section>

<section id="privacy" aria-labelledby="priv-h">
<div class="wrap">
<h2 id="priv-h">{e(c['privacy_title'])}</h2>
<ul class="checks">{points}</ul>
<p><a class="btn btn-ghost" href="{privacy_href}">{e(c['privacy_link'])}</a></p>
</div>
</section>

<section id="hotlines" class="tint-green hotline-section" aria-labelledby="hot-h">
<div class="wrap">
<h2 id="hot-h">{e(c['hotlines_title'])}</h2>
{hotlines}
</div>
</section>

{release_section(c)}
<section id="faq" aria-labelledby="faq-h">
<div class="wrap">
<h2 id="faq-h">{e(c['faq_title'])}</h2>
{faq}
</div>
</section>
</main>
"""
        + footer(c, base=base, privacy_href=privacy_href)
    )


def policy_section(d, lang):
    out = [f'<article class="policy" id="{lang}" lang="{lang}">', f"<h1>{e(d['title'])}</h1>", f'<p class="meta">{e(d["updated"])}</p>', f"<p>{e(d['intro'])}</p>"]
    for i, (heading, blocks) in enumerate(d["sections"], 1):
        out.append(f"<h2>{i}. {e(heading)}</h2>")
        for kind, items in blocks:
            out += (["<ul>"] + [f"<li>{e(t)}</li>" for t in items] + ["</ul>"]) if kind == "ul" else [f"<p>{e(t)}</p>" for t in items]
    out.append("</article>")
    return "\n".join(out)


def render_privacy(data):
    c = BN  # the page opens in Bangla, like the rest of the site
    title = f"{data['bn']['title']} · {data['en']['title']}"
    return (
        head(c, title=title, description=data["bn"]["intro"], path="/privacy/", alt_links=[("bn", "/privacy/"), ("x-default", "/privacy/")], base="../", og=False)
        + header(c, base="../", home="../", switch_href="#en", nav=False)
        + f"""<main id="main">
<div class="wrap">
{policy_section(data['bn'], 'bn')}
{policy_section(data['en'], 'en')}
</div>
</main>
"""
        + footer(c, base="../", privacy_href="./")
    )


def render_404():
    c = BN
    return (
        head(c, title=f"{BN['not_found_title']} · {EN['not_found_title']}", description=BN["not_found_text"], path="/404.html", alt_links=[], base="/", og=False)
        + header(c, base="/", home="/", switch_href="/en/", nav=False)
        + f"""<main id="main" class="wrap notfound">
<h1>{e(BN['not_found_title'])}</h1><p>{e(BN['not_found_text'])}</p>
<p><a class="btn btn-ghost" href="/">{e(BN['home'])}</a></p>
<h2 lang="en">{e(EN['not_found_title'])}</h2><p lang="en">{e(EN['not_found_text'])}</p>
<p lang="en"><a class="btn btn-ghost" href="/en/">{e(EN['home'])}</a></p>
</main>
"""
        + footer(c, base="/", privacy_href="/privacy/")
    )


def write(rel, text):
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote", rel)


def main():
    check_languages()
    pair = [("bn", "/"), ("en", "/en/"), ("x-default", "/")]
    write("index.html", render_home(BN, base="", home="./", switch_href="en/", privacy_href="privacy/", path="/", alt_links=pair))
    write("en/index.html", render_home(EN, base="../", home="./", switch_href="../", privacy_href="../privacy/", path="/en/", alt_links=pair))
    write("privacy/index.html", render_privacy(json.loads((ROOT / "data/privacy.json").read_text())))
    write("404.html", render_404())
    urls = [("/", pair), ("/en/", pair), ("/privacy/", [])]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path, alts in urls:
        sm.append(f"<url><loc>{SITE}{path}</loc><lastmod>{TODAY}</lastmod>" + "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{SITE}{p}"/>' for l, p in alts) + "</url>")
    sm.append("</urlset>")
    write("sitemap.xml", "\n".join(sm) + "\n")
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")


if __name__ == "__main__":
    main()
