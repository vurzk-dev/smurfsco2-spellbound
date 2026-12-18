"""Give the game's own lettering the Turkish characters it never had.

fonts.swf carries the same typeface twice: DefineFont4 (an OpenType/CFF font, used by the Flex labels) and DefineFont3
(Flash shapes, used by text fields).  The missing letters are composed from existing outlines plus a drawn accent and are
added to both copies in memory; the original file is never changed."""
import math, struct, zlib

NEW = 'ğĞşŞıİ'


# --- reading CFF glyphs -------------------------------------------------------------------------------------------
def read_index(c, o):
    n = struct.unpack_from('>H', c, o)[0]
    if not n:
        return [], o + 2
    z = c[o + 2]
    off = [int.from_bytes(c[o + 3 + i * z:o + 3 + (i + 1) * z], 'big') for i in range(n + 1)]
    base = o + 2 + (n + 1) * z
    return [c[base + off[i]:base + off[i + 1]] for i in range(n)], base + off[-1]


def write_index(items):
    out, pos = struct.pack('>HB', len(items), 4), 1
    for it in [*items, None]:
        out += struct.pack('>I', pos)
        pos += len(it) if it is not None else 0
    return out + b''.join(items)


def read_dict(x):
    d, s, i = {}, [], 0
    while i < len(x):
        v = x[i]
        if v <= 21:
            i += 1
            if v == 12:
                v = (12, x[i])
                i += 1
            d[v], s = s, []
        elif v == 28:
            s.append(struct.unpack_from('>h', x, i + 1)[0]); i += 3
        elif v == 29:
            s.append(struct.unpack_from('>i', x, i + 1)[0]); i += 5
        elif v == 30:
            i += 1
            while x[i] & 15 != 15:
                i += 1
            i += 1
            s.append(0)
        elif v < 247:
            s.append(v - 139); i += 1
        elif v < 251:
            s.append((v - 247) * 256 + x[i + 1] + 108); i += 2
        else:
            s.append(-(v - 251) * 256 - x[i + 1] - 108); i += 2
    return d


def outline(code, subrs):
    """Type 2 charstring -> contours: [(x, y), then (x, y) lines or (x1, y1, x2, y2, x, y) curves, ...]"""
    cs, s, st = [], [], {'x': 0, 'y': 0, 'hints': 0, 'end': False}
    bias = 107 if len(subrs) < 1240 else 1131 if len(subrs) < 33900 else 32768

    def move(dx, dy):
        st['x'] += dx; st['y'] += dy
        cs.append([(st['x'], st['y'])])

    def line(dx, dy):
        st['x'] += dx; st['y'] += dy
        cs[-1].append((st['x'], st['y']))

    def curve(a, b, c, d, e, f):
        x1, y1 = st['x'] + a, st['y'] + b
        x2, y2 = x1 + c, y1 + d
        st['x'], st['y'] = x2 + e, y2 + f
        cs[-1].append((x1, y1, x2, y2, st['x'], st['y']))

    def run(p):
        i = 0
        while i < len(p) and not st['end']:
            v = p[i]; i += 1
            if v == 28:
                s.append(struct.unpack_from('>h', p, i)[0]); i += 2
            elif v == 255:
                s.append(struct.unpack_from('>i', p, i)[0] / 65536); i += 4
            elif v >= 251:
                s.append(-(v - 251) * 256 - p[i] - 108); i += 1
            elif v >= 247:
                s.append((v - 247) * 256 + p[i] + 108); i += 1
            elif v >= 32:
                s.append(v - 139)
            elif v in (10, 29):
                run(subrs[int(s.pop()) + bias])
            elif v == 11:
                return
            else:
                a = s[:]
                s.clear()
                if v in (1, 3, 18, 23):
                    st['hints'] += len(a) // 2
                elif v in (19, 20):
                    st['hints'] += len(a) // 2
                    i += (st['hints'] + 7) // 8
                elif v == 21:
                    move(*a[-2:])
                elif v == 22:
                    move(a[-1], 0)
                elif v == 4:
                    move(0, a[-1])
                elif v == 5:
                    for k in range(0, len(a) - 1, 2):
                        line(a[k], a[k + 1])
                elif v in (6, 7):
                    for k, d in enumerate(a):
                        line(d, 0) if (v == 6) == (k % 2 == 0) else line(0, d)
                elif v == 8:
                    for k in range(0, len(a) - 5, 6):
                        curve(*a[k:k + 6])
                elif v == 24:
                    for k in range(0, len(a) - 2, 6):
                        curve(*a[k:k + 6])
                    line(*a[-2:])
                elif v == 25:
                    for k in range(0, len(a) - 6, 2):
                        line(a[k], a[k + 1])
                    curve(*a[-6:])
                elif v == 26:
                    f = a.pop(0) if len(a) % 4 else 0
                    for k in range(0, len(a), 4):
                        curve(f, a[k], a[k + 1], a[k + 2], 0, a[k + 3]); f = 0
                elif v == 27:
                    f = a.pop(0) if len(a) % 4 else 0
                    for k in range(0, len(a), 4):
                        curve(a[k], f, a[k + 1], a[k + 2], a[k + 3], 0); f = 0
                elif v in (30, 31):
                    last = a.pop() if len(a) % 4 else 0
                    for k in range(0, len(a), 4):
                        z = last if k + 4 >= len(a) else 0
                        if (v == 31) == (k // 4 % 2 == 0):
                            curve(a[k], 0, a[k + 1], a[k + 2], z, a[k + 3])
                        else:
                            curve(0, a[k], a[k + 1], a[k + 2], a[k + 3], z)
                elif v == 14:
                    st['end'] = True
                else:
                    raise ValueError(f'charstring operator {v}')
    run(code)
    return cs


def box(contours):
    p = [(q[-2], q[-1]) for c in contours for q in c]
    return min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p)


def area(c):
    p = [(q[-2], q[-1]) for q in c]
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2


def shift(contours, dx, dy):
    return [[tuple(v + (dx, dy)[i % 2] for i, v in enumerate(q)) for q in c] for c in contours]


# --- composing ----------------------------------------------------------------------------------------------------
def compose(get):
    """get(letter) -> contours. Returns {letter: (base letter, contours)}."""
    i = sorted(get('i'), key=lambda c: box([c])[1])
    stem, dot = i[:-1], i[-1]
    solid = 1 if area(dot) > 0 else -1

    def poly(points):
        return points if area(points) * solid > 0 else points[:1] + points[1:][::-1]

    def arc(cx, cy, rx, ry, a0, a1, n=12):
        return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]

    def breve(letter):
        x0, _, x1, top = box(get(letter))
        cx, y = (x0 + x1) / 2 + 10, top + 150
        return poly(arc(cx, y, 135, 125, 180, 360) + arc(cx, y, 70, 55, 360, 180))

    def cedilla(letter):
        x0, low, x1, _ = box(get(letter))
        cx = (x0 + x1) / 2
        return poly([(cx - 25, low + 30), (cx + 35, low + 30), (cx + 25, low - 35)] + arc(cx + 10, low - 100, 80, 70, 70, -140)
                    + [(cx - 45, low - 115)] + arc(cx + 5, low - 100, 30, 25, -120, 80) + [(cx - 30, low - 55)])

    def dotted(letter):
        a, b = box(get(letter)), box([dot])
        return shift([dot], (a[0] + a[2] - b[0] - b[2]) / 2, a[3] + 45 - b[1])[0]

    return {'ğ': ('g', get('g') + [breve('g')]), 'Ğ': ('G', get('G') + [breve('G')]), 'ş': ('s', get('s') + [cedilla('s')]),
            'Ş': ('S', get('S') + [cedilla('S')]), 'ı': ('i', stem), 'İ': ('I', get('I') + [dotted('I')])}


# --- OpenType side --------------------------------------------------------------------------------------------------
def number(v):
    return b'\x1c' + struct.pack('>h', round(v))


def charstring(contours):
    """Absolute outline -> unhinted Type 2 charstring. Rounds positions, not deltas, so contours close exactly."""
    out, x, y = b'', 0, 0

    def to(px, py):
        nonlocal x, y
        px, py = round(px), round(py)
        r = number(px - x) + number(py - y)
        x, y = px, py
        return r
    for c in contours:
        out += to(*c[0]) + b'\x15'
        for q in c[1:]:
            out += to(*q) + b'\x05' if len(q) == 2 else to(*q[:2]) + to(*q[2:4]) + to(*q[4:]) + b'\x08'
    return out + b'\x0e'


def sfnt_tables(f):
    return {f[12 + 16 * i:16 + 16 * i].decode(): f[(o := struct.unpack_from('>I', f, 20 + 16 * i)[0]):o + struct.unpack_from('>I', f, 24 + 16 * i)[0]]
            for i in range(struct.unpack_from('>H', f, 4)[0])}


def build_sfnt(tables):
    n = len(tables)
    k = int(math.log2(n))
    head, body, pos = struct.pack('>4sHHHH', b'OTTO', n, 16 << k, k, 16 * n - (16 << k)), b'', 12 + 16 * n
    for tag in sorted(tables):
        t = tables[tag]
        pad = t + b'\0' * (-len(t) % 4)
        head += struct.pack('>4sIII', tag.encode(), sum(struct.unpack(f'>{len(pad) // 4}I', pad)) & 0xFFFFFFFF, pos + len(body), len(t))
        body += pad
    return head + body


def read_cmap(t):
    """Format 4 subtable -> {code: glyph}"""
    for i in range(struct.unpack_from('>H', t, 2)[0]):
        o = struct.unpack_from('>I', t, 8 + 8 * i)[0]
        if struct.unpack_from('>H', t, o)[0] == 4:
            n = struct.unpack_from('>H', t, o + 6)[0] // 2
            end, start, delta, rng = (struct.unpack_from(f'>{n}H', t, o + 14 + 2 * n * k + (2 if k else 0)) for k in range(4))
            m, base = {}, o + 16 + 6 * n
            for s in range(n):
                for c in range(start[s], end[s] + 1):
                    if c == 0xFFFF:
                        continue
                    g = c if not rng[s] else struct.unpack_from('>H', t, base + 2 * s + rng[s] + 2 * (c - start[s]))[0]
                    if g:
                        m[c] = (g + delta[s]) & 0xFFFF
            return m
    raise ValueError('no format 4 cmap')


def write_cmap(m):
    segs = [(c, c, (g - c) & 0xFFFF) for c, g in sorted(m.items())] + [(0xFFFF, 0xFFFF, 1)]
    n = len(segs)
    k = int(math.log2(n))
    body = struct.pack('>4H', 2 * n, 2 << k, k, 2 * n - (2 << k)) + b''.join(struct.pack('>H', s[1]) for s in segs) + b'\0\0'
    body += b''.join(struct.pack('>H', s[0]) for s in segs) + b''.join(struct.pack('>H', s[2]) for s in segs) + b'\0\0' * n
    return struct.pack('>HHHHI', 0, 1, 3, 1, 12) + struct.pack('>HHH', 4, len(body) + 6, 0) + body


class OpenType:
    def __init__(self, data):
        self.t = sfnt_tables(data)
        c = self.cff = self.t['CFF ']
        _, o = read_index(c, c[2])
        self.top_at = o
        tops, o = read_index(c, o)
        self.top = read_dict(tops[0])
        self.glyphs, end = read_index(c, self.top[17][0])
        assert end == len(c), 'glyph table is expected at the end of the CFF block'
        size, at = read_dict(read_index(c, self.top[(12, 36)][0])[0][0])[18]
        private = read_dict(c[at:at + size])
        self.subrs = read_index(c, at + private[19][0])[0] if 19 in private else []
        self.cmap = read_cmap(self.t['cmap'])

    def get(self, ch):
        return outline(self.glyphs[self.cmap[ord(ch)]], self.subrs)

    def advance(self, ch):
        return struct.unpack_from('>H', self.t['hmtx'], 4 * self.cmap[ord(ch)])[0]

    def extended(self, made):
        t, old = dict(self.t), len(self.glyphs)
        count = old + len(made)
        cff = bytearray(self.cff[:self.top[17][0]])
        enc = lambda v: bytes(((v - 108) // 256 + 247, (v - 108) % 256))
        at = cff.index(enc(old) + b'\x0c\x22', self.top_at)       # Top DICT: CIDCount
        cff[at:at + 2] = enc(count)
        sel, chs = self.top[(12, 37)][0], self.top[15][0]
        assert cff[sel] == 3 and cff[sel + 1:sel + 3] == b'\0\1' and cff[chs] == 1 and cff[chs + 3] == old - 2
        cff[sel + 6:sel + 8] = struct.pack('>H', count)           # FDSelect sentinel
        cff[chs + 3] = count - 2                                  # charset range
        glyphs = self.glyphs + [charstring(c) for _, c in made.values()]
        t['CFF '] = bytes(cff) + write_index(glyphs)
        t['hmtx'] = t['hmtx'][:4 * old] + b''.join(struct.pack('>Hh', self.advance(b), round(box(c)[0])) for b, c in made.values())
        t['hhea'] = t['hhea'][:34] + struct.pack('>H', count)
        t['maxp'] = t['maxp'][:4] + struct.pack('>H', count)
        t['cmap'] = write_cmap({**self.cmap, **{ord(ch): old + i for i, ch in enumerate(made)}})
        return build_sfnt(t)


# --- Flash shape side -------------------------------------------------------------------------------------------------
class Bits:
    def __init__(self):
        self.v = ''

    def u(self, v, n):
        self.v += format(v, f'0{n}b') if n else ''

    def s(self, v, n):
        self.u(v & (1 << n) - 1, n)

    def bytes(self):
        v = self.v + '0' * (-len(self.v) % 8)
        return bytes(int(v[i:i + 8], 2) for i in range(0, len(v), 8))


def shape(contours, k=20.48):
    """Outline -> glyph SHAPE (y points down, curves flattened finely)."""
    b = Bits()
    b.u(1, 4); b.u(0, 4)
    x = y = 0
    first = True
    for c in contours:
        pts, px, py = [], *c[0]
        for q in c:
            if len(q) == 2:
                pts.append(q)
            else:
                for i in range(1, 7):
                    u = i / 6
                    pts.append(tuple((1 - u) ** 3 * p + 3 * u * (1 - u) ** 2 * a + 3 * u * u * (1 - u) * d + u ** 3 * e
                                     for p, a, d, e in zip((px, py), q[:2], q[2:4], q[4:])))
            px, py = q[-2:]
        pts = [(round(a * k), round(-d * k)) for a, d in pts]
        b.u(0, 1); b.u(3 if first else 1, 5)
        n = max(abs(pts[0][0]), abs(pts[0][1])).bit_length() + 1
        b.u(n, 5); b.s(pts[0][0], n); b.s(pts[0][1], n)
        if first:
            b.u(1, 1)
            first = False
        x, y = pts[0]
        for a, d in pts[1:] + pts[:1]:
            dx, dy = a - x, d - y
            if dx or dy:
                n = max(2, max(abs(dx), abs(dy)).bit_length() + 1)
                b.u(3, 2); b.u(n - 2, 4); b.u(1, 1); b.s(dx, n); b.s(dy, n)
            x, y = a, d
    b.u(0, 6)
    return b.bytes()


def rect(contours, k=20.48):
    x0, y0, x1, y1 = box(contours)
    v = [round(x0 * k), round(x1 * k), round(-y1 * k), round(-y0 * k)]
    b, n = Bits(), max(abs(i) for i in v).bit_length() + 1
    b.u(n, 5)
    for i in v:
        b.s(i, n)
    return b.bytes()


def extend_font3(d, made):
    flags, nl = d[2], d[4]
    head, o = d[:5 + nl], 5 + nl
    n = struct.unpack_from('<H', d, o)[0]
    o += 2
    wide = 4 if flags & 8 else 2
    off = struct.unpack_from(f'<{n + 1}' + ('I' if wide == 4 else 'H'), d, o)
    shapes = [d[o + off[i]:o + off[i + 1]] for i in range(n)]
    p = o + off[n]
    codes = struct.unpack_from(f'<{n}H', d, p)
    p += 2 * n
    metrics = d[p:p + 6]
    adv = struct.unpack_from(f'<{n}h', d, p + 6)
    p += 6 + 2 * n
    rects = []
    for _ in range(n):
        size = (5 + 4 * (d[p] >> 3) + 7) // 8
        rects.append(d[p:p + size])
        p += size
    rows = {c: r for c, *r in zip(codes, shapes, adv, rects)}
    for ch, (base, outline_) in made.items():
        rows[ord(ch)] = [shape(outline_), rows[ord(base)][1], rect(outline_)]
    codes = sorted(rows)
    n, pos, table = len(codes), 4 * (len(codes) + 1), b''
    for c in codes:
        table += struct.pack('<I', pos)
        pos += len(rows[c][0])
    return (head[:2] + bytes((flags | 8,)) + head[3:] + struct.pack('<H', n) + table + struct.pack('<I', pos) + b''.join(rows[c][0] for c in codes)
            + struct.pack(f'<{n}H', *codes) + metrics + struct.pack(f'<{n}h', *(rows[c][1] for c in codes)) + b''.join(rows[c][2] for c in codes) + d[p:])


def patch(data):
    """fonts.swf bytes in, fonts.swf bytes out"""
    body = zlib.decompress(data[8:]) if data[:3] == b'CWS' else data[8:]
    start = (5 + 4 * (body[0] >> 3) + 7) // 8 + 4
    tags, o = [], start
    while o < len(body):
        h = struct.unpack_from('<H', body, o)[0]
        o, size = o + 2, h & 63
        if size == 63:
            size, o = struct.unpack_from('<I', body, o)[0], o + 4
        tags.append((h >> 6, body[o:o + size]))
        o += size
    i = next(i for i, (t, _) in enumerate(tags) if t == 91)
    cut = tags[i][1].index(0, 3) + 1
    font = OpenType(tags[i][1][cut:])
    made = compose(font.get)
    out = body[:start]
    for t, d in tags:
        if t == 91:
            d = d[:cut] + font.extended(made)
        elif t == 75:
            d = extend_font3(d, made)
        elif t == 73:                  # alignment zones list one entry per glyph; optional, so leave them out
            continue
        out += struct.pack('<HI', t << 6 | 63, len(d)) + d
    return b'FWS' + data[3:4] + struct.pack('<I', len(out) + 8) + out
