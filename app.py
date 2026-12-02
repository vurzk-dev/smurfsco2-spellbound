#!/usr/bin/env python3
import os
import sys
import json
import time
import logging
import struct

from flask import Flask, request, Response, send_file, jsonify
import pyamf
from pyamf import remoting

if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
    EXEC_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    EXEC_DIR = BASE_DIR

ROOTS = [
    os.path.join(BASE_DIR, 'Spellbound'),
    os.path.join(BASE_DIR, 'sspp')
]

SAVES_DIR = os.path.join(EXEC_DIR, 'saves')
LOG_DIR = os.path.join(EXEC_DIR, 'markut-logs')

os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(SAVES_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, 'logs.txt')

logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, mode='a', encoding='utf-8'),
        logging.StreamHandler()
    ]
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
        '.js': 'application/javascript'
    }
    return mimes.get(ext, 'application/octet-stream')

def get_valid_empty_mo():
    header = struct.pack('<IIIIIII', 0x950412de, 0, 1, 28, 32, 0, 0)
    orig_table = struct.pack('<II', 0, 36)
    trans_table = struct.pack('<II', 0, 36)
    data = b'\x00'
    return header + orig_table + trans_table + data

VALID_MO = get_valid_empty_mo()

def _serve_asset(filename):
    filename = filename.replace('http://127.0.0.1/', '')
    filename = filename.replace('https://127.0.0.1/', '')
    filename = filename.replace('null/', '').replace('undefined/', '').replace('NaN/', '')
    filename = filename.replace('/null', '').replace('/undefined', '').replace('/NaN', '')
    filename = filename.lstrip('/').replace('\\', '/').replace('//', '/')
    filename = filename.replace('assets/assets/', 'assets/')
    
    if 'locale/' in filename and 'en_US' not in filename:
        filename = filename.replace('locale/', 'locale/en_US/')

    clean_filename = filename[7:] if filename.startswith('assets/') else filename
    path_mappings = []
    
    for root in ROOTS:
        path_mappings.append(os.path.join(root, 'main', '45008', filename))
        
        if 'events/' in filename or filename.endswith('.swf') and not filename.startswith(('locale/', 'library/')):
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
            os.path.join(root, 'static', 'artclass', clean_filename)
        ])
        
        path_mappings.extend([
            os.path.join(root, 'main', '45008', 'assets', filename),
            os.path.join(root, '_fb_', '49318', filename),
            os.path.join(root, '_extra_', '45008', filename)
        ])

        if filename.endswith('.swf'):
            path_mappings.append(os.path.join(root, 'main', '45008', filename[:-4] + '.swz'))
            path_mappings.append(os.path.join(root, '_extra_', '45008', filename[:-4] + '.swz'))
        elif filename.endswith('.swz'):
            path_mappings.append(os.path.join(root, 'main', '45008', filename[:-4] + '.swf'))
            path_mappings.append(os.path.join(root, '_extra_', '45008', filename[:-4] + '.swf'))

    for ruta in path_mappings:
        if ruta and os.path.isfile(ruta):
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

    log.warning(f"404: {filename}")
    return Response(b'', status=404)

_AMF_CLASSES = {}
def _amf_class(fqcn):
    cls = _AMF_CLASSES.get(fqcn)
    if cls is None:
        short = fqcn.rsplit('.', 1)[-1]
        cls = type(short, (dict,), {})
        try: 
            pyamf.register_class(cls, fqcn)
        except: 
            pass
        _AMF_CLASSES[fqcn] = cls
    return cls

_amf_class("mx.collections.ArrayCollection")

def wrap_amf(obj):
    if isinstance(obj, dict):
        et = obj.get("_explicitType")
        if et:
            inst = _amf_class(et)()
            for k, v in obj.items():
                if k == "_explicitType": continue
                inst[k] = wrap_amf(v)
            return inst
        return {k: wrap_amf(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [wrap_amf(x) for x in obj]
    return obj

def T(fqcn, **fields):
    d = {"_explicitType": fqcn}
    d.update(fields)
    return d

def w3cdtf(ts=None):
    if ts is None: ts = time.time()
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ts))

def mk_game_profile(uid):
    now = w3cdtf()
    neighbors_list = [
        T("com.ubisoft.smurf2.social.vo.NeighborVO", _id=str(uid), type="self", name=str(uid)),
        T("com.ubisoft.smurf2.social.vo.NeighborVO", _id="papa", type="npc", name="Papa")
    ]
    dummy_avatar = T("com.ubisoft.smurf2.game.vo.character.UserAvatarVO", _id=str(uid), metaId="Avatar_Smurf_Original", type="Avatar", x=15, y=15)
    
    return T("com.ubisoft.smurf2.game.vo.GameProfileVO",
             _id=str(uid), name=str(uid), level=1, socialLevel=1,
             currencies=T("com.ubisoft.smurf2.game.vo.CurrenciesVO", 
                           _id="currencies", blue=5000, red=50, smurfiness=100, energy=50, xp=0, socialXp=0,
                           wood=500, stone=500, maxEnergy=50, energyTimer=0),
             ubiCredit=50, avatar=dummy_avatar,
             currentMapId=str(uid) + "_map", currentLeagueMapId="",
             currentLeagueId="", currentLeague=None, departureLeagueDate="", currentTutorialId="",
             serverDate=now, lastRechargeDate=now, nextEnergyCountdown=300,
             mistiming=0, zoomRate=1.0, isPlayingSound=True, isDisplayNews=False,
             avatarClothes=T("mx.collections.ArrayCollection", source=[]),
             treasureMaps=T("mx.collections.ArrayCollection", source=[]),
             neighbors=T("mx.collections.ArrayCollection", source=neighbors_list),
             neighborActions=T("mx.collections.ArrayCollection", source=[]),
             counter=T("com.ubisoft.smurf2.game.vo.UserCounterVO", lastLotteryId=0, totalPlayTime=0),
             saleMasks=T("mx.collections.ArrayCollection", source=[]), 
             stash=T("mx.collections.ArrayCollection", source=[]), 
             unlock=T("mx.collections.ArrayCollection", source=[]), 
             scrap=T("com.ubisoft.smurf2.game.vo.ScrapVO", _id="scrap", messageCount=0),
             vipLevel=0, vipEndDate=None, vipAutoRenew=False, vipRenewFailed=False,
             isVipDailyBonusAvailable=False, isVipSpecialGoodsAvailable=False, vipSpecialGoodsId=None,
             lastDealDate=None, lastFreeStallPromoteDate=None, lastPromoDate=None, lastCustomOfferDate=None,
             customOfferId=None, 
             collections=T("mx.collections.ArrayCollection", source=[]),
             collectables=T("mx.collections.ArrayCollection", source=[]),
             collectionProgress=0, 
             badges=T("mx.collections.ArrayCollection", source=[]),
             shards=T("mx.collections.ArrayCollection", source=[]),
             isPapaUnlocked=False, 
             invitedFriends=T("mx.collections.ArrayCollection", source=[]),
             settings=T("com.ubisoft.smurf2.game.vo.SettingsVO", _id="settings", musicVolume=1.0, soundVolume=1.0))

def mk_user_map(uid):
    return T("com.ubisoft.smurf2.game.vo.UserMapVO",
             _id=str(uid) + "_map", metaId="default_map", protoId="default_proto", name="Map",
             width=30, height=30,
             areas=T("mx.collections.ArrayCollection", source=[]), 
             decorations=T("mx.collections.ArrayCollection", source=[]), 
             houses=T("mx.collections.ArrayCollection", source=[]), 
             npcs=T("mx.collections.ArrayCollection", source=[]), 
             neighborGifts=T("mx.collections.ArrayCollection", source=[]), 
             debrises=T("mx.collections.ArrayCollection", source=[]), 
             farmlands=T("mx.collections.ArrayCollection", source=[]), 
             workshops=T("mx.collections.ArrayCollection", source=[]), 
             grounds=T("mx.collections.ArrayCollection", source=[]), 
             mines=T("mx.collections.ArrayCollection", source=[]), 
             ponds=T("mx.collections.ArrayCollection", source=[]), 
             barns=T("mx.collections.ArrayCollection", source=[]), 
             pets=T("mx.collections.ArrayCollection", source=[]), 
             monsters=T("mx.collections.ArrayCollection", source=[]), 
             leagueBuildings=T("mx.collections.ArrayCollection", source=[]), 
             wonders=T("mx.collections.ArrayCollection", source=[]), 
             camps=T("mx.collections.ArrayCollection", source=[]), 
             dealers=T("mx.collections.ArrayCollection", source=[]), 
             stalls=T("mx.collections.ArrayCollection", source=[]), 
             weather=None, engagedSupply=0, supplyLimit=100, 
             daytimeStartDate=w3cdtf(), 
             tiles=T("mx.collections.ArrayCollection", source=[]))

def mk_metadata():
    return T("com.ubisoft.smurf2.game.vo.MetaDataVO",
        config=T("com.ubisoft.smurf2.game.vo.ConfigVO", _id="config", 
                 energyRechargeInterval=300, energyMax=50, blueRechargeInterval=60, redRechargeInterval=120,
                 maxFriends=50, maxNeighbors=50, energyCostPerAction=1, maxLevel=100),
        currencies={
            "blue": T("com.ubisoft.smurf2.game.vo.CurrencyVO", _id="blue", sortedArtClassNames=T("mx.collections.ArrayCollection", source=[T("com.ubisoft.smurf2.game.vo.ArtClassNameVO", value=1, key="Asset_Currency_Blue")])),
            "red": T("com.ubisoft.smurf2.game.vo.CurrencyVO", _id="red"),
            "energy": T("com.ubisoft.smurf2.game.vo.CurrencyVO", _id="energy"),
            "wood": T("com.ubisoft.smurf2.game.vo.CurrencyVO", _id="wood"),
            "stone": T("com.ubisoft.smurf2.game.vo.CurrencyVO", _id="stone"),
            "smurfiness": T("com.ubisoft.smurf2.game.vo.CurrencyVO", _id="smurfiness"),
            "xp": T("com.ubisoft.smurf2.game.vo.CurrencyVO", _id="xp"),
            "socialXp": T("com.ubisoft.smurf2.game.vo.CurrencyVO", _id="socialXp")
        },
        levelUps=T("mx.collections.ArrayCollection", source=[T("com.ubisoft.smurf2.game.vo.LevelUpVO", _id="1", xpLimit=100, reward=T("com.ubisoft.smurf2.game.vo.RewardVO", _id="r1", blue=100))]),
        socialLevelUps=T("mx.collections.ArrayCollection", source=[T("com.ubisoft.smurf2.game.vo.SocialLevelUpVO", _id="1", xpLimit=100)]),
        leagueLevelUps=T("mx.collections.ArrayCollection", source=[T("com.ubisoft.smurf2.game.vo.LeagueLevelUpVO", _id="1", xpLimit=100)]),
        leagueHonorLevelUps=T("mx.collections.ArrayCollection", source=[T("com.ubisoft.smurf2.game.vo.LeagueHonorLevelUpVO", _id="1", honorLimit=100)]),
        vips=T("mx.collections.ArrayCollection", source=[T("com.ubisoft.smurf2.game.vo.VipVO", _id="1", privileges=T("mx.collections.ArrayCollection", source=[]), currencies=T("mx.collections.ArrayCollection", source=[]))]),
        resources={
            "wood": T("com.ubisoft.smurf2.game.vo.ResourceVO", _id="wood", ubiCredit=1),
            "stone": T("com.ubisoft.smurf2.game.vo.ResourceVO", _id="stone", ubiCredit=1)
        },
        tutorials=T("mx.collections.ArrayCollection", source=[]),
        badges=T("mx.collections.ArrayCollection", source=[]),
        collections=T("mx.collections.ArrayCollection", source=[]),
        items=T("mx.collections.ArrayCollection", source=[]),
        buildings=T("mx.collections.ArrayCollection", source=[]),
        avatars=T("mx.collections.ArrayCollection", source=[]),
        decorations=T("mx.collections.ArrayCollection", source=[]),
        houses=T("mx.collections.ArrayCollection", source=[]),
        workshops=T("mx.collections.ArrayCollection", source=[]),
        crops=T("mx.collections.ArrayCollection", source=[]),
        quests=T("mx.collections.ArrayCollection", source=[]),
        achievements=T("mx.collections.ArrayCollection", source=[]),
        specialOffers=T("mx.collections.ArrayCollection", source=[]),
        shop=T("com.ubisoft.smurf2.game.vo.ShopVO", _id="shop", items=T("mx.collections.ArrayCollection", source=[]), categories=T("mx.collections.ArrayCollection", source=[])),
        stash=T("mx.collections.ArrayCollection", source=[]),
        weather=T("mx.collections.ArrayCollection", source=[]),
        leagues=T("mx.collections.ArrayCollection", source=[])
    )

def load_player(uid):
    path = os.path.join(SAVES_DIR, f"{uid}.json")
    if os.path.exists(path):
        try:
            with open(path) as f: return json.load(f)
        except: pass
    p = {"profile": mk_game_profile(uid), "map": mk_user_map(uid)}
    with open(path, 'w') as f: json.dump(p, f)
    return p

def handle(service, method, uid, params):
    if service == "Panda.Basis.Service": return "tok_" + str(uid) if method == "refresh" else True
    if service == "Smurf.Service.Game.User":
        if method == "get": return load_player(uid)["profile"]
        if method == "getUpdate": return []
        if method == "getMeta": return mk_metadata()
        if method == "chooseAvatar":
            p = load_player(uid)
            av = T("com.ubisoft.smurf2.game.vo.character.UserAvatarVO", _id=str(uid), metaId=params[0] if params else "Avatar_Smurf_Original", type="Avatar", x=15, y=15)
            p["profile"]["avatar"] = av
            return av
        return True
    if service == "Smurf.Service.Game.Map":
        if method == "get": return load_player(uid)["map"]
        return True
    if service == "Smurf.Service.Game.League":
        if method in ("getLeaguesByScore", "getLeaguesByMember"): return {"list": [], "total": 0, "currentPage": 0}
        return True
    if service == "Smurf.Service.Game.Neighbor":
        if method == "get":
            return {"profile": mk_game_profile(params[0] if params else "999"), "info": {"firstName": "Vecino"}, "neighborActions": {}}
        return {}
    return True

@app.route('/common/gateway.php', methods=['POST', 'OPTIONS'])
@app.route('/null/common/gateway.php', methods=['POST', 'OPTIONS'])
@app.route('/undefined/common/gateway.php', methods=['POST', 'OPTIONS'])
def gateway():
    if request.method == 'OPTIONS': return Response(b'', status=200, headers={'Access-Control-Allow-Origin': '*'})
    try: envelope = remoting.decode(request.get_data())
    except Exception as e:
        return Response(b'', status=400)
    
    response = remoting.Envelope(amfVersion=pyamf.AMF3)
    for msg in envelope:
        target = msg.target
        service, method = target.split('/', 1) if '/' in target else ('unknown', target)
        params = list(msg.body[1:]) if len(msg.body) > 1 else []
        try: result = handle(service, method, _CURRENT_USER['uid'], params)
        except Exception as e: 
            result = {"error": str(e)}
        response[msg.name] = remoting.Response((wrap_amf(result),))
    return Response(remoting.encode(response).getvalue(), mimetype='application/x-amf')

@app.route('/common/getAmf.php')
@app.route('/null/common/getAmf.php')
@app.route('/undefined/common/getAmf.php')
def get_amf():
    if request.args.get('type') == 'Meta':
        payload = mk_metadata()
    else:
        payload = mk_user_map("proto")
    
    try:
        encoded_data = pyamf.encode(wrap_amf(payload), encoding=pyamf.AMF3).getvalue()
        return Response(encoded_data, mimetype='application/x-amf')
    except Exception as e:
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
    return Response('<?xml version="1.0"?><!DOCTYPE cross-domain-policy SYSTEM "http://www.adobe.com/xml/dtds/cross-domain-policy.dtd"><cross-domain-policy><allow-access-from domain="*" to-ports="*"/></cross-domain-policy>', mimetype='text/x-cross-domain-policy')

@app.route('/')
def root(): return send_file(os.path.join(BASE_DIR, 'login.html'))

@app.route('/game')
def game(): return send_file(os.path.join(BASE_DIR, 'index.html'))

@app.route('/api/login', methods=['POST'])
def login():
    user = request.json.get('user', 'guest')
    _CURRENT_USER['uid'] = user
    return jsonify({'ok': True})

@app.route('/<path:filename>', methods=['GET', 'POST', 'OPTIONS'])
def catchall(filename):
    if 'common/getAmf.php' in filename: return get_amf()
    if 'common/gateway.php' in filename: return gateway()
    if 'common/L10n' in filename: return l10n(filename)
    return _serve_asset(filename)

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=80, debug=False, threaded=True)