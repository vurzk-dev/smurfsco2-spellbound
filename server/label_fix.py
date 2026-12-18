"""Flex labels hang about one line too low in Ruffle: Flash stands a TextLine on its baseline, Ruffle (0.8.0) hangs it from its top.
TextBase.addTextLines() is the one place every finished line passes through, so there we move each line up by its ascent.
The new body is shorter than the old one and padded, so nothing else in the SWF moves.  Applied in memory only."""
import re, struct, zlib

U = rb'(?:[\x80-\xff]{0,3}[\x00-\x7f])'           # a variable length index
OLD = re.compile(rb'\xd0\x30\x20\x80' + U + rb'\xd7\xd0\x66(' + U + rb')\x66(' + U + rb')\x73\xd5\xd1\x24\x00\x14\x01\x00\x00\x47\xd1\x93\x73\xd6'
                 rb'\x10...\x09\xd0\x66' + U + rb'\xd2\x66(' + U + rb')\x80' + U + rb'\xd7\x5d(' + U + rb')\xd3\x24\x01\x4f\4\x02'
                 rb'\xd2\xc1\xd6\xd2\x24\x00\x18.\xff\xff\x47', re.S)
PLACE = re.compile(rb'\x62\x1a\x62\x19\x66(' + U + rb')\xa1')      # nextY - textLine.ascent   (Label)
SET_Y = re.compile(rb'\x62\x1b\x62\x1a\x61(' + U + rb')\x46?')     # textLine.y = nextY        (Label)


VIP = re.compile(rb'\xd0\x30\xd1\x24\x02\xb0\x12...\x26\x10...\x27\x48', re.S)      # VipIcon.getVisibility: return level >= 2

# PandaPage.initialization: both branches make a layout for the pages and set its gap to 0.  All pages were built at once, which
# took half a minute (and was cut off) on shelves with hundreds of goods; a virtual layout builds only the page that is looked at.
PAGES = re.compile(b''.join(rb'\xd0\x66(?P<c%d>U)\x5d(?P<l%d>U)\x4a(?P=l%d)\x00\x61(?P<y%d>U)\xd0\x66(?P=c%d)\x66(?P=y%d)\x60(?P=l%d)\x87\x24\x00\x61(?P<g%d>U)'
                            .replace(b'U', U) % ((n,) * 8) + (rb'\x10...' if n == 1 else b'') for n in (1, 2)), re.S)


# RedPayButton.price: shown only when it is > 0.  It would say dollars, but a wonder grows for things from the chest, so 127 is asked for.
DOLLARS = re.compile(rb'\xd0\x30\xd0\xd1\x68' + U + rb'\xd0\xd0\x66' + U + rb'\x24(\x00)\xaf[\x61\x68]' + U + rb'\x47', re.S)


# Bottom, the row of friends: it has one place for a computer-run neighbour and forgets the others.  Now all of them stand in the row like friends do.
FRIENDS = re.compile(rb'(\x62\x07\x66U\x60U\x66U)\x14...\x62\x07\x80U\x63\x05\x10...\x62\x04\x62\x07\x4fU\x01.{25,45}?(\xd3\x62\x05\x4fU\x01)\x10'.replace(b'U', U), re.S)

# VisitNeighborAction: the owner only came out to greet his guests if he was not run by the computer.  Here it is the other way round: convert_b -> not
GREETER = re.compile(rb'\x96\x2a\x12\x0c\x00\x00\x29\x60U\x66U\x66U(\x76)\x12\x17\x00\x00\x60U\x66U\x60U\x66U\x66U\x66U\x4fU\x01\xd0\x4fU\x00\x47'.replace(b'U', U), re.S)

def s24(n):
    return struct.pack('<i', n)[:3]


def patch(data):
    body = zlib.decompress(data[8:]) if data[:3] == b'CWS' else data[8:] if data[:3] == b'FWS' else None
    if body is None:
        return data, 0
    out, done, o = bytearray(body), 0, (5 + 4 * (body[0] >> 3) + 7) // 8 + 4
    while o < len(body):
        h = struct.unpack_from('<H', body, o)[0]
        o, size = o + 2, h & 63
        if size == 63:
            size, o = struct.unpack_from('<I', body, o)[0], o + 4
        if h >> 6 == 82:
            abc = body[o:o + size]
            n = abc.find(b'\x0bTime Left: ')          # the one English word left in the windows; the picture above it says the same
            if n > 0:
                out[o + n + 1:o + n + 12], done = b' ' * 11, done + 1
            for m in VIP.finditer(abc):          # there is no VIP club here: ask for level 127, so its empty window cannot be opened
                out[o + m.start() + 4], done = 127, done + 1
                again = re.compile(rb'\x5e(..)\x26\x68\1\x47', re.S).search(abc, m.start() - 140, m.start())      # shown once more after a tool is put away
                out[o + again.start() + 3] = 0x27
            for m in DOLLARS.finditer(abc):
                out[o + m.start(1)], done = 127, done + 1
            for m in FRIENDS.finditer(abc):
                out[o + m.start(1):o + m.end(1) + 1] = b'\x02' * len(m[1]) + b'\x10'
                out[o + m.start(2):o + m.end(2)], done = b'\x02' * len(m[2]), done + 1
            for m in GREETER.finditer(abc):
                out[o + m.start(1)], done = 0x96, done + 1
            for m in PAGES.finditer(abc):
                page, kind, layout, gap = m['c2'], m['l2'], m['y2'], m['g2']
                virtual = re.search(rb'\x66' + re.escape(layout) + rb'\x26\x61(' + U + rb')', abc, re.S)[1]        # PandaList turns it on by itself
                new = (b'\xd0\x66' + page + b'\x5d' + kind + b'\x4a' + kind + b'\x00\x61' + layout + b'\xd0\x66' + page + b'\x66' + layout
                       + b'\x2a\x27\x61' + gap + b'\x26\x61' + virtual)
                old = m.end() - m.start('c2') + 2
                assert len(new) <= old, (len(new), old)
                out[o + m.end() - old:o + m.end()], done = new + b'\x02' * (old - len(new)), done + 1
            asc, y = PLACE.search(abc), SET_Y.search(abc)
            for m in OLD.finditer(abc) if asc and y else ():
                lines, length, late, add = m.groups()
                head = b'\xd0\x30\xd0\x66' + lines + b'\x66' + length + b'\x73\xd6'
                loop = (b'\x09\xc3\x02\xd0\x66' + lines + b'\xd2\x66' + late + b'\xd7'
                        + b'\xd3\xd3\x66' + y[1] + b'\xd3\x66' + asc[1] + b'\xa1\x61' + y[1]
                        + b'\xd0\xd3\x24\x01\x4f' + add + b'\x02' + b'\xd2\x24\x00')
                new = head + b'\x10' + s24(len(loop) - 3) + loop + b'\x17' + s24(-len(loop) - 4) + b'\x47'
                assert len(new) <= len(m[0]), (len(new), len(m[0]))
                out[o + m.start():o + m.end()] = new + b'\x47' * (len(m[0]) - len(new))
                done += 1
        o += size
    return (b'FWS' + data[3:4] + struct.pack('<I', len(out) + 8) + bytes(out), done) if done else (data, 0)
