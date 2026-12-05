#!/usr/bin/env python3
"""tools/offres.src.html -> web/offres/index.html (French) + web/offers/index.html (English),
plus the two fonts cut down to the characters those pages use (fonts/*-offres.woff2) and lighter
copies of the logo and the icon (img/*-offres.svg). The rest of the site keeps the originals.

Run:  python3 tools/build-offres.py        (needs: pip install fonttools brotli)

One source, two pages: an element carrying lang="fr" / lang="en" is kept only in its page, and
{{French||English}} picks a side anywhere. The build then expands the hero glyphs, strips comments
and indentation, subsets the fonts, and writes each page's real weight into it: {{KB}} is everything
the page loads (the HTML, both fonts, the logo, the icon: the bytes a visitor downloads for every file it requests,
as the server sends them, headers included), and {{WAFFLE}} a 3 000 KB phone photo as squares of that weight, in {{WC}} / {{WM}}
columns so the rows are full. The figures the pages quote about themselves are true by construction.
Fails if a page states a weight it does not have, or if the total reaches 100 KB.
"""
import hashlib, html, io, math, pathlib, re, zlib

try:
    from fontTools import subset
    from fontTools.ttLib import TTFont
except ImportError:
    raise SystemExit('the fonts are subset at build time: pip install fonttools brotli')

root = pathlib.Path(__file__).resolve().parent.parent
src = (root / 'tools/offres.src.html').read_text()
PAGES = {'fr': 'web/offres/index.html', 'en': 'web/offers/index.html'}
FONTS = {'FO': ('fonts/outfit.woff2', 'fonts/outfit-offres.woff2'), 'FM': ('fonts/jetbrains-mono.woff2', 'fonts/jbm-offres.woff2')}
VOID = {'meta', 'link', 'img', 'br'}

def one_language(s, lang):
    """Drop the other language's elements; unwrap this one's bare text spans, and take lang off the rest."""
    tag = re.compile(r'<(\w+)((?:\s[^<>]*?)?)\slang="(fr|en)"([^<>]*)>')
    i = 0
    while m := tag.search(s, i):
        name, attrs, end = m.group(1), m.group(2) + m.group(4), m.end()
        close = '' if name in VOID else f'</{name}>'
        if close:                                # the matching close tag, counting nested ones of the same name
            depth = 1
            for t in re.finditer(rf'<(/?){name}\b', s[m.end():]):
                depth += -1 if t.group(1) else 1
                if not depth:
                    end = m.end() + t.start()
                    break
            else:
                raise SystemExit('unclosed ' + m.group(0))
        if m.group(3) != lang:
            s = s[:m.start()] + s[end + len(close):]
            i = m.start()
        elif name == 'span' and not attrs.strip() and '<' not in s[m.end():end]:    # text only: a span holding tags may be a flex item
            s = s[:m.start()] + s[m.end():end] + s[end + len(close):]
            i = m.start()
        else:
            s = s[:m.start()] + f'<{name}{attrs}>' + s[m.end():]
            i = m.start() + 1
    return re.sub(r'\{\{((?:(?!\{\{|\}\}|\|\|).)*)\|\|((?:(?!\{\{|\}\}).)*)\}\}', lambda m: m.group(1 if lang == 'fr' else 2), s, flags=re.S)

def line(m):
    txt, sp = m.group(1), m.group(2)
    return '<span class="ln">' + ''.join(' ' if c == ' ' else f'<b>{c}</b>' for c in txt) + f'<i class="sp {sp}"></i></span>'

def css(m):
    c = re.sub(r'\s+', ' ', m.group(1))
    c = re.sub(r' ?([{};,]) ?', r'\1', c)      # never around ':' or '+': ".ln :nth-child" and calc() need their spaces
    return '<style>' + c.replace(': ', ':').replace(';}', '}').strip() + '</style>'

def page(lang):
    s = re.sub(r'<!--.*?-->\n?', '', src, flags=re.S)
    s = one_language(s, lang)
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    s = re.sub(r'\[\[(.+?)\|(\w+)\]\]', line, s)
    s = re.sub(r'<style>(.*?)</style>', css, s, flags=re.S)
    s = re.sub(r'\n\s+', '\n', s)
    s = s.replace('>\n<', '><')                # every such break sits between blocks, never inside a sentence
    return s.replace('<!DOCTYPE html>', '<!DOCTYPE html>\n<!-- built from tools/offres.src.html: edit that -->', 1)

pages = {lang: page(lang) for lang in PAGES}

# The logo and the icon, lighter: path coordinates to one decimal (the error is carried along, so it never adds up
# over a run of relative segments), editor leftovers out.
ARITY = dict(m=2, l=2, h=1, v=1, c=6, s=4, q=4, t=2, a=7, z=0)
def round_path(d):
    out, tx, ty, rx, ry, sx, sy, srx, sry = [], 0, 0, 0, 0, 0, 0, 0, 0     # true and rounded pen, and subpath starts
    r = lambda v: round(v + 0, 1)
    for cmd, args in re.findall(r'([a-zA-Z])([^a-zA-Z]*)', d):
        k, n, rel = cmd.lower(), ARITY[cmd.lower()], cmd.islower()
        nums, i = [], 0
        while i < len(args):                     # arc flags are single digits, and may be glued to what follows
            if k == 'a' and len(nums) % 7 in (3, 4):
                m = re.compile(r'[\s,]*([01])').match(args, i)
            else:
                m = re.compile(r'[\s,]*(-?(?:\d*\.\d+|\d+\.?)(?:e-?\d+)?)').match(args, i)
            if not m:
                break
            nums.append(float(m.group(1))); i = m.end()
        assert (not n and not nums) or (n and nums and len(nums) % n == 0), (cmd, args)
        if k == 'z':
            out.append((cmd, [])); tx, ty, rx, ry = sx, sy, srx, sry
        for j in range(0, len(nums), n or 1):
            a, o = nums[j:j + n], []
            for q, v in enumerate(a):
                if k == 'a' and q < 5:
                    o.append(r(v) if q < 3 else int(v))
                elif k == 'h' or (k != 'v' and (q - (5 if k == 'a' else 0)) % 2 == 0):
                    o.append(r(v + tx - rx) if rel else r(v))
                else:
                    o.append(r(v + ty - ry) if rel else r(v))
            if k != 'v':
                tx, rx = (tx + a[-1 if k == 'h' else -2], rx + o[-1 if k == 'h' else -2]) if rel else (a[-1 if k == 'h' else -2], o[-1 if k == 'h' else -2])
            if k != 'h':
                ty, ry = (ty + a[-1], ry + o[-1]) if rel else (a[-1], o[-1])
            if k == 'm' and j == 0:
                sx, sy, srx, sry = tx, ty, rx, ry
            if j or (out and out[-1][0] == cmd and k != 'm'):
                out[-1][1].extend(o)
            else:
                out.append((cmd, o))
    d = ''
    for cmd, o in out:
        d += cmd
        prev = ''
        for v in o:
            t = ('%.1f' % v).rstrip('0').rstrip('.') if isinstance(v, float) else str(v)
            t = t.replace('0.', '.', 1) if t.startswith(('0.', '-0.')) else t
            t = '0' if t in ('-0', '') else t
            if prev and not (t[0] == '-' or (t[0] == '.' and '.' in prev)):
                d += ' '
            d += t; prev = t
    return d

for name in ('logo', 'favicon'):
    v = (root / (name + '.svg')).read_text()
    v = re.sub(r' d="([^"]*)"', lambda m: ' d="%s"' % round_path(m.group(1)), v)
    v = re.sub(r' (xml:space|id)="[^"]*"|;?stroke-miterlimit:10', '', v)
    v = re.sub(r'</?g>', '', v)
    (root / ('img/%s-offres.svg' % name)).write_text(v)

# The fonts keep only what the two pages can show: their text, what the script writes (its string literals),
# the digits, and the capitals of all that (labels are set in uppercase by CSS).
def shown(s):
    script = re.findall(r'<script>(.*?)</script>', s, flags=re.S)[-1]
    text = re.sub(r'<(script|style)\b.*?</\1>', '', s, flags=re.S)
    attrs = ' '.join(re.findall(r'content:"([^"]*)"', s))
    return html.unescape(re.sub(r'<[^>]+>', '', text)) + ' '.join(re.findall(r"'((?:[^'\\\n]|\\.)*)'", script)) + attrs
chars = set(''.join(shown(s) for s in pages.values()) + '0123456789')
chars = {c for ch in chars for c in ch + ch.upper() if c >= ' '}

for key, (full, cut) in FONTS.items():
    o = subset.Options()
    o.flavor = 'woff2'
    o.layout_features = ['kern', 'liga', 'tnum', 'ccmp', 'rvrn']   # no coding ligatures (calt), no fractions
    o.name_IDs = [1, 2]
    o.notdef_outline = True
    o.glyph_names = True         # without them macOS draws small text a hair differently (measured, pixel for pixel)
    font = TTFont(root / full, recalcBBoxes=False, recalcTimestamp=False)    # same bounds, same pixels; same bytes on every run
    sub = subset.Subsetter(o)
    sub.populate(unicodes=[ord(c) for c in chars])
    sub.subset(font)
    buf = io.BytesIO()
    font.save(buf)
    (root / cut).write_bytes(buf.getvalue())
    h = hashlib.sha1(buf.getvalue()).hexdigest()[:6]     # the fonts are cached for a year: a new subset gets a new URL
    pages = {lang: s.replace('{{%s}}' % key, h) for lang, s in pages.items()}

HEADERS = 200

def deflated(b):
    c = zlib.compressobj(6, zlib.DEFLATED, 31)          # gzip at level 6, what Apache's mod_deflate sends
    return len(c.compress(b) + c.flush())

def sent(f):
    return deflated(f.read_bytes()) if f.suffix in ('.svg', '.css', '.js', '.html') else f.stat().st_size

def squares(kb):
    """A 3 000 KB photo as squares of kb, and their columns on a wide screen and on a phone. Rows must be full, so a
    count that will not divide (a prime, say) takes one more square: the picture never understates the photo."""
    n = math.ceil(3000 / kb)
    while True:
        wide = [c for c in range(12, 27) if n % c == 0]
        phone = [c for c in range(9, 21) if n % c == 0]
        if wide and phone:
            return n, wide[-1], phone[0]
        n += 1

for lang, s in pages.items():
    # every file the page requests: local urls in src, href (icon, preload) and url()
    files = sorted(set(re.findall(r'(?:src=|href=|url\()"?/([\w./-]+\.(?:woff2|svg|webp|png|jpg|js|css))', s)))
    # what a visitor actually downloads: text files as the server sends them (DEFLATE on html and svg, per .htaccess),
    # woff2/images as they are, plus each response's HTTP headers (~200 bytes, measured on sharpunk.com 2026-12-05).
    # Same basis as Lighthouse's "total byte weight".
    other = sum(sent(root / f) for f in files) + HEADERS * (len(files) + 1)

    def stamp(kb):
        """The page with its weight written in: the figure, and a 3 000 KB photo as squares of that weight."""
        n, wide, phone = squares(kb)           # the first square is the page
        return (s.replace('{{KB}}', str(kb))
                 .replace('{{WAFFLE}}', '<i class="me"></i>' + '<i></i>' * (n - 1))
                 .replace('{{WC}}', str(wide)).replace('{{WM}}', str(phone)))

    size = lambda kb: math.ceil((deflated(stamp(kb).encode()) + other) / 1024)
    kb = 80
    for _ in range(8):                         # the waffle's own markup counts in the weight it draws
        if size(kb) == kb:
            break
        kb = size(kb)
    out = stamp(kb)
    assert size(kb) == kb, 'the stamped weight does not settle: %d KB written, %d KB real' % (kb, size(kb))
    assert '{{' not in out and '[[' not in out and not re.search(r'\slang="(fr|en)"', out[200:]), 'unexpanded placeholder or language left in the page'
    assert kb < 100, 'the page and its files weigh %d KB, the cap is 100 KB' % kb
    (root / PAGES[lang]).parent.mkdir(exist_ok=True)
    (root / PAGES[lang]).write_text(out)
    print('%s: %d KB sent = %d bytes of HTML deflated' % (PAGES[lang], kb, deflated(out.encode())),
          *('+ %d %s' % (sent(root / f), f) for f in files), '+ headers', '| waffle %d in %d / %d columns' % squares(kb))
