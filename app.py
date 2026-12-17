#!/usr/bin/env python3
"""Local Flask + AMF3 server for Smurf & Co: Spellbound preservation."""

import json
import logging
import os
import re
import struct
import sys
import tempfile

from flask import Flask, Response, jsonify, request, send_file
import pyamf
from pyamf import remoting

from font_patch import load_patched_fonts_swf
from game_data import (
    L10N_STRINGS,
    MAP_SCHEMA_VERSION,
    T,
    build_new_player_from_template,
    ensure_player_schema,
    mk_game_profile,
    mk_metadata,
    mk_user_map,
    w3cdtf,
)

if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
    EXEC_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    EXEC_DIR = BASE_DIR

ROOTS = [
    os.path.join(BASE_DIR, 'Spellbound'),
    os.path.join(BASE_DIR, 'sspp'),
]

def _is_writable_base(path):
    """Return True if path exists and is writable (or can be created)."""
    if os.path.exists(path):
        return os.path.isdir(path) and os.access(path, os.W_OK)
    parent = os.path.dirname(os.path.abspath(path))
    return os.path.isdir(parent) and os.access(parent, os.W_OK)


def _resolve_data_dirs(exec_dir=EXEC_DIR, env=None):
    """Resolve portable data, saves, and log directories with writable fallbacks."""
    env = os.environ if env is None else env
    data_dir_env = env.get('SMURFS_DATA_DIR', '').strip()
    saves_dir_env = env.get('SMURFS_SAVES_DIR', '').strip()
    log_dir_env = env.get('SMURFS_LOG_DIR', '').strip()

    if data_dir_env:
        data_dir = os.path.abspath(os.path.expanduser(data_dir_env))
    else:
        candidates = [
            os.path.join(exec_dir, 'data'),
            os.path.join(os.path.expanduser('~'), '.local', 'share', 'smurfsco2-spellbound'),
            os.path.join(tempfile.gettempdir(), 'smurfsco2-spellbound'),
        ]
        data_dir = next((c for c in candidates if _is_writable_base(c)), candidates[-1])

    legacy_saves = os.path.join(exec_dir, 'saves')
    if saves_dir_env:
        saves_dir = os.path.abspath(os.path.expanduser(saves_dir_env))
    elif not data_dir_env and os.path.isdir(legacy_saves) and os.access(legacy_saves, os.W_OK):
        saves_dir = legacy_saves
    else:
        saves_dir = os.path.join(data_dir, 'saves')

    if log_dir_env:
        log_dir = os.path.abspath(os.path.expanduser(log_dir_env))
    else:
        log_dir = os.path.join(data_dir, 'logs')

    try:
        os.makedirs(saves_dir, exist_ok=True)
    except OSError:
        saves_dir = os.path.join(tempfile.gettempdir(), 'smurfsco2-spellbound', 'saves')
        os.makedirs(saves_dir, exist_ok=True)

    return data_dir, saves_dir, log_dir


DATA_DIR, SAVES_DIR, LOG_DIR = _resolve_data_dirs()
_LOG_TO_FILE = os.environ.get('SMURFS_LOG_TO_FILE', '1').strip().lower() not in ('0', 'false', 'no', 'off')
_LOG_HANDLERS = [logging.StreamHandler()]
LOG_FILE = None
if _LOG_TO_FILE:
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        LOG_FILE = os.path.join(LOG_DIR, 'logs.txt')
        _LOG_HANDLERS.insert(0, logging.FileHandler(LOG_FILE, mode='a', encoding='utf-8'))
    except OSError:
        LOG_FILE = None

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=_LOG_HANDLERS,
)
log = logging.getLogger('smurfs')

app = Flask(__name__)
_CURRENT_USER = {'uid': 'guest'}


def _get_mime(filename):
    ext = os.path.splitext(filename)[1].lower()
    mimes = {
        '.swf': 'application/x-shockwave-flash',
        '.swz': 'application/x-shockwave-flash',
        '.xml': 'text/xml',
        '.json': 'application/json',
        '.mp3': 'audio/mpeg',
        '.mo': 'application/octet-stream',
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.css': 'text/css',
        '.js': 'application/javascript',
    }
    return mimes.get(ext, 'application/octet-stream')


def build_mo(translations):
    """Compile a GNU gettext .mo binary catalog from a key->string dictionary."""
    keys = sorted(translations.keys())
    offsets = []
    ids = b''
    strs = b''
    for k in keys:
        kb = k.encode('utf-8')
        vb = translations[k].encode('utf-8')
        offsets.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b'\x00'
        strs += vb + b'\x00'
    keystart = 28
    valuestart = keystart + len(keys) * 8
    strstart = valuestart + len(keys) * 8
    id_base = strstart
    val_base = strstart + len(ids)
    header = struct.pack('<IIIIIII', 0x950412DE, 0, len(keys), keystart, valuestart, 0, 0)
    k_table = b''.join(struct.pack('<II', kl, id_base + ko) for ko, kl, _, _ in offsets)
    v_table = b''.join(struct.pack('<II', vl, val_base + vo) for _, _, vo, vl in offsets)
    return header + k_table + v_table + ids + strs


VALID_MO = build_mo(L10N_STRINGS)


def _serve_asset(filename):
    raw_name = str(filename or '').strip().lstrip('/').replace('\\', '/')
    if raw_name == 'null' or raw_name.endswith(('library/null', '/null')):
        return Response(b'', status=204)

    filename = raw_name.replace('http://127.0.0.1/', '').replace('https://127.0.0.1/', '')
    for token in ('null/', 'undefined/', 'NaN/', '/null', '/undefined', '/NaN'):
        filename = filename.replace(token, '')
    filename = filename.lstrip('/').replace('\\', '/').replace('//', '/')
    filename = re.sub(r'^(?:sspp|spellbound)/', '', filename, flags=re.IGNORECASE)
    filename = filename.replace('assets/assets/', 'assets/')

    if 'locale/' in filename and 'en_US' not in filename:
        filename = filename.replace('locale/', 'locale/en_US/')

    clean_filename = filename[7:] if filename.startswith('assets/') else filename
    path_mappings = []

    for root in ROOTS:
        path_mappings.append(os.path.join(root, filename))
        path_mappings.append(os.path.join(root, clean_filename))
        path_mappings.append(os.path.join(root, 'main', '45008', filename))

        if 'events/' in filename or (filename.endswith('.swf') and not filename.startswith(('locale/', 'library/'))):
            path_mappings.append(os.path.join(root, 'main', '45008', 'com', 'ubisoft', 'smurf2', 'ui', 'events', clean_filename))
            path_mappings.append(os.path.join(root, 'main', '45008', 'assets', 'locale', 'en_US', 'css', clean_filename))

        path_mappings.extend([
            os.path.join(root, 'static', filename),
            os.path.join(root, 'static', clean_filename),
            os.path.join(root, 'static', 'locale', 'en_US', clean_filename),
            os.path.join(root, 'static', 'library', clean_filename),
            os.path.join(root, 'static', 'image', clean_filename),
            os.path.join(root, 'static', 'faq', clean_filename),
            os.path.join(root, 'static', 'effect', clean_filename),
            os.path.join(root, 'static', 'sound', clean_filename),
            os.path.join(root, 'static', 'artclass', clean_filename),
            os.path.join(root, 'main', '45008', 'assets', filename),
            os.path.join(root, '_fb_', '49318', filename),
            os.path.join(root, '_extra_', '45008', filename),
        ])

        if filename.endswith('.swf'):
            path_mappings.append(os.path.join(root, 'main', '45008', filename[:-4] + '.swz'))
            path_mappings.append(os.path.join(root, '_extra_', '45008', filename[:-4] + '.swz'))
        elif filename.endswith('.swz'):
            path_mappings.append(os.path.join(root, 'main', '45008', filename[:-4] + '.swf'))
            path_mappings.append(os.path.join(root, '_extra_', '45008', filename[:-4] + '.swf'))

    for ruta in path_mappings:
        if ruta and os.path.isfile(ruta):
            if ruta.replace('\\', '/').endswith('css/fonts.swf'):
                res = Response(load_patched_fonts_swf(ruta), mimetype=_get_mime(filename))
                res.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
                return res
            res = send_file(ruta, mimetype=_get_mime(filename))
            if filename.endswith(('.swz', '.mp3', '.png', '.jpg', '.css', '.js')):
                res.headers['Cache-Control'] = 'public, max-age=31536000'
            else:
                res.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            return res

    if filename.endswith('.xml'):
        return Response('<?xml version="1.0" encoding="UTF-8"?><root></root>', mimetype='text/xml')
    if filename.endswith('.json'):
        return Response('{}', mimetype='application/json')
    if filename.endswith('.mo'):
        return Response(VALID_MO, mimetype='application/octet-stream')
    if filename == 'null' or filename.endswith(('library/null', '/null')):
        return Response(b'', status=204)

    log.warning('404: %s', filename)
    return Response('', status=404)


_AMF_CLASSES = {}


def _amf_class(fqcn):
    cls = _AMF_CLASSES.get(fqcn)
    if cls is None:
        short = fqcn.rsplit('.', 1)[-1]
        cls = type(short, (dict,), {})
        try:
            pyamf.register_class(cls, fqcn)
        except Exception:
            pass
        _AMF_CLASSES[fqcn] = cls
    return cls


_amf_class('flex.messaging.io.ArrayCollection')


def wrap_amf(obj):
    """Recursively convert dicts with _explicitType into registered pyamf classes."""
    if isinstance(obj, dict):
        et = obj.get('_explicitType')
        if et:
            inst = _amf_class(et)()
            for k, v in obj.items():
                if k != '_explicitType':
                    inst[k] = wrap_amf(v)
            return inst
        return {k: wrap_amf(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [wrap_amf(x) for x in obj]
    return obj


def _sanitize_uid(uid):
    """Restrict player IDs to safe filename characters."""
    cleaned = re.sub(r'[^A-Za-z0-9_-]', '', str(uid or '').strip())
    return cleaned or 'guest'


def save_player(uid, data):
    safe_uid = _sanitize_uid(uid)
    path = os.path.join(SAVES_DIR, f'{safe_uid}.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_player(uid):
    safe_uid = _sanitize_uid(uid)
    path = os.path.join(SAVES_DIR, f'{safe_uid}.json')
    if os.path.exists(path):
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
            if data.get('profile', {}).get('_explicitType') == 'Smurf.Vo.User.Profile':
                if ensure_player_schema(data):
                    save_player(safe_uid, data)
                return data
        except Exception:
            pass
    p = build_new_player_from_template(safe_uid, base_dir=BASE_DIR)
    save_player(safe_uid, p)
    return p


def _find_map_entity(user_map, entity_id):
    for bucket in ('houses', 'decorations', 'debrises', 'farmlands', 'workshops', 'mines', 'ponds'):
        group = user_map.get(bucket)
        if isinstance(group, dict) and entity_id in group:
            return bucket, group
    return None, None


_LEAGUES = []


_SHOP_COST_BY_TARGET = {
    'deco_dogwood': 100,
    'deco_oak': 50,
    'deco_pine': 50,
    'deco_blue_flowers': 30,
    'deco_flower_bed': 40,
    'deco_path': 10,
    'house_brainy': 250,
    'house_farmer': 250,
    'house_clumsy': 250,
}


def _adjust_blue(profile, delta):
    cur = profile.setdefault('currencies', {})
    cur['blue'] = max(0, int(cur.get('blue', 0)) + int(delta))


def handle(service, method, uid, params):
    """Dispatch an AMF3 service/method invocation for the active player."""
    safe_uid = _sanitize_uid(uid)
    if service == 'Panda.Basis.Service':
        return 'tok_' + safe_uid if method == 'refresh' else True
    if service == 'Smurf.Service.Game.User':
        if method == 'get':
            return load_player(safe_uid)['profile']
        if method == 'getUpdate':
            return []
        if method == 'getMeta':
            return mk_metadata()
        if method == 'chooseAvatar':
            p = load_player(safe_uid)
            av = T(
                'Smurf.Vo.User.Avatar',
                _id=safe_uid,
                metaId=params[0] if params else 'Avatar_Smurf_Original',
                type='Avatar',
                x=50,
                y=50,
            )
            p['profile']['avatar'] = av
            save_player(safe_uid, p)
            return av
        return True
    if service == 'Smurf.Service.Game.Map':
        if method == 'get':
            map_id = str(params[0]) if params else f'{safe_uid}_map'
            if map_id == f'{safe_uid}_map' or not map_id.endswith('_map'):
                return load_player(safe_uid)['map']
            target_uid = _sanitize_uid(map_id[:-4])
            return mk_user_map(target_uid)
        if method in ('unlockArea', 'uncurseArea', 'unlock') and params:
            p = load_player(safe_uid)
            area = p['map'].get('areas', {}).get(str(params[0]))
            if isinstance(area, dict):
                area['isCursed'] = False
                save_player(safe_uid, p)
            return True
        return True
    if service in ('Smurf.Service.Game.House', 'Smurf.Service.Game.Decoration'):
        p = load_player(safe_uid)
        m = p['map']
        eid = str(params[0]) if params else ''
        if method in ('buy', 'build', 'place') and len(params) >= 3:
            bucket = 'houses' if service.endswith('House') else 'decorations'
            vo_type = 'Smurf.Vo.User.Tile.House' if bucket == 'houses' else 'Smurf.Vo.User.Tile.Decoration'
            item_type = 'House' if bucket == 'houses' else 'Decoration'
            new_id = f'{item_type.lower()}_{len(m.get(bucket, {})) + 1}'
            entry = T(vo_type, _id=new_id, metaId=eid, type=item_type, x=int(params[1]), y=int(params[2]))
            if bucket == 'houses':
                entry.update(level=1, buildStatus=3, lastCollectDate=w3cdtf())
            m.setdefault(bucket, {})[new_id] = entry
            _adjust_blue(p['profile'], -_SHOP_COST_BY_TARGET.get(eid, 50))
            save_player(safe_uid, p)
            return entry
        bucket, group = _find_map_entity(m, eid)
        if group is not None:
            if method == 'move' and len(params) >= 3:
                group[eid]['x'] = int(params[1])
                group[eid]['y'] = int(params[2])
            elif method in ('flip', 'rotate'):
                group[eid]['isFlipped'] = not bool(group[eid].get('isFlipped', False))
            elif method in ('sell', 'stash'):
                removed = group.pop(eid, None)
                if method == 'sell' and isinstance(removed, dict):
                    _adjust_blue(p['profile'], _SHOP_COST_BY_TARGET.get(removed.get('metaId', ''), 50) // 2)
            elif method in ('collect', 'gather', 'complete') and bucket == 'houses':
                group[eid]['buildStatus'] = 3
                group[eid]['lastCollectDate'] = w3cdtf()
                _adjust_blue(p['profile'], 10 * int(group[eid].get('level', 1)))
            elif method == 'upgrade' and bucket == 'houses':
                group[eid]['level'] = int(group[eid].get('level', 1)) + 1
            save_player(safe_uid, p)
        return True
    if service == 'Smurf.Service.Game.Debris':
        if method in ('cut', 'cutDebris') and params:
            p = load_player(safe_uid)
            p['map'].get('debrises', {}).pop(str(params[0]), None)
            save_player(safe_uid, p)
        return True
    if service == 'Smurf.Service.Game.Dealer':
        if method in ('checkOut', 'complete'):
            p = load_player(safe_uid)
            cur = p['profile'].get('currencies', {})
            cur['blue'] = int(cur.get('blue', 0)) + 100
            cur['xp'] = int(cur.get('xp', 0)) + 25
            save_player(safe_uid, p)
        return T(
            'Smurf.Vo.User.Tile.Dealer',
            _id='dealer_1',
            metaId='dealer_1',
            x=53,
            y=53,
            cost={'blue': 50},
            reward={'blue': 150, 'xp': 25},
        )
    if service == 'Smurf.Service.Game.League':
        if method == 'create':
            name = str(params[0]).strip() if params and str(params[0]).strip() else f'{safe_uid} League'
            is_public = bool(params[1]) if len(params) > 1 else True
            league = T(
                'Smurf.Vo.User.League',
                _id=f'league_{len(_LEAGUES) + 1}',
                name=name,
                isPublic=is_public,
                leaderId=safe_uid,
                level=1,
                memberCount=1,
                members={safe_uid: T('Smurf.Vo.User.Neighbor', _id=safe_uid, type='self', name=safe_uid, level=1)},
            )
            _LEAGUES.append(league)
            p = load_player(safe_uid)
            p['profile']['currentLeagueId'] = league['_id']
            p['profile']['currentLeague'] = league
            save_player(safe_uid, p)
            return league
        if method in ('getLeaguesByScore', 'getLeaguesByMember'):
            return {'list': list(_LEAGUES), 'total': len(_LEAGUES), 'currentPage': 0}
        return True
    if service == 'Smurf.Service.Game.Neighbor':
        if method == 'get':
            nid = _sanitize_uid(params[0] if params else '999')
            nprof = mk_game_profile(nid)
            nprof['avatar'] = T('Smurf.Vo.User.Avatar', _id=nid, metaId='Avatar_Smurf_Original', type='Avatar', x=50, y=50)
            first_name = 'Papa Smurf' if nid == 'papa' else nid
            return {
                'profile': nprof,
                'info': {'firstName': first_name},
                'neighborActions': {},
            }
        return {}
    return True


@app.route('/common/gateway.php', methods=['POST', 'OPTIONS'])
@app.route('/null/common/gateway.php', methods=['POST', 'OPTIONS'])
@app.route('/undefined/common/gateway.php', methods=['POST', 'OPTIONS'])
def gateway():
    if request.method == 'OPTIONS':
        return Response(b'', status=200, headers={'Access-Control-Allow-Origin': '*'})
    try:
        envelope = remoting.decode(request.get_data())
    except Exception:
        return Response(b'', status=400)

    active_uid = request.cookies.get('smurfs_user') or _CURRENT_USER['uid']
    response = remoting.Envelope(amfVersion=pyamf.AMF3)
    for msg_name, msg in envelope:
        target = msg.target
        service, method = target.split('/', 1) if '/' in target else ('unknown', target)
        params = list(msg.body[1:]) if len(msg.body) > 1 else []
        try:
            result = handle(service, method, active_uid, params)
        except Exception as e:
            result = {'error': str(e)}
        response[msg_name] = remoting.Response(wrap_amf(result))
    return Response(remoting.encode(response).getvalue(), mimetype='application/x-amf')


@app.route('/common/getAmf.php')
@app.route('/null/common/getAmf.php')
@app.route('/undefined/common/getAmf.php')
def get_amf():
    payload = mk_metadata() if request.args.get('type') == 'Meta' else mk_user_map('proto')
    try:
        encoded_data = pyamf.encode(wrap_amf(payload), encoding=pyamf.AMF3).getvalue()
        return Response(encoded_data, mimetype='application/x-amf')
    except Exception:
        return Response(b'', status=500)


@app.route('/common/L10n/<path:path>')
def l10n(path):
    return Response(VALID_MO, mimetype='application/octet-stream')


@app.route('/assets/<path:filename>')
@app.route('/static/<path:filename>')
def static_files(filename):
    return _serve_asset(filename)


@app.route('/crossdomain.xml')
def crossdomain():
    return Response(
        '<?xml version="1.0"?><!DOCTYPE cross-domain-policy SYSTEM '
        '"http://www.adobe.com/xml/dtds/cross-domain-policy.dtd">'
        '<cross-domain-policy><allow-access-from domain="*" to-ports="*"/></cross-domain-policy>',
        mimetype='text/x-cross-domain-policy',
    )


@app.route('/')
def root():
    return send_file(os.path.join(BASE_DIR, 'login.html'))


@app.route('/favicon.ico')
def favicon():
    return Response(b'', status=204)


@app.route('/game')
def game():
    user = request.args.get('user', '').strip()
    res = app.make_response(send_file(os.path.join(BASE_DIR, 'index.html')))
    if user:
        safe_user = _sanitize_uid(user)
        _CURRENT_USER['uid'] = safe_user
        load_player(safe_user)
        res.set_cookie('smurfs_user', safe_user, samesite='Lax')
    return res


@app.after_request
def add_cors_headers(res):
    res.headers.setdefault('Access-Control-Allow-Origin', '*')
    res.headers.setdefault('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
    res.headers.setdefault('Access-Control-Allow-Headers', 'Content-Type')
    return res


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    user = _sanitize_uid(data.get('user', 'guest'))
    _CURRENT_USER['uid'] = user
    load_player(user)
    res = jsonify({'ok': True, 'user': user})
    res.set_cookie('smurfs_user', user, samesite='Lax')
    return res


@app.route('/<path:filename>', methods=['GET', 'POST', 'OPTIONS'])
def catchall(filename):
    if 'common/getAmf.php' in filename:
        return get_amf()
    if 'common/gateway.php' in filename:
        return gateway()
    if 'common/L10n' in filename:
        return l10n(filename)
    return _serve_asset(filename)


if __name__ == '__main__':
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', 80))
    app.run(host=host, port=port, debug=False, threaded=True)
