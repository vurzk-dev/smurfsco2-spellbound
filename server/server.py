"""Smurfs & Co: Spellbound - local revival server.  python server.py [port] [save folder]"""
import http.server, json, os, re, sys, threading, time, traceback, urllib.parse
import amf, art_mix, game, icon_fix, label_fix, portrait_fix, potion_fix, quests, saves, texts, sound_fix, turkish_font, world, zoom_fix

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.realpath(os.path.join(HERE, '..', 'extracted'))
BUILD = '45008'
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8123
PATCHED = {}  # client files adjusted in memory, kept after the first request
MIME = {'.swf': 'application/x-shockwave-flash', '.swz': 'application/x-shockwave-flash', '.png': 'image/png', '.jpg': 'image/jpeg',
        '.mp3': 'audio/mpeg', '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html; charset=utf-8', '.wasm': 'application/wasm'}
META = {}                               # encoded tables: with Papa Smurf as stone (True) or alive (False), and with these wishes
PAPA, LIVING_PAPA, STATUE = (game.META['artClass']['lookup'][k] for k in ('UI_NPC_PapaThink', 'Avatar_Smurf_PapaSmurf', 'NPC_Papa'))
SAVES = saves.Saves(sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', 'save'))
LOG = open(os.path.join(HERE, 'server.log'), 'a', encoding='utf8', buffering=1)
LOCK = threading.Lock()


def log(*a):
    s = time.strftime('%H:%M:%S ') + ' '.join(map(str, a))
    print(s, flush=True)
    LOG.write(s + '\n')


def service(village, target, args):
    name, method = target.rsplit('/', 1) if '/' in target else target.rsplit('.', 1)
    key = name.split('.')[-1] + '.' + method
    if name == 'Panda.Basis.Service':
        return args[0] if args else 'player'
    r = SAVES.get(village).call(name.split('.')[-1], method, args)
    if r is False:
        log('  UNHANDLED', key, json.dumps(args, default=str)[:300])
        return True
    return r


def menu(action, a):
    """What the start page asks for."""
    if action == 'new':
        return {'id': SAVES.new(a['name'])}
    if action == 'play':
        SAVES.keep(a['id'])
        SAVES.get(a['id']).profile['isPlayingSound'] = bool(a['sound'])
    elif action == 'rename':
        SAVES.rename(a['id'], a['name'])
    elif action == 'wonder':
        lang = texts.language(a['lang'])
        return SAVES.get(a['id']).next_stage(game.META, a['wonder'], texts.catalogue(game.BOOK.texts, lang), bool(a.get('pay')))
    elif action == 'copies':
        return SAVES.copies(a['id'])
    elif action == 'restore':
        SAVES.restore(a['id'], a['stamp'])
    elif action == 'delete':
        SAVES.delete(a['id'])
    else:
        raise ValueError('unknown request')
    return {}


def split(path):
    """Every village has its own address, /k/<id>/..., so two open tabs can never write into each other's village."""
    m = re.match(r'/k/([a-z0-9]+)(/.*)', path)
    return m.groups() if m else ('', path)


def today():
    """A new day brings other quests. The client asks for their words before it asks for the quests, so both look here first."""
    if game.refresh():
        META.clear()
        log("metadata: today's quests and events")


def metadata(village):
    """The tables as the client reads them, encoded again when a new day brings other quests."""
    with LOCK:
        today()
        g = SAVES.get(village)
        stone, wishes = g.stone('Papa'), g.wishes_of_today(game.META)
        if (stone, *wishes) not in META:
            tables = {k: quests.in_stone(game.META[k]) for k in ('quests', 'questChains')} if stone else {}
            tables.update(npcs={**game.META['npcs'], 'Papa': world.papa(game.META['npcs']['Papa'], stone)}, npcOrders=wishes)
            META[(stone, *wishes)] = amf.encode(amf.Obj(game.META.alias, **{**game.META, **tables}))
        return META[(stone, *wishes)]


def find(*parts):
    p = os.path.realpath(os.path.join(GAME, *parts))
    return p if p.startswith(GAME + os.sep) and os.path.isfile(p) else None


def picture(k):
    """The library a picture of the game is in."""
    with open(resolve('/static/library/' + sorted(world.ART[k], key=world.natural)[-1]), 'rb') as h:
        return h.read()


def client_file(path, f):
    if path in PATCHED:
        return PATCHED[path]
    with open(f, 'rb') as h:
        data = h.read()
    name = path.rsplit('/', 1)[-1]
    if path.endswith('/css/fonts.swf'):
        data = PATCHED[path] = turkish_font.patch(data)
    elif name == PAPA:
        data, n = portrait_fix.patch(data)
        PATCHED[path] = data
        log(f'portrait fix: {n} portrait(s) in {name}')
    elif name in art_mix.FILES:
        data = PATCHED[path] = art_mix.make(name, picture)
    elif name in portrait_fix.ICONS:
        data = PATCHED[path] = portrait_fix.icon(data, name)
    elif name == LIVING_PAPA:
        with open(os.path.join(os.path.dirname(f), STATUE), 'rb') as h:
            data = PATCHED[path] = portrait_fix.statue(data, h.read())
    elif name == 'Smurfs2.swf' or name.startswith('spark_'):
        data, n = label_fix.patch(data)
        if name == 'Smurfs2.swf':
            data, grown = potion_fix.patch(data)
            data, steps = zoom_fix.patch(data)
            data, quiet = sound_fix.patch(data)
            data, cards = icon_fix.patch(data)
            n += grown + steps + quiet + cards
        PATCHED[path] = data
        log(f'label fix: {n} place(s) in {name}')
    return data


def resolve(path):
    """URL path -> file on disk"""
    if path.startswith('/static/'):
        folder, _, name = path.rpartition('/')
        if name in art_mix.FILES:                # made in client_file(); anything that exists will do here
            return resolve(f"{folder}/{world.ART[art_mix.MADE[art_mix.FILES[name]][1]][0]}")
        if name in portrait_fix.ICONS:
            path = f'{folder}/{portrait_fix.ICONS[name][0]}'
        return find('Spellbound', path[1:]) or find('sspp', path[1:])
    if path.startswith('/cdn/'):
        rel = path[5:]
        if rel.endswith('.swz'):  # signed Adobe runtime libraries: use the plain SWF twins shipped beside the dev tools
            twin = find('Spellbound', '_extra_', BUILD, rel[:-4] + '.swf')
            if twin:
                return twin
        if rel.endswith('/css/fonts.swf'):  # the Turkish style sheet is the one that gives buttons the game's own lettering
            rel = 'assets/locale/tr_TR/css/fonts.swf'
        return find('Spellbound', 'main', BUILD, rel)
    web = os.path.realpath(os.path.join(HERE, 'web', path.lstrip('/') or 'index.html'))
    return web if web.startswith(os.path.join(HERE, 'web') + os.sep) and os.path.isfile(web) else None


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def send(self, body, mime='application/octet-stream', code=200):
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(body)

    def reply(self, data, code=200):
        self.send(json.dumps(data).encode(), 'application/json', code)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        (village, path), q = split(urllib.parse.unquote(u.path)), urllib.parse.parse_qs(u.query)
        if path == '/api/saves':
            with LOCK:
                return self.reply(SAVES.list())
        if path == '/common/getAmf.php':
            kind = q.get('type', [''])[0]
            log('GET', self.path)
            if kind == 'Meta':
                return self.send(metadata(village), 'application/x-amf')
            with LOCK:
                g = SAVES.get(village)
                land = amf.encode(world.proto_map(g.map['areas'], g.taken(0)))
            return self.send(land, 'application/x-amf')
        if path.startswith('/common/L10n'):
            log('GET', self.path)
            with LOCK:
                today()
                words = texts.mo(game.BOOK.texts, texts.language(path.split('/')[4]))
            return self.send(words)
        if path == '/crossdomain.xml':
            return self.send(b'<cross-domain-policy/>', 'text/xml')
        f = resolve(path)
        log('GET' if f else '404', path)
        if not f:
            return self.send(b'', 'text/plain', 404)
        self.send(client_file(path, f), MIME.get(os.path.splitext(f)[1].lower(), 'application/octet-stream'))

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if self.path == '/log':
            log('CLIENT', body.decode('utf8', 'replace')[:1500])
            return self.send(b'ok', 'text/plain')
        if self.path.startswith('/api/'):
            if self.headers.get('Content-Type') != 'application/json':     # other web sites cannot send this without asking first
                return self.reply({'error': 'json expected'}, 415)
            try:
                with LOCK:
                    return self.reply(menu(self.path[5:], json.loads(body)))
            except (ValueError, KeyError, TypeError, OSError) as e:
                log('MENU', self.path, repr(e))
                return self.reply({'error': str(e)}, 400)
        village, path = split(self.path)
        if not path.startswith('/common/gateway.php'):
            return self.send(b'', 'text/plain', 404)
        out = []
        with LOCK:
            for target, resp, args in amf.decode_request(body):
                log('AMF', target, json.dumps(args, default=str)[:1500])
                try:
                    out.append((resp, True, service(village, target, args or [])))
                except Exception as e:
                    log(traceback.format_exc())
                    out.append((resp, False, {'faultCode': 'Server', 'faultString': str(e), 'faultDetail': ''}))
        self.send(amf.encode_response(out), 'application/x-amf')


if __name__ == '__main__':
    http.server.ThreadingHTTPServer.allow_reuse_address = os.name != 'nt'      # on Windows it lets two servers share the port, and the older one answers
    try:
        server = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H)
    except OSError:
        raise SystemExit('Oyun zaten acik: bu pencereyi kapatabilirsiniz.')
    log(f'Smurfs & Co server: http://127.0.0.1:{PORT}/')
    server.serve_forever()
