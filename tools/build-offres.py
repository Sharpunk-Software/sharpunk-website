#!/usr/bin/env python3
"""tools/offres.src.html -> web/offres/index.html.

Run:  python3 tools/build-offres.py

Expands the hero glyphs, strips comments and indentation, then writes the page's
real weight into it ({{KB}}, and {{X}} = how many times lighter it is than a 3 000 KB
phone photo), so the figures the page quotes about itself are true by construction.
Fails if the page reaches 50 KB.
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

size = len(s.replace('{{KB}}', '00').replace('{{X}}', '00').encode())
kb = math.ceil(size / 1024)
s = s.replace('{{KB}}', str(kb)).replace('{{X}}', str(round(3000 / kb)))
assert '{{' not in s and len(s.encode()) < 50 * 1024, len(s.encode())

out = root / 'web/offres/index.html'
out.parent.mkdir(exist_ok=True)
out.write_text(s)
print(len(s.encode()), 'bytes ->', kb, 'KB')
