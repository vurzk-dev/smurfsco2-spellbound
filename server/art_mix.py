"""New pictures put together from pictures of the game, in memory: level 6 houses (the level 5 house, adorned) and snow on the grass."""
import re, struct, zlib
from portrait_fix import tags, tag


def opened(data):
    body = zlib.decompress(data[8:]) if data[:3] == b'CWS' else data[8:]
    start = (5 + 4 * (body[0] >> 3) + 7) // 8 + 4
    return body[:start], list(tags(body, start))


def names(all_):
    """Symbol -> character id of a library."""
    out = {}
    for code, d in all_:
        if code == 76:
            o = 2
            for _ in range(struct.unpack_from('<H', d)[0]):
                end = d.index(0, o + 2)
                out[d[o + 2:end].decode()] = struct.unpack_from('<H', d, o)[0]
                o = end + 1
    return out


def place(depth, id, x=0, y=0, scale=1.0, flip=False, tint=None):
    """A PlaceObject2 tag. tint: what every colour is multiplied with (256 = as it is) and what is added to it, for red, green and blue."""
    num = lambda v, n: f'{int(v) & (1 << n) - 1:0{n}b}'
    bits = '1' + num(22, 5) + num(scale * 65536 * (-1 if flip else 1), 22) + num(scale * 65536, 22) + '0' + num(20, 5) + num(x * 20, 20) + num(y * 20, 20)
    pad = lambda b: (b + '0' * (-len(b) % 8))
    data = bytes([6 | 8 * bool(tint)]) + struct.pack('<HH', depth, id)
    bits = pad(bits) + (pad('11' + num(11, 4) + ''.join(num(v, 11) for v in (*tint[0], 256, *tint[1], 0))) if tint else '')
    return tag(26, data + int(bits, 2).to_bytes(len(bits) // 8, 'big'))


def still(d):
    """What a clip shows in its first frame: part of a house does not move."""
    out = []
    for code, x in tags(d, 4):
        if code == 1:
            break
        if code == 26:
            out.append((code, x))
    return out


def characters(all_, root):
    """The drawing with this id and everything it is made of, in the order of the library."""
    here = {struct.unpack_from('<H', d)[0]: (code, d) for code, d in all_ if code in (2, 22, 32, 83, 39, 46, 84)}
    found, queue = set(), [root]
    while queue:
        id = queue.pop()
        if id not in found:
            found.add(id)
            code, d = here[id]
            if code == 39:
                queue += [struct.unpack_from('<H', x, 3)[0] for c, x in still(d) if x[0] & 2]
    return [(id, *here[id]) for id in here if id in found]


def renumbered(code, d, by):
    """A drawing with all ids raised, so that it fits into another library."""
    up = lambda b: struct.pack('<H', struct.unpack('<H', b)[0] + by)
    if code == 39:
        return up(d[:2]) + b'\1\0' + b''.join(tag(c, x[:3] + up(x[3:5]) + x[5:] if x[0] & 2 else x) for c, x in still(d)) + tag(1, b'') + tag(0, b'')
    return up(d[:2]) + d[2:]


END = tag(1, b'') + tag(0, b'')


def held(d, id):
    """The symbol, showing only this one drawing: of a clip with several things in it the client takes the first and forgets the rest, and how it is tinted."""
    return d[:2] + b'\1\0' + place(1, id) + END


def renamed(all_, old, new):
    """Another name for a symbol, in the list of symbols and in the code (where strings have their length in front)."""
    a, b = old.encode(), new.encode()
    return [(code, d.replace(a + b'\0', b + b'\0') if code == 76 else d.replace(bytes([len(a)]) + a, bytes([len(b)]) + b) if code == 82 else d) for code, d in all_]


def library(head, all_, version=15):
    out = head + b''.join(tag(code, d) for code, d in all_)
    return b'FWS' + bytes([version]) + struct.pack('<I', len(out) + 8) + out


# --- level 6 houses ---
# what is added to the level 5 house: picture, left, top, size; a first '<' puts it behind the house
FLAG, STAR = '<Decoration_SmurfVillageFlag', 'Resource_TopStar'
BETTER = {
    'HandyHouse': (((FLAG, -24, -20, .95), (STAR, 62, -12, 1.25), ('Decoration_GlowingLamp', 2, 133, .9)),
                   (('Decoration_BlueFlowerPatch', 46, 212, .95), ('Decoration_YellowFlowerPatch', 10, 210, .85)),
                   (('Decoration_CandyCane', 56, 205, 1), ('Decoration_ChristmasGiftbox', 6, 198, .65))),
    'FarmerHouse': (((FLAG, -6, -22, .95), (STAR, 94, -14, 1.25), ('Decoration_GlowingLamp', 22, 140, .9)),
                    (('Decoration_HayBale', 44, 206, .8), ('Decoration_YellowFlowerPatch', 12, 214, .85)),
                    (('Decoration_HayBale', 44, 206, .8), ('Decoration_ChristmasGiftbox', 6, 205, .55))),
    'GreedyHouse': (((FLAG, -12, -34, .95), (STAR, 62, -14, 1.25), ('Decoration_CakeStand', 68, 160, .95)),
                    (('Decoration_PinkFlowerPatch', 34, 188, .9), ('Decoration_FruitBowl', 6, 170, .8)),
                    (('Decoration_CandyCane', 36, 176, .95), ('Decoration_FruitBowl', 6, 170, .8)))}
TOP = 6


def house_parts(house, winter):
    always, summer, cold = BETTER[house]
    return always + (cold if winter else summer)


def better(base, name, items, read):
    """The library of a house once more, under a new name and adorned. read(picture) gives the library a picture is in."""
    head, all_ = opened(read(base))
    root, last = names(all_)[base], max(struct.unpack_from('<H', d)[0] for code, d in all_ if code in (2, 22, 32, 39, 83))
    drawn, behind, front = [], b'', b''
    for i, (what, x, y, size) in enumerate(items, 1):
        other = opened(read(what.lstrip('<')))[1]
        id = names(other)[what.lstrip('<')]
        parts = characters(other, id)
        drawn += [(code, renumbered(code, d, last)) for _, code, d in parts]
        if what[0] == '<':
            behind += place(i, id + last, x, y, size)
        else:
            front += place(200 + i, id + last, x, y, size)
        last += max(p[0] for p in parts)
    out = []
    for code, d in renamed(all_, base, name):
        if code == 39 and struct.unpack_from('<H', d)[0] == root:
            own = b''.join(tag(26, x[:1] + struct.pack('<H', struct.unpack_from('<H', x, 1)[0] + 100) + x[3:]) for _, x in still(d))
            out += drawn
            out.append((39, struct.pack('<HH', last + 1, 1) + behind + own + front + END))
            d = held(d, last + 1)
        out.append((code, d))
    return library(head, out)


def box(base, items, bounds):
    """Where the adorned house ends (left, top, width, height, frames), and in there the house itself, which has to stand where it stood."""
    own = bounds[base][:4]
    a = [own] + [[x + bounds[w][0] * z, y + bounds[w][1] * z, bounds[w][2] * z, bounds[w][3] * z] for w, x, y, z in ((i[0].lstrip('<'), *i[1:]) for i in items)]
    left, top = min(r[0] for r in a), min(r[1] for r in a)
    wide, tall = max(r[0] + r[2] for r in a) - left, max(r[1] + r[3] for r in a) - top
    return [round(v, 1) for v in (left, top, wide, tall)] + [1] + [round(v, 1) for v in (own[0] - left, own[1] - top, own[2], own[3])]


# --- snow on the ground ---
SNOW = (50, 30, 50), (205, 215, 232)                # every colour of the grass becomes nearly white, its pattern stays


def snowed(base, name, read):
    """The library of a picture once more, under a new name and with snow on it."""
    head, all_ = opened(read(base))
    old = names(all_)
    root, new = old[base], max(struct.unpack_from('<H', d)[0] for code, d in all_ if code in (2, 22, 32, 39, 83)) + 1
    out = []
    for code, d in renamed(all_, base, name):
        if code == 39 and struct.unpack_from('<H', d)[0] == root:
            out.append((39, struct.pack('<H', new) + d[2:]))
            out.append((39, struct.pack('<HH', new + 1, 1) + place(1, new, tint=SNOW) + END))
            d = held(d, new + 1)
        out.append((code, d))
    return library(head, out)


# --- all of them: new picture -> how it is made ---
WHITE = {'Grassland': 'Grassland_Winter'}
MADE = {f'House_{h}_{w}Lv{TOP}': ('better', f'House_{h}_{w}Lv{TOP - 1}', house_parts(h, bool(w))) for h in BETTER for w in ('', 'Winter_')}
MADE.update({new: ('snowed', old) for old, new in WHITE.items()})
FILES = {f'Mix_{k}.swf': k for k in MADE}


def register(art, bounds):
    """Add the new pictures to the lists of files and sizes."""
    for file, k in FILES.items():
        how, base, *items = MADE[k]
        art[k], bounds[k] = [file], box(base, items[0], bounds) if how == 'better' else bounds[base]


def make(file, read):
    k = FILES[file]
    how, base, *items = MADE[k]
    return better(base, k, items[0], read) if how == 'better' else snowed(base, k, read)
