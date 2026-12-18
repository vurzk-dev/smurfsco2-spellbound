"""Minimal AMF0 envelope + AMF3 codec (stdlib only), enough for Flash's NetConnection."""
import struct


class Obj(dict):
    """A dict that carries the remote class alias the Flash client has registered."""
    def __init__(self, alias='', **fields):
        super().__init__(fields)
        self.alias = alias


class Writer:
    def __init__(self):
        self.b = bytearray()

    def u29(self, n):
        n &= 0x1FFFFFFF
        if n < 0x80:
            self.b.append(n)
        elif n < 0x4000:
            self.b += bytes((n >> 7 | 0x80, n & 0x7F))
        elif n < 0x200000:
            self.b += bytes((n >> 14 | 0x80, n >> 7 & 0x7F | 0x80, n & 0x7F))
        else:
            self.b += bytes((n >> 22 | 0x80, n >> 15 & 0x7F | 0x80, n >> 8 & 0x7F | 0x80, n & 0xFF))

    def s(self, v):
        # Strings are always written inline; only non-empty ones would enter the
        # reference table, and we never emit references, so this stays valid.
        e = v.encode('utf8')
        self.u29(len(e) << 1 | 1)
        self.b += e

    def write(self, v):
        b = self.b
        if v is None:
            b.append(1)
        elif v is False:
            b.append(2)
        elif v is True:
            b.append(3)
        elif isinstance(v, int) and -0x10000000 <= v < 0x10000000:
            b.append(4)
            self.u29(v)
        elif isinstance(v, (int, float)):
            b.append(5)
            b += struct.pack('>d', v)
        elif isinstance(v, str):
            b.append(6)
            self.s(v)
        elif isinstance(v, (list, tuple)):
            b.append(9)
            self.u29(len(v) << 1 | 1)
            b.append(1)
            for x in v:
                self.write(x)
        elif isinstance(v, dict):
            b.append(10)
            b.append(0x0B)  # inline, dynamic, zero sealed members
            self.s(getattr(v, 'alias', ''))
            for k, x in v.items():
                if k != '':
                    self.s(str(k))
                    self.write(x)
            b.append(1)
        else:
            raise TypeError(type(v))
        return self


def encode(v):
    return bytes(Writer().write(v).b)


class Reader:
    def __init__(self, d):
        self.d, self.o = d, 0
        self.reset()

    def reset(self):
        self.strs, self.objs, self.traits = [], [], []

    def take(self, n):
        r = self.d[self.o:self.o + n]
        if len(r) != n:
            raise ValueError('truncated AMF')
        self.o += n
        return r

    def un(self, f):
        return struct.unpack('>' + f, self.take(struct.calcsize('>' + f)))[0]

    def u29(self):
        r = 0
        for i in range(4):
            c = self.take(1)[0]
            if i == 3:
                return r << 8 | c
            r = r << 7 | c & 0x7F
            if c < 0x80:
                return r

    def s3(self):
        n = self.u29()
        if not n & 1:
            return self.strs[n >> 1]
        v = self.take(n >> 1).decode('utf8', 'replace')
        if v:
            self.strs.append(v)
        return v

    def v3(self):
        t = self.take(1)[0]
        if t in (0, 1):
            return None
        if t in (2, 3):
            return t == 3
        if t == 4:
            n = self.u29()
            return n - 0x20000000 if n & 0x10000000 else n
        if t == 5:
            return self.un('d')
        if t == 6:
            return self.s3()
        n = self.u29()
        if not n & 1:
            return self.objs[n >> 1]
        if t in (7, 11, 12):
            v = self.take(n >> 1)
            self.objs.append(v)
            return v
        if t == 8:
            v = self.un('d')
            self.objs.append(v)
            return v
        if t == 9:
            v, named = [], {}
            self.objs.append(v)
            while (k := self.s3()):
                named[k] = self.v3()
            v.extend(self.v3() for _ in range(n >> 1))
            return named if named and not v else v
        if t == 10:
            if n & 3 == 1:
                tr = self.traits[n >> 2]
            else:
                name = self.s3()
                tr = (name, bool(n & 4), bool(n & 8), [self.s3() for _ in range(n >> 4)])
                self.traits.append(tr)
            name, ext, dyn, names = tr
            v = Obj(name)
            self.objs.append(v)
            if ext:
                if name in ('flex.messaging.io.ArrayCollection', 'flex.messaging.io.ObjectProxy'):
                    return self.v3()
                raise ValueError('externalizable ' + name)
            for k in names:
                v[k] = self.v3()
            if dyn:
                while (k := self.s3()):
                    v[k] = self.v3()
            return v
        raise ValueError('AMF3 marker %d' % t)

    def s0(self):
        return self.take(self.un('H')).decode('utf8', 'replace')

    def v0(self):
        t = self.take(1)[0]
        if t == 0:
            return self.un('d')
        if t == 1:
            return bool(self.take(1)[0])
        if t == 2:
            return self.s0()
        if t in (3, 8):
            if t == 8:
                self.un('I')
            r = {}
            while True:
                k = self.s0()
                if self.d[self.o] == 9:
                    self.o += 1
                    return r
                r[k] = self.v0()
        if t in (5, 6):
            return None
        if t == 10:
            return [self.v0() for _ in range(self.un('I'))]
        if t == 17:
            return self.v3()
        raise ValueError('AMF0 marker %d' % t)


def decode_request(d):
    """-> [(target, response, args)]"""
    r = Reader(d)
    r.un('H')
    for _ in range(r.un('H')):
        r.s0(); r.un('B'); r.un('I'); r.reset(); r.v0()
    out = []
    for _ in range(r.un('H')):
        target, resp = r.s0(), r.s0()
        r.un('I')
        r.reset()
        out.append((target, resp, r.v0()))
    return out


def encode_response(items):
    """items: [(response_uri, ok, value)]"""
    s = lambda v: struct.pack('>H', len(v)) + v.encode()
    b = bytearray(struct.pack('>HHH', 3, 0, len(items)))
    for uri, ok, v in items:
        body = b'\x11' + encode(v)
        b += s(uri + ('/onResult' if ok else '/onStatus')) + s('null') + struct.pack('>I', len(body)) + body
    return bytes(b)
