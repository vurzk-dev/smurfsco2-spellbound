"""Quest windows expect portraits that stand left of their own origin (UI_NPC_Quest_*); of Papa only the plain kind survives,
which starts at the origin and would cover the text.  Applied in memory to the library that holds him."""
import struct, zlib

SHIFT = {b'UI_NPC_PapaThink': (-105, 10), b'UI_NPC_PapaHappy': (-125, 0)}        # pixels


def tags(d, o):
    while o < len(d):
        h = struct.unpack_from('<H', d, o)[0]
        o, n = o + 2, h & 63
        if n == 63:
            n, o = struct.unpack_from('<I', d, o)[0], o + 4
        yield h >> 6, d[o:o + n]
        o += n


def tag(code, data):
    return struct.pack('<HI', code << 6 | 63, len(data)) + data


def moved(place, dx, dy):
    """A PlaceObject2 tag with its translation changed."""
    flags, o = place[0], 3
    o += 2 * bool(flags & 2)
    bits, p, out = ''.join(f'{b:08b}' for b in place[o:]), 0, ''
    if flags & 4:
        for _ in range(2):                       # scale, then rotation: kept as they are
            size = 6 + 2 * int(bits[p + 1:p + 6], 2) if bits[p] == '1' else 1
            out, p = out + bits[p:p + size], p + size
        n = int(bits[p:p + 5], 2)
        x, y = (int(bits[a:a + n] or '0', 2) - (bits[a:a + 1] == '1' and n > 0) * (1 << n) for a in (p + 5, p + 5 + n))
        p += 5 + 2 * n
    else:
        out, x, y = '00', 0, 0
    out += f'{20:05b}' + ''.join(f'{(v + 20 * d) & 0xFFFFF:020b}' for v, d in ((x, dx), (y, dy)))
    rest = place[o + (p + 7) // 8:]
    out += '0' * (-len(out) % 8)
    return bytes([flags | 4]) + place[1:o] + int(out, 2).to_bytes(len(out) // 8, 'big') + rest


def patch(data):
    body = zlib.decompress(data[8:]) if data[:3] == b'CWS' else data[8:]
    start, who = (5 + 4 * (body[0] >> 3) + 7) // 8 + 4, {}
    for code, d in tags(body, start):
        if code == 76:                           # SymbolClass: id, name
            o = 2
            for _ in range(struct.unpack_from('<H', d)[0]):
                end = d.index(0, o + 2)
                if d[o + 2:end] in SHIFT:
                    who[struct.unpack_from('<H', d, o)[0]] = SHIFT[d[o + 2:end]]
                o = end + 1
    out = body[:start]
    for code, d in tags(body, start):
        shift = who.get(struct.unpack_from('<H', d)[0]) if code == 39 else None
        if shift:
            d = d[:4] + b''.join(tag(c, moved(x, *shift) if c == 26 and x[0] & 2 else x) for c, x in tags(d, 4))
        out += tag(code, d)
    return b'FWS' + data[3:4] + struct.pack('<I', len(out) + 8) + out, len(who)


def statue(living, stone):
    """The library of the living Papa Smurf with two more poses: the statue, the only villager's art left of him, as 'cursed_1', and a joyful jump."""
    def opened(data):
        body = zlib.decompress(data[8:]) if data[:3] == b'CWS' else data[8:]
        start = (5 + 4 * (body[0] >> 3) + 7) // 8 + 4
        return body, start, list(tags(body, start))
    shape = next(d for code, d in opened(stone)[2] if code == 2)
    body, start, all_ = opened(living)
    last = max(struct.unpack_from('<H', d)[0] for code, d in all_ if code in (2, 22, 32, 39))
    bare, id = struct.pack('<H', last + 1), struct.pack('<H', last + 2)
    out = body[:start]
    for code, d in all_:
        inner = list(tags(d, 4)) if code == 39 else []
        if (43, b'box_happyjump\0') in inner:
            at = inner.index((43, b'box_happyjump\0'))
            end = next(i for i in range(at, len(inner)) if inner[i][0] == 1)
            begin = max([i for i in range(at) if inner[i][0] == 1], default=-1)
            jump = next(x for c, x in inner[begin + 1:end] if c == 26)
            depth, clear = jump[1:3], tag(28, jump[1:3])
            poses = (clear + tag(43, b'cursed_1\0') + tag(26, b'\6' + depth + id + b'\0') + tag(1, b'')
                     + clear + tag(43, b'happy_1\0') + tag(26, jump) + tag(1, b''))
            d = d[:2] + struct.pack('<H', struct.unpack_from('<H', d, 2)[0] + 2) + b''.join(tag(c, x) for c, x in inner[:-1]) + poses + tag(0, b'')
            # drawn from a clip of its own: for a pose that is a bare shape the client films every pose of the Smurf instead
            out += tag(2, bare + shape[2:]) + tag(39, id + b'\1\0' + tag(26, b'\6\1\0' + bare + b'\0') + tag(1, b'') + tag(0, b''))
        out += tag(code, d)
    return b'FWS' + living[3:4] + struct.pack('<I', len(out) + 8) + out


# Hackus and Vexy have no picture for the shop shelf, and their own art hangs too low there: their libraries once more, lifted and under the name of an icon.
ICONS = {f'{who}_Original_Icon_Package.swf': (f'{who}_Original_Package.swf', f'Avatar_{who}_Original'.encode(), up) for who, up in (('Hackus', -62), ('Vexy', -51))}


def icon(data, file):
    _, name, up = ICONS[file]
    body = zlib.decompress(data[8:]) if data[:3] == b'CWS' else data[8:]
    start, new = (5 + 4 * (body[0] >> 3) + 7) // 8 + 4, name + b'_Icon'
    all_ = list(tags(body, start))
    at = next(d.index(name + b'\0') for code, d in all_ if code == 76 and name + b'\0' in d)
    id = next(d[at - 2:at] for code, d in all_ if code == 76 and name + b'\0' in d)
    out = body[:start]
    for code, d in all_:
        if code == 76:
            d = d.replace(name + b'\0', new + b'\0')
        elif code == 82:                         # the class itself; its strings are stored with their length in front
            d = d.replace(bytes([len(name)]) + name, bytes([len(new)]) + new)
        elif code == 39 and d[:2] == id:
            d = d[:4] + b''.join(tag(c, moved(x, 0, up) if c == 26 and x[0] & 2 else x) for c, x in tags(d, 4))
        out += tag(code, d)
    return b'FWS' + data[3:4] + struct.pack('<I', len(out) + 8) + out
