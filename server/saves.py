"""The villages on this computer: one file each in the save folder. A deleted one is moved aside, never erased.
Every village has a few slots with older copies of itself (folder yedekler), filled when it is opened."""
import json, os, re, time
import game, world

LIMIT = 16                              # letters that fit under the portrait in the friend bar
SLOTS = 5                               # older copies kept of every village
GAP = 600                               # seconds between two copies, so that opening it again and again does not push out the old ones


class Saves:
    def __init__(self, folder):
        self.folder, self.games = folder, {}

    def path(self, id):
        if not re.fullmatch(r'[a-z0-9]{1,40}', id):
            raise ValueError('bad village id')
        return os.path.join(self.folder, id + '.json')

    def list(self):
        """Newest first. A file that cannot be read is listed as broken instead of hiding the others."""
        out = []
        for file in os.listdir(self.folder) if os.path.isdir(self.folder) else ():
            id, ext = os.path.splitext(file)
            if ext != '.json' or not re.fullmatch(r'[a-z0-9]{1,40}', id):
                continue
            out.append({'id': id, 'played': os.path.getmtime(self.path(id)), 'copies': len(self.slots(id)), **peek(self.path(id))})
        return sorted(out, key=lambda r: -r['played'])

    def get(self, id):
        if id not in self.games:
            if not os.path.isfile(self.path(id)):
                raise ValueError('no such village')
            if peek(self.path(id)).get('land') != world.SIZE:       # it is about to move to the bigger map
                self.keep(id, gap=0)
            self.games[id] = game.Game(self.path(id))
        return self.games[id]

    def new(self, name):
        name, id = clean(name), f'k{time.time_ns() // 1000000}'
        while os.path.exists(self.path(id)):
            id += '0'
        g = self.games[id] = game.Game(self.path(id))
        g.rename(name)
        return id

    def rename(self, id, name):
        self.get(id).rename(clean(name))

    def delete(self, id):
        self.put_aside(id)
        self.games.pop(id, None)

    def put_aside(self, id):
        path, aside = self.path(id), os.path.join(self.folder, 'silinenler')
        os.makedirs(aside, exist_ok=True)
        os.replace(path, os.path.join(aside, f'{id}-{time.time_ns() // 1000000}.json'))

    # --- older copies ---
    def slot(self, id, stamp):
        self.path(id)                           # checks the id
        return os.path.join(self.folder, 'yedekler', f'{id}-{int(stamp)}.json')

    def slots(self, id):
        """The times (ms) of the copies of a village, newest first."""
        folder = os.path.join(self.folder, 'yedekler')
        found = (re.fullmatch(re.escape(id) + r'-(\d+)\.json', f) for f in (os.listdir(folder) if os.path.isdir(folder) else ()))
        return sorted((int(m[1]) for m in found if m), reverse=True)

    def copies(self, id):
        return [{'stamp': s, 'played': s / 1000, **peek(self.slot(id, s))} for s in self.slots(id)]

    def keep(self, id, gap=GAP):
        """Copy the village as it is on the disk into a slot; the oldest copy makes room. A broken file never pushes out a good copy."""
        path, old = self.path(id), self.slots(id)
        if not os.path.isfile(path) or peek(path).get('broken'):
            return
        data, now = raw(path), time.time_ns() // 1000000
        if old and (now - old[0] < gap * 1000 or data == raw(self.slot(id, old[0]))):
            return
        os.makedirs(os.path.join(self.folder, 'yedekler'), exist_ok=True)
        write(self.slot(id, max(now, old[0] + 1) if old else now), data)
        for s in self.slots(id)[SLOTS:]:
            os.remove(self.slot(id, s))

    def restore(self, id, stamp):
        """Back to an older copy. What is there now goes into a slot itself, so this can be taken back too."""
        path = self.slot(id, stamp)
        if not os.path.isfile(path) or peek(path).get('broken'):
            raise ValueError('no such copy')
        data = raw(path)
        self.keep(id, gap=0)
        if os.path.isfile(self.path(id)) and peek(self.path(id)).get('broken'):
            self.put_aside(id)
        write(self.path(id), data)
        self.games.pop(id, None)


def raw(path):
    with open(path, 'rb') as f:
        return f.read()


def write(path, data):
    with open(path + '.tmp', 'wb') as f:
        f.write(data)
    os.replace(path + '.tmp', path)


def peek(path):
    """What the start page tells about a village."""
    try:
        d = json.loads(raw(path))
        p = d['profile']
        return dict(name=d.get('name', ''), level=p['level'], blue=p['currencies']['blue'], gems=p['ubiCredit'], houses=len(d['map']['houses']), land=d.get('land', 60))
    except (ValueError, KeyError, TypeError):
        return {'broken': True}


def clean(name):
    name = ' '.join(str(name).split())[:LIMIT].strip()
    if not name:
        raise ValueError('a village needs a name')
    return name
