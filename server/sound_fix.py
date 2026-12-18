"""The sound button crashed the game. UpdateGameOptionAction sends the whole profile of the player to the server, and Ruffle (0.8.0)
does not keep track of objects it has written already, so it walks round a loop in the profile until the stack runs out.
The server needs nothing from it (the start page tells it about the sound), so the getter serverParam now gives an empty list:
SML.I.profile is skipped and newarray 1 becomes newarray 0.  Nothing moves.  Applied in memory only."""
import re, struct
import potion_fix
from label_fix import U

SEND = re.compile(rb'\xd0\x30(\x60(' + U + rb')\x66(' + U + rb')\x66(' + U + rb'))\x56\x01\x48', re.S)        # return [SML.I.profile]


def names(abc):
    keep, potion_fix.NAMES = potion_fix.NAMES, {'SML': 'com.ubisoft.smurf2.game.model', 'I': '', 'profile': ''}
    try:
        return potion_fix.names(abc)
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
        if h >> 6 == 82 and b'UPDATE_OPTIONS' in data[o:o + size]:
            n = names(data[data.index(b'\0', o + 4) + 1:o + size])
            for m in SEND.finditer(data, o, o + size):
                if (m[2], m[3], m[4]) == (n.get('SML'), n.get('I'), n.get('profile')):
                    out[m.start(1):m.end(1)] = b'\x02' * len(m[1])
                    out[m.end(1) + 1], done = 0, done + 1
        o += size
    return bytes(out), done
