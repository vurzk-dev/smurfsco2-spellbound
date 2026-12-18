"""The village could only be seen at its full size or at three quarters of it. Now half the size is a step, too.
Nothing above the full size: the client then draws its pictures cut off at their old width and height (tried with 1.5).
SmurfSettings sets MIN_ZOOM_LEVEL = 0.75, MAX_ZOOM_LEVEL = 1 and ZOOM_STEP = 0.25; only the first value is replaced, nothing moves.  Applied in memory only."""
import re, struct
from label_fix import U

LEVELS = re.compile(rb'\x2f(.)\x68U\x5eU\x24\x01\x68U\x5eU\x2f(.)\x68'.replace(b'U', U), re.S)       # pushdouble min, pushbyte max, pushdouble step
LEAST = .5


def numbers(abc):
    """Where each fractional number stands in the constant pool: {value: index}"""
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
    return {v: i for i, v in enumerate(struct.unpack_from(f'<{n}d', abc, o), 1)}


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
        if h >> 6 == 82 and b'MIN_ZOOM_LEVEL' in data[o:o + size]:
            at = numbers(data[data.index(b'\0', o + 4) + 1:o + size])       # the code follows the flags and the name of the block
            for m in LEVELS.finditer(data, o, o + size):
                if (m[1][0], m[2][0]) == (at.get(.75), at.get(.25)) and at.get(LEAST, 999) < 128:
                    out[m.start(1)], done = at[LEAST], done + 1
        o += size
    return bytes(out), done
