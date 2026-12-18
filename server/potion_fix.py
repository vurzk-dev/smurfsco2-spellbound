"""The growth potion: its effect calls an action that was never shipped in this build of the client.
Excutor.instantMature(item, target) gets a new body here: every field with something on it is finished, if it is not bigger than the potion allows
(buff.arg0: '2x2' or '4x4').  Unlike label_fix the new body is longer, so the block of code around it grows.  Applied in memory only."""
import re, struct
from label_fix import U, s24

OLD = re.compile(rb'\x18(\xd0\x30\x60(?:' + U + rb')\x66(?:' + U + rb')\x60(?:' + U + rb')\x66(' + U + rb')\xd1\xd2\x4f(?:' + U + rb')\x03\x27\x48)', re.S)
FRAME = b'\x06\x06'                     # room on the stack, local variables
NAMES = {'SML': 'com.ubisoft.smurf2.game.model', 'FarmLand': 'com.ubisoft.smurf2.game.gridentity.farm', **dict.fromkeys(('I', 'mapBuildings', 'crop', 'metadata', 'size', 'typeVO', 'buff', 'arg0', 'finish', 'MATURE_CROP_ACTION'), '')}


def u30(n):
    out = bytearray()
    while n > 127:
        out.append(n & 127 | 128)
        n >>= 7
    return bytes(out + bytes([n]))


def names(abc):
    """{name: index} of the public names we need, from the constant pool"""
    o = 4

    def u():
        nonlocal o
        r = shift = 0
        while True:
            b = abc[o]
            o += 1
            r |= (b & 127) << shift
            shift += 7
            if b < 128:
                return r
    for _ in range(2):                  # whole numbers
        for _ in range(max(0, u() - 1)):
            u()
    n = max(0, u() - 1)
    o += 8 * n
    strings, spaces, found = [b''], [(0, 0)], {}
    for _ in range(max(0, u() - 1)):
        n = u()
        strings.append(abc[o:o + n])
        o += n
    for _ in range(max(0, u() - 1)):
        kind = abc[o]
        o += 1
        spaces.append((kind, u()))
    for _ in range(max(0, u() - 1)):
        for _ in range(u()):
            u()
    for i in range(1, u()):
        kind = abc[o]
        o += 1
        if kind in (7, 13):             # a plain name
            space, name = spaces[u()], strings[u()].decode('utf8', 'replace')
            if name in NAMES and space[0] == 0x16 and strings[space[1]].decode('utf8', 'replace') == NAMES[name]:
                found.setdefault(name, u30(i))
        elif kind == 29:
            u()
            for _ in range(u()):
                u()
        elif kind not in (17, 18):
            u()
            if kind in (9, 14):
                u()
    return found


def body(n):
    look = (b'\x09\xd3\x62\x04\x23\x82\x63\x05'                                            # b = the next building
            b'\x62\x05\x60' + n['FarmLand'] + b'\xb3', b'\x62\x05\x66' + n['crop'])        # b is FarmLand; b.crop
    size = b'\x62\x05\x66' + n['metadata'] + b'\x66' + n['size'] + b'\xd1\x66' + n['typeVO'] + b'\x66' + n['buff'] + b'\x66' + n['arg0']
    done = b'\x62\x05\x4f' + n['finish'] + b'\x00'
    rest = [len(done), len(done) + 4 + len(size), len(done) + 8 + len(size) + len(look[1])]
    loop = look[0] + b'\x12' + s24(rest[2]) + look[1] + b'\x12' + s24(rest[1]) + size + b'\x17' + s24(rest[0]) + done
    return (b'\xd0\x30\x60' + n['SML'] + b'\x66' + n['I'] + b'\x66' + n['mapBuildings'] + b'\x82\x63\x03\x24\x00\x73\x63\x04'
            + b'\x10' + s24(len(loop)) + loop + b'\x32\x03\x04\x11' + s24(-len(loop) - 7) + b'\x26\x48')


def patch(data):
    """data: a SWF that label_fix has unpacked already"""
    if data[:3] != b'FWS':
        return data, 0
    o = 8 + (5 + 4 * (data[8] >> 3) + 7) // 8 + 4
    while o < len(data):
        h, start = struct.unpack_from('<H', data, o)[0], o
        o, size = o + 2, h & 63
        if size == 63:
            size, o = struct.unpack_from('<I', data, o)[0], o + 4
        if h >> 6 == 82 and b'MATURE_CROP_ACTION' in data[o:o + size]:
            at = data.index(b'\0', o + 4) + 1               # the code follows the flags and the name of the block
            n = names(data[at:o + size])
            for m in OLD.finditer(data, at, o + size):
                if len(n) == len(NAMES) and m[2] == n['MATURE_CROP_ACTION']:
                    code = body(n)
                    new = data[o:m.start() - 4] + FRAME + data[m.start() - 2:m.start()] + u30(len(code)) + code + data[m.end():o + size]
                    out = data[:start] + struct.pack('<HI', 82 << 6 | 63, len(new)) + new + data[o + size:]
                    return out[:4] + struct.pack('<I', len(out)) + out[8:], 1
        o += size
    return data, 0
