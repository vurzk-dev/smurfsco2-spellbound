"""Shop cards showed the wrong pictures: a house where the tool box should be. A card (ArtIconLoader) asks for its picture and gets it
later; when the card is reused for another good before that, it asks again, but the game's Responder.kill() only works on loads that
have finished, so the old picture still arrives. Houses are big and come last, and drew over the small decorations.
The callback onSwfSuccess(resource, className) is told which picture it got: it now returns when that is not the one the card wants.
Its first bytes only set two locals to null, which nothing needs; the check takes their place and jumps to the method's returnvoid."""
import re, struct
import potion_fix
from label_fix import U

START = re.compile(rb'\xd0\x30\x20\x80.\xd7\x20\x80.\x63\x04\xd0\x4f' + U + rb'\x00\xd1\x60', re.S)      # v3 = null; v4 = null; removeAll(); v1 is Vector...
END = 191                       # the returnvoid of onSwfSuccess, from the start of its code


def name(abc):
    keep, potion_fix.NAMES = potion_fix.NAMES, {'artClassName': ''}
    try:
        return potion_fix.names(abc).get('artClassName')
    finally:
        potion_fix.NAMES = keep


def patch(data):
    """data: a SWF that label_fix has unpacked already"""
    if data[:3] != b'FWS':
        return data, 0
    out, done, o = bytearray(data), 0, 8 + (5 + 4 * (data[8] >> 3) + 7) // 8 + 4
    while o < len(data):
        h = struct.unpack_from('<H', data, o)[0]
        o, size = o + 2, h & 63
        if size == 63:
            size, o = struct.unpack_from('<I', data, o)[0], o + 4
        if h >> 6 == 82 and b'onSwfSuccess' in data[o:o + size] and b'ArtIconLoader' in data[o:o + size]:
            idx = name(data[data.index(b'\0', o + 4) + 1:o + size])
            for m in START.finditer(data, o, o + size):
                code = m.start()
                if idx and data[code + END] == 0x47:
                    check = b'\xd2\xd0\x66' + idx
                    new = b'\x02' * (9 - len(check) - 4) + check + b'\x14' + struct.pack('<i', END - 11)[:3]
                    if len(new) == 9:
                        out[code + 2:code + 11], done = new, done + 1
        o += size
    return bytes(out), done
