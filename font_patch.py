"""In-memory OpenType vertical metrics patcher for Ruffle fonts.swf alignment."""

import functools
import struct
import zlib


def _otf_checksum(data):
    pad = (-len(data)) % 4
    padded = data + b'\x00' * pad
    total = 0
    for i in range(0, len(padded), 4):
        total = (total + struct.unpack('>I', padded[i:i + 4])[0]) & 0xFFFFFFFF
    return total


def patch_otto_metrics(otf, ascender=620, descender=-180, line_gap=0, win_ascent=982, win_descent=192):
    """Adjust hhea/OS2 typographic ascender while preserving usWinAscent to avoid clipping."""
    if not otf.startswith(b'OTTO'):
        return otf
    buf = bytearray(otf)
    num_tables = struct.unpack('>H', buf[4:6])[0]
    head_off = None
    for i in range(num_tables):
        rec_off = 12 + i * 16
        tag = buf[rec_off:rec_off + 4]
        toff, tlen = struct.unpack('>II', buf[rec_off + 8:rec_off + 16])
        if tag == b'hhea' and toff + 10 <= len(buf):
            struct.pack_into('>hhh', buf, toff + 4, ascender, descender, line_gap)
            struct.pack_into('>I', buf, rec_off + 4, _otf_checksum(bytes(buf[toff:toff + tlen])))
        elif tag == b'OS/2' and toff + 78 <= len(buf):
            struct.pack_into('>hhhHH', buf, toff + 68, ascender, descender, line_gap, win_ascent, win_descent)
            struct.pack_into('>I', buf, rec_off + 4, _otf_checksum(bytes(buf[toff:toff + tlen])))
        elif tag == b'head' and toff + 44 <= len(buf):
            head_off = (rec_off, toff, tlen)
    if head_off:
        rec_off, toff, tlen = head_off
        struct.pack_into('>I', buf, toff + 8, 0)
        struct.pack_into('>I', buf, rec_off + 4, _otf_checksum(bytes(buf[toff:toff + tlen])))
        whole = _otf_checksum(bytes(buf))
        struct.pack_into('>I', buf, toff + 8, (0xB1B0AFBA - whole) & 0xFFFFFFFF)
    return bytes(buf)


def patch_fonts_swf(raw_swf, ascender=620, descender=-180, line_gap=0):
    """Patch all DefineFont4 OTTO blobs inside a CWS/FWS fonts.swf in memory."""
    sig = raw_swf[:3]
    if sig == b'CWS':
        body = zlib.decompress(raw_swf[8:])
    elif sig == b'FWS':
        body = raw_swf[8:]
    else:
        return raw_swf

    out = bytearray(body)
    pos = 0
    while True:
        idx = out.find(b'OTTO', pos)
        if idx == -1:
            break
        num_tables = struct.unpack('>H', out[idx + 4:idx + 6])[0]
        end = idx + 12 + num_tables * 16
        for i in range(num_tables):
            rec = idx + 12 + i * 16
            toff, tlen = struct.unpack('>II', out[rec + 8:rec + 16])
            end = max(end, idx + toff + tlen)
        if end <= len(out):
            out[idx:end] = patch_otto_metrics(bytes(out[idx:end]), ascender=ascender, descender=descender, line_gap=line_gap)
        pos = end

    header = raw_swf[:8]
    if sig == b'CWS':
        return header + zlib.compress(bytes(out))
    return header + bytes(out)


@functools.lru_cache(maxsize=8)
def load_patched_fonts_swf(path, ascender=620, descender=-180, line_gap=0):
    with open(path, 'rb') as f:
        return patch_fonts_swf(f.read(), ascender=ascender, descender=descender, line_gap=line_gap)
