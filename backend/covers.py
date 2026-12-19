"""Generated book covers (SVG). Used whenever a book has no uploaded cover image.

These are original, stylised covers drawn from the book's title and author, so the
library always looks complete. Uploading a real cover on the Books page replaces them.
"""
import hashlib, random, textwrap
from xml.sax.saxutils import escape

# title -> (top colour, bottom colour, accent colour, motif)
PALETTES = {
    '1984': ('#2b0a0f', '#8a1424', '#ff5a52', 'eye'),
    'Cosmos': ('#0b1033', '#4b2a8f', '#ffd36e', 'stars'),
    'Clean Code': ('#0b3433', '#1f7a6d', '#b8f2d8', 'braces'),
    'Sapiens': ('#b8481a', '#f2a65a', '#fff1d6', 'sun'),
    'Computer Networks': ('#0a2a5e', '#2563eb', '#a9ccff', 'nodes'),
    'Animal Farm': ('#2f5d2a', '#a3c860', '#fff3b0', 'hills'),
    'Pale Blue Dot': ('#04060d', '#16213d', '#6fb7ff', 'dot'),
    'Homo Deus': ('#171204', '#7a5a14', '#ffd34d', 'halo'),
}
FALLBACK = [
    ('#3b1d6e', '#c04f9a', '#ffe2f3'), ('#0f4c5c', '#5fa8a0', '#e0fbfc'), ('#5c2a0e', '#d98e3b', '#fff0d9'),
    ('#1d2b53', '#7e57c2', '#e8e0ff'), ('#13392b', '#52b788', '#d8f3dc'), ('#4a1c2b', '#e06377', '#ffe3e8'),
]
MOTIFS = ['circles', 'hills', 'stripes', 'nodes', 'halo', 'stars']


def _motif(kind, c1, c2, acc, rnd):
    if kind == 'eye':
        return (f'<ellipse cx="100" cy="100" rx="66" ry="36" fill="none" stroke="{acc}" stroke-width="3"/>'
                f'<circle cx="100" cy="100" r="24" fill="{acc}"/><circle cx="100" cy="100" r="10" fill="{c1}"/>'
                + ''.join(f'<line x1="{100 + 80 * x}" y1="{100 - 50 * y}" x2="{100 + 96 * x}" y2="{100 - 62 * y}" stroke="{acc}" stroke-width="2" stroke-linecap="round" opacity=".7"/>'
                          for x, y in ((0, 1), (.6, .8), (-.6, .8), (.9, .3), (-.9, .3))))
    if kind == 'stars':
        s = ''.join(f'<circle cx="{rnd.randint(14, 186)}" cy="{rnd.randint(16, 176)}" r="{rnd.choice((.8, 1, 1.4, 1.8))}" fill="#fff" opacity="{rnd.choice((.5, .8, 1))}"/>' for _ in range(46))
        return (s + f'<circle cx="104" cy="98" r="38" fill="{acc}" opacity=".95"/><circle cx="92" cy="88" r="38" fill="{c1}" opacity=".35"/>'
                f'<ellipse cx="104" cy="98" rx="68" ry="12" fill="none" stroke="{acc}" stroke-width="3" transform="rotate(-18 104 98)" opacity=".85"/>')
    if kind == 'braces':
        return (f'<text x="100" y="140" font-family="Consolas,Menlo,monospace" font-size="120" font-weight="700" fill="{acc}" text-anchor="middle" opacity=".95">{{}}</text>'
                + ''.join(f'<rect x="{62 + i * 4}" y="{158 + i * 8}" width="{76 - i * 10}" height="3" rx="1.5" fill="{acc}" opacity=".5"/>' for i in range(3)))
    if kind == 'sun':
        bars = ''.join(f'<rect x="36" y="{118 + i * 12}" width="128" height="{3 + i * 2}" fill="{c2}"/>' for i in range(4))
        return f'<circle cx="100" cy="110" r="52" fill="{acc}"/>' + bars + f'<rect x="20" y="172" width="160" height="2" fill="{acc}" opacity=".6"/>'
    if kind == 'nodes':
        pts = [(36, 120), (74, 60), (122, 90), (160, 48), (150, 140), (92, 150), (60, 176)]
        edges = [(0, 1), (1, 2), (2, 3), (2, 4), (4, 5), (5, 0), (5, 6), (1, 5)]
        return (''.join(f'<line x1="{pts[a][0]}" y1="{pts[a][1]}" x2="{pts[b][0]}" y2="{pts[b][1]}" stroke="{acc}" stroke-width="2" opacity=".7"/>' for a, b in edges)
                + ''.join(f'<circle cx="{x}" cy="{y}" r="8" fill="{c1}" stroke="{acc}" stroke-width="3"/>' for x, y in pts))
    if kind == 'hills':
        return (f'<circle cx="146" cy="58" r="22" fill="{acc}"/>'
                f'<path d="M0 170 Q50 110 110 150 T200 130 V200 H0Z" fill="{c1}" opacity=".85"/>'
                f'<path d="M0 190 Q60 140 120 176 T200 160 V200 H0Z" fill="{c1}"/>'
                f'<rect x="40" y="128" width="26" height="22" fill="{acc}" opacity=".9"/><path d="M36 128 L53 112 L70 128Z" fill="{acc}"/>')
    if kind == 'dot':
        return (f'<polygon points="0,20 200,70 200,86 0,48" fill="{acc}" opacity=".12"/>'
                f'<circle cx="128" cy="76" r="16" fill="{acc}" opacity=".18"/><circle cx="128" cy="76" r="4" fill="{acc}"/>'
                + ''.join(f'<circle cx="{rnd.randint(10, 190)}" cy="{rnd.randint(12, 180)}" r=".9" fill="#fff" opacity=".6"/>' for _ in range(30)))
    if kind == 'halo':
        return (''.join(f'<circle cx="100" cy="100" r="{r}" fill="none" stroke="{acc}" stroke-width="{2.4 - i * .4}" opacity="{1 - i * .2:.1f}"/>' for i, r in enumerate((26, 44, 62, 80)))
                + f'<circle cx="100" cy="100" r="12" fill="{acc}"/>')
    if kind == 'stripes':
        return ''.join(f'<rect x="{18 + i * 30}" y="{30 + (i % 3) * 14}" width="18" height="{110 - (i % 3) * 14}" rx="9" fill="{acc}" opacity="{.35 + (i % 3) * .22:.2f}"/>' for i in range(6))
    return ''.join(f'<circle cx="{rnd.randint(30, 170)}" cy="{rnd.randint(30, 160)}" r="{rnd.randint(16, 44)}" fill="{acc}" opacity=".{rnd.randint(18, 40)}"/>' for _ in range(7))


def cover_svg(title, author=''):
    title = (title or 'Untitled').strip()
    seed = int(hashlib.md5(title.encode()).hexdigest()[:8], 16)
    rnd = random.Random(seed)
    if title in PALETTES:
        c1, c2, acc, kind = PALETTES[title]
    else:
        c1, c2, acc = FALLBACK[seed % len(FALLBACK)]
        kind = MOTIFS[(seed >> 3) % len(MOTIFS)]
    lines = textwrap.wrap(title, 11)[:4] or [title[:11]]
    size = 24 if max(map(len, lines)) <= 8 else 20 if max(map(len, lines)) <= 10 else 17
    y0 = 214 if len(lines) < 3 else 206
    text = ''.join(f'<tspan x="100" dy="{0 if i == 0 else size * 1.15:.1f}">{escape(l)}</tspan>' for i, l in enumerate(lines))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 300" role="img" aria-label="{escape(title)}">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>
<linearGradient id="s" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000" stop-opacity=".45"/><stop offset=".6" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient></defs>
<rect width="200" height="300" fill="url(#g)"/>
<g transform="translate(0 6)">{_motif(kind, c1, c2, acc, rnd)}</g>
<rect y="196" width="200" height="104" fill="#000" opacity=".18"/>
<text x="100" y="{y0}" font-family="Georgia,'Times New Roman',serif" font-size="{size}" font-weight="700" fill="#fff" text-anchor="middle" letter-spacing=".5">{text}</text>
<line x1="70" x2="130" y1="274" y2="274" stroke="{acc}" stroke-width="1.5" opacity=".8"/>
<text x="100" y="289" font-family="Arial,Helvetica,sans-serif" font-size="9.5" fill="#fff" text-anchor="middle" letter-spacing="1.6" opacity=".9">{escape((author or '').upper()[:26])}</text>
<rect width="14" height="300" fill="url(#s)"/><rect x="14" width="1.2" height="300" fill="#fff" opacity=".25"/>
</svg>'''
