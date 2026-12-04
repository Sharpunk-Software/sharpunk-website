#!/usr/bin/env python3
"""tools/offres.src.html -> web/offres/index.html.

Run:  python3 tools/build-offres.py

Expands the hero glyphs, strips comments and indentation, then writes the page's
real weight into it ({{KB}}, and {{WAFFLE}} = a 3 000 KB phone photo drawn as squares
the size of this page, laid out in {{WC}} / {{WM}} columns so the rows are full), so the figures the
page quotes about itself are true by construction.
Fails if the page reaches 60 KB, or if the weight it states is not the weight it has.
"""
import math, pathlib, re

root = pathlib.Path(__file__).resolve().parent.parent
s = (root / 'tools/offres.src.html').read_text()

def line(m):
    txt, sp = m.group(1), m.group(2)
    return '<span class="ln">' + ''.join(' ' if c == ' ' else f'<b>{c}</b>' for c in txt) + f'<i class="sp {sp}"></i></span>'

def css(m):
    c = re.sub(r'\s+', ' ', m.group(1))
    c = re.sub(r' ?([{};,]) ?', r'\1', c)      # never around ':' or '+': ".ln :nth-child" and calc() need their spaces
    return '<style>' + c.replace(': ', ':').replace(';}', '}').strip() + '</style>'

s = re.sub(r'<!--.*?-->\n?', '', s, flags=re.S)
s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
s = re.sub(r'\[\[(.+?)\|(\w+)\]\]', line, s)
s = re.sub(r'<style>(.*?)</style>', css, s, flags=re.S)
s = re.sub(r'\n\s+', '\n', s)
s = s.replace('>\n<', '><')                    # every such break sits between blocks, never inside a sentence
s = s.replace('<!DOCTYPE html>', '<!DOCTYPE html>\n<!-- built from tools/offres.src.html: edit that -->', 1)

def stamp(kb):
    """The page with its weight written in: the figure, and a 3 000 KB photo as squares of that weight."""
    n = math.ceil(3000 / kb)                   # squares needed to hold the photo; the first one is the page
    return (s.replace('{{KB}}', str(kb))
             .replace('{{WAFFLE}}', '<i class="me"></i>' + '<i></i>' * (n - 1))
             .replace('{{WC}}', str(math.ceil(n / 2)))      # two full rows on a wide screen
             .replace('{{WM}}', str(math.ceil(n / 4))))     # four on a phone

size = lambda kb: math.ceil(len(stamp(kb).encode()) / 1024)
kb = 48
for _ in range(8):                             # the waffle's own markup counts in the weight it draws
    if size(kb) == kb:
        break
    kb = size(kb)
s = stamp(kb)
assert size(kb) == kb, 'the stamped weight does not settle: %d KB written, %d KB real' % (kb, size(kb))
assert '{{' not in s and '[[' not in s, 'unexpanded placeholder left in the page'
assert len(s.encode()) < 60 * 1024, 'page is %d bytes, the cap is 60 KB' % len(s.encode())

out = root / 'web/offres/index.html'
out.parent.mkdir(exist_ok=True)
out.write_text(s)
print(len(s.encode()), 'bytes ->', kb, 'KB')
