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

_amf_class("flex.messaging.io.ArrayCollection")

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
    neighbors_map = {
        str(uid): T("Smurf.Vo.User.Neighbor", _id=str(uid), type="self", name=str(uid), level=1),
        "papa": T("Smurf.Vo.User.Neighbor", _id="papa", type="npc", name="Papa", level=1),
    }
    return T("Smurf.Vo.User.Profile",
             _id=str(uid), name=str(uid), level=1, socialLevel=1, cookies=1,
             currencies=T("Smurf.Vo.User.Currencies",
                           _id="currencies", blue=5000, red=50, smurfiness=100, energy=50, xp=0, socialXp=0,
                           wood=500, stone=500, maxEnergy=50, energyTimer=0),
             ubiCredit=50, avatar=None,
             currentMapId=str(uid) + "_map", currentLeagueMapId="",
             currentLeagueId="", currentLeague=None, departureLeagueDate="", currentTutorialId="",
             serverDate=now, lastRechargeDate=now, nextEnergyCountdown=300,
             mistiming=0, zoomRate=1.0, isPlayingSound=True, isDisplayNews=False,
             avatarClothes={},
             treasureMaps={},
             neighbors=neighbors_map,
             neighborActions={},
             counter=T("Smurf.Vo.User.Counter",
                       lastLotteryId=0, totalPlayTime=0,
                       boughtProducts={}, premiumIncreases={}, plotUnlockTimes={},
                       potions={}, dailyNeighborGifts={}, crafts={}, craftLevel={},
                       finishedQuests={}, startedQuests={}, dailyGifts={}, hiringRequest={},
                       dailyReplayedAction=0, dailySocialXpGained=0,
                       leagueInviteRequest={}, finishedEvents={}, startedEvents={}),
             saleMasks={},
             stash={},
             unlock={},
             scrap=T("Smurf.Vo.User.Scrap", _id="scrap", messageCount=0),
             vipLevel=0, vipEndDate=None, vipAutoRenew=False, vipRenewFailed=False,
             isVipDailyBonusAvailable=False, isVipSpecialGoodsAvailable=False, vipSpecialGoodsId=None,
             lastDealDate=None, lastFreeStallPromoteDate=None, lastPromoDate=None, lastCustomOfferDate=None,
             customOfferId=None,
             collections={},
             collectables={},
             collectionProgress=0,
             badges={},
             shards={},
             isPapaUnlocked=False,
             invitedFriends={},
             settings={"_id": "settings", "musicVolume": 1.0, "soundVolume": 1.0})

def mk_user_map(uid):
    return T("Smurf.Vo.User.Map",
             _id=str(uid) + "_map", metaId="default_map", protoId="default_proto", name="Map",
             areas={"area_0": T("Smurf.Vo.User.Tile.Area", _id="area_0", metaId="area_default", x=0, y=0)},
             decorations={},
             houses={},
             npcs={},
             neighborGifts={},
             debrises={},
             farmlands={},
             workshops={},
             grounds={},
             mines={},
             ponds={},
             barns={},
             pets={},
             monsters={},
             leagueBuildings={},
             wonders={},
             camps={},
             dealers={},
             stalls={},
             weather=None, engagedSupply=0, supplyLimit=100,
             daytimeStartDate=w3cdtf())

def mk_metadata():
    return T("Smurf.Vo.Meta.Util.Universe",
        config=T("Smurf.Vo.Meta.Config", _id="config",
                 dayDuration=14400, nightDuration=14400, transitionDuration=4,
                 energyRechargeInterval=300, seasonId="default_season",
                 freeStallPromteTime=86400, supplyLimit=100),
        maps={
            "default_map": T("Smurf.Vo.Meta.Map",
                             _id="default_map", name="Default Map", rows=30, cols=30, teleportX=15, teleportY=15,
                             normalGridEntity=T("Smurf.Vo.Meta.Util.GridEntity", _id="grid_normal", rows=1, cols=1, artClassName="Asset_Tile_Default"),
                             cursedGridEntity=T("Smurf.Vo.Meta.Util.GridEntity", _id="grid_cursed", rows=1, cols=1, artClassName="Asset_Tile_Default"))
        },
        areas={
            "area_default": T("Smurf.Vo.Meta.Tile.Area", _id="area_default", rows=30, cols=30)
        },
        artClass=T("Smurf.Vo.Meta.ArtClass", lookup={
            "Asset_Tile_Default": "SandFloorTile_Package.swf",
            "Asset_Currency_Blue": "Smurfette_Package3.swf",
            "Avatar_Smurf_Original": "Smurfette_Package3.swf",
        }),
        soundClass=T("Smurf.Vo.Meta.SoundClass", lookup={}),
        currencies={
            "blue": T("Smurf.Vo.Meta.Currency", _id="blue", sortedArtClassNames=T("flex.messaging.io.ArrayCollection", source=[{"value": 1, "key": "Asset_Currency_Blue"}])),
            "red": T("Smurf.Vo.Meta.Currency", _id="red"),
            "energy": T("Smurf.Vo.Meta.Currency", _id="energy"),
            "wood": T("Smurf.Vo.Meta.Currency", _id="wood"),
            "stone": T("Smurf.Vo.Meta.Currency", _id="stone"),
            "smurfiness": T("Smurf.Vo.Meta.Currency", _id="smurfiness"),
            "xp": T("Smurf.Vo.Meta.Currency", _id="xp"),
            "socialXp": T("Smurf.Vo.Meta.Currency", _id="socialXp")
        },
        levelUps={"1": T("Smurf.Vo.Meta.LevelUp", _id="1", xpLimit=100, reward={"_id": "r1", "blue": 100})},
        socialLevelUps={"1": T("Smurf.Vo.Meta.SocialLevelUp", _id="1", xpLimit=100)},
        leagueLevelUps={"1": T("Smurf.Vo.Meta.League.LevelUp", _id="1", xpLimit=100)},
        leagueHonorLevelUps={"1": T("Smurf.Vo.Meta.League.HonorLevelUp", _id="1", honorLimit=100)},
        vips={"1": T("Smurf.Vo.Meta.Vip", _id="1", privileges={}, currencies={})},
        resources={
            "wood": T("Smurf.Vo.Meta.Resource", _id="wood", ubiCredit=1),
            "stone": T("Smurf.Vo.Meta.Resource", _id="stone", ubiCredit=1)
        },
        tutorials={},
        badges={},
        collections={},
        items={},
        buildings={},
        avatars={
            "Avatar_Smurf_Original": T("Smurf.Vo.Meta.Avatar", _id="Avatar_Smurf_Original", type="Avatar", artClassName="Avatar_Smurf_Original", isPremium=False, unlocked=True)
        },
        decorations={},
        houses={},
        workshops={},
        crops={},
        quests={},
        questChains={},
        shopGoods={},
        specialGoods={},
        featuredGoods={},
        shopTabs={},
        stashTabs={},
        shopKits={},
        events={},
        seasons={
            "default_season": T("Smurf.Vo.Meta.Season", _id="default_season", weatherOdds={}, categories={})
        },
        weathers={},
        debrises={},
        farmingWorkshops={},
        farmingRecipes={},
        craftingWorkshops={},
        craftingRecipes={},
        miningWorkshops={},
        miningRecipes={},
        fishingWorkshops={},
        fishingRecipes={},
        zones={},
        camps={},
        craftingRecipeLevels={},
        farmingWorkshopLevels={},
        speedUps={},
        cropSpeedUps={},
        gifts={},
        news={},
        grounds={},
        wallPosts={},
        products={},
        barns={},
        pets={},
        monsters={},
        neighborGifts={},
        fakeNeighbors={},
        packages={},
        customOffers={},
        neighborRewards={},
        fogs={},
        categories={},
        houseCollects={},
        wonders={},
        npcs={}
    )

def save_player(uid, data):
    path = os.path.join(SAVES_DIR, f"{uid}.json")
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_player(uid):
    path = os.path.join(SAVES_DIR, f"{uid}.json")
    if os.path.exists(path):
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
            if data.get("profile", {}).get("_explicitType") == "Smurf.Vo.User.Profile":
                if "cookies" not in data:
                    data["cookies"] = 1
                    save_player(uid, data)
                return data
        except Exception:
            pass
    p = {"cookies": 1, "profile": mk_game_profile(uid), "map": mk_user_map(uid)}
    save_player(uid, p)
    return p

def handle(service, method, uid, params):
    if service == "Panda.Basis.Service": return "tok_" + str(uid) if method == "refresh" else True
    if service == "Smurf.Service.Game.User":
        if method == "get": return load_player(uid)["profile"]
        if method == "getUpdate": return []
        if method == "getMeta": return mk_metadata()
        if method == "chooseAvatar":
            p = load_player(uid)
            av = T("Smurf.Vo.User.Avatar", _id=str(uid), metaId=params[0] if params else "Avatar_Smurf_Original", type="Avatar", x=15, y=15)
            p["profile"]["avatar"] = av
            save_player(uid, p)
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
    
    active_uid = request.cookies.get('smurfs_user') or _CURRENT_USER['uid']
    response = remoting.Envelope(amfVersion=pyamf.AMF3)
    for msg_name, msg in envelope:
        target = msg.target
        service, method = target.split('/', 1) if '/' in target else ('unknown', target)
        params = list(msg.body[1:]) if len(msg.body) > 1 else []
        try: result = handle(service, method, active_uid, params)
        except Exception as e: 
            result = {"error": str(e)}
        response[msg_name] = remoting.Response(wrap_amf(result))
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

@app.after_request
def add_cors_headers(res):
    res.headers.setdefault('Access-Control-Allow-Origin', '*')
    res.headers.setdefault('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
    res.headers.setdefault('Access-Control-Allow-Headers', 'Content-Type')
    return res

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    user = str(data.get('user', 'guest')).strip() or 'guest'
    _CURRENT_USER['uid'] = user
    load_player(user)
    res = jsonify({'ok': True, 'user': user})
    res.set_cookie('smurfs_user', user, samesite='Lax')
    return res

@app.route('/<path:filename>', methods=['GET', 'POST', 'OPTIONS'])
def catchall(filename):
    if 'common/getAmf.php' in filename: return get_amf()
    if 'common/gateway.php' in filename: return gateway()
    if 'common/L10n' in filename: return l10n(filename)
    return _serve_asset(filename)

if __name__ == '__main__':
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', 80))
    app.run(host=host, port=port, debug=False, threaded=True)