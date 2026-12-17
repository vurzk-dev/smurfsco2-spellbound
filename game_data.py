"""Game world metadata, localization strings, and initial player/map builders."""

import copy
import json
import os
import time

from l10n_data import L10N_STRINGS  # noqa: F401

MAP_ROWS = 100
MAP_COLS = 100
AREA_GRID_SIZE = 10
TELEPORT_X = 1200
TELEPORT_Y = 1200
MAP_SCHEMA_VERSION = 5


def T(fqcn, **fields):
    """Build an AMF3-typed dictionary payload."""
    d = {"_explicitType": fqcn}
    d.update(fields)
    return d


def w3cdtf(ts=None):
    """Format a UTC timestamp as W3CDTF."""
    if ts is None:
        ts = time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _grid_entity(eid, art_class, rows=1, cols=1):
    return T(
        "Smurf.Vo.Meta.Util.GridEntity",
        _id=eid,
        rows=rows,
        cols=cols,
        artClassName=art_class,
    )


def build_default_areas():
    """Build a 10x10 area grid with an unlocked 6x6 green center and cursed perimeter."""
    areas = {}
    for ax in range(AREA_GRID_SIZE):
        for ay in range(AREA_GRID_SIZE):
            aid = f"area_{ax}_{ay}"
            in_center = 2 <= ax <= 7 and 2 <= ay <= 7
            areas[aid] = T(
                "Smurf.Vo.User.Tile.Area",
                _id=aid,
                x=ax,
                y=ay,
                isCursed=not in_center,
                fogs={},
                unlockLevel=1,
                level=1,
            )
    return areas


def build_default_village_objects():
    """Build initial decorations, houses, debrises, and NPCs around tile (50, 50)."""
    decorations = {
        "deco_papa_square_1": T("Smurf.Vo.User.Tile.Decoration", _id="deco_papa_square_1", metaId="deco_papa_square", type="Decoration", x=48, y=48),
        "deco_tree_1": T("Smurf.Vo.User.Tile.Decoration", _id="deco_tree_1", metaId="deco_dogwood", type="Decoration", x=49, y=38),
        "deco_tree_2": T("Smurf.Vo.User.Tile.Decoration", _id="deco_tree_2", metaId="deco_dogwood", type="Decoration", x=61, y=50),
        "deco_oak_1": T("Smurf.Vo.User.Tile.Decoration", _id="deco_oak_1", metaId="deco_oak", type="Decoration", x=36, y=47),
        "deco_pine_1": T("Smurf.Vo.User.Tile.Decoration", _id="deco_pine_1", metaId="deco_pine", type="Decoration", x=56, y=55),
        "deco_fl_1": T("Smurf.Vo.User.Tile.Decoration", _id="deco_fl_1", metaId="deco_blue_flowers", type="Decoration", x=46, y=50),
        "deco_fl_2": T("Smurf.Vo.User.Tile.Decoration", _id="deco_fl_2", metaId="deco_flower_bed", type="Decoration", x=53, y=50),
        "deco_fl_3": T("Smurf.Vo.User.Tile.Decoration", _id="deco_fl_3", metaId="deco_blue_flowers", type="Decoration", x=50, y=46),
    }
    for idx, (px, py) in enumerate([(47, 49), (47, 50), (52, 49), (52, 50), (49, 52), (50, 52)]):
        pid = f"deco_path_{idx}"
        decorations[pid] = T("Smurf.Vo.User.Tile.Decoration", _id=pid, metaId="deco_path", type="Decoration", x=px, y=py)

    now = w3cdtf()
    houses = {
        "house_1": T("Smurf.Vo.User.Tile.House", _id="house_1", metaId="house_brainy", type="House", x=42, y=42, level=1, buildStatus=3, lastCollectDate=now),
        "house_2": T("Smurf.Vo.User.Tile.House", _id="house_2", metaId="house_farmer", type="House", x=57, y=42, level=1, buildStatus=3, lastCollectDate=now),
        "house_3": T("Smurf.Vo.User.Tile.House", _id="house_3", metaId="house_clumsy", type="House", x=41, y=55, level=1, buildStatus=3, lastCollectDate=now),
    }

    debrises = {
        "deb_1": T("Smurf.Vo.User.Tile.Debris", _id="deb_1", metaId="debris_bush1", type="Debris", x=28, y=38, step=0),
        "deb_2": T("Smurf.Vo.User.Tile.Debris", _id="deb_2", metaId="debris_bush2", type="Debris", x=68, y=46, step=0),
        "deb_3": T("Smurf.Vo.User.Tile.Debris", _id="deb_3", metaId="debris_rock1", type="Debris", x=30, y=56, step=0),
        "deb_4": T("Smurf.Vo.User.Tile.Debris", _id="deb_4", metaId="debris_rock2", type="Debris", x=66, y=58, step=0),
    }

    npcs = {
        "npc_papa": T("Smurf.Vo.User.Tile.Npc", _id="npc_papa", metaId="npc_papa", type="NPC", x=50, y=53),
        "npc_smurfette": T("Smurf.Vo.User.Tile.Npc", _id="npc_smurfette", metaId="npc_smurfette", type="NPC", x=46, y=55),
        "npc_farmer": T("Smurf.Vo.User.Tile.Npc", _id="npc_farmer", metaId="npc_farmer", type="NPC", x=57, y=47),
    }
    return decorations, houses, debrises, npcs


def mk_game_profile(uid):
    """Create initial GameProfileVO for a new player."""
    now = w3cdtf()
    neighbors_map = {
        str(uid): T("Smurf.Vo.User.Neighbor", _id=str(uid), type="self", name=str(uid), level=1),
        "papa": T("Smurf.Vo.User.Neighbor", _id="papa", type="npc", name="Papa Smurf", level=1),
    }
    return T(
        "Smurf.Vo.User.Profile",
        _id=str(uid),
        name=str(uid),
        level=1,
        socialLevel=1,
        cookies=1,
        currencies=T(
            "Smurf.Vo.User.Currencies",
            _id="currencies",
            blue=5000,
            red=50,
            smurfiness=100,
            energy=50,
            xp=0,
            socialXp=0,
            wood=500,
            stone=500,
            maxEnergy=50,
            energyTimer=0,
        ),
        ubiCredit=50,
        avatar=None,
        currentMapId=str(uid) + "_map",
        currentLeagueMapId="",
        currentLeagueId="",
        currentLeague=None,
        departureLeagueDate="",
        currentTutorialId="",
        serverDate=now,
        lastRechargeDate=now,
        nextEnergyCountdown=300,
        mistiming=0,
        zoomRate=1.0,
        isPlayingSound=True,
        isDisplayNews=False,
        avatarClothes={},
        treasureMaps={},
        neighbors=neighbors_map,
        neighborActions={},
        counter=T(
            "Smurf.Vo.User.Counter",
            lastLotteryId=0,
            totalPlayTime=0,
            boughtProducts={},
            premiumIncreases={},
            plotUnlockTimes={},
            potions={},
            dailyNeighborGifts={},
            crafts={},
            craftLevel={},
            finishedQuests={},
            startedQuests={},
            dailyGifts={},
            hiringRequest={},
            dailyReplayedAction=0,
            dailySocialXpGained=0,
            leagueInviteRequest={},
            finishedEvents={},
            startedEvents={},
        ),
        saleMasks={},
        stash={},
        unlock={},
        scrap=T("Smurf.Vo.User.Scrap", _id="scrap", messageCount=0),
        vipLevel=0,
        vipEndDate=None,
        vipAutoRenew=False,
        vipRenewFailed=False,
        isVipDailyBonusAvailable=False,
        isVipSpecialGoodsAvailable=False,
        vipSpecialGoodsId=None,
        lastDealDate=None,
        lastFreeStallPromoteDate=None,
        lastPromoDate=None,
        lastCustomOfferDate=None,
        customOfferId=None,
        collections={},
        collectables={},
        collectionProgress=0,
        badges={},
        shards={},
        isPapaUnlocked=False,
        invitedFriends={},
        settings={"_id": "settings", "musicVolume": 1.0, "soundVolume": 1.0},
    )


def mk_user_map(uid):
    """Create initial 100x100 village UserMapVO with houses, decorations, debris, and NPCs."""
    decorations, houses, debrises, npcs = build_default_village_objects()
    return T(
        "Smurf.Vo.User.Map",
        _id=str(uid) + "_map",
        metaId="default_map",
        protoId="default_proto",
        name="Map",
        areas=build_default_areas(),
        daytimeStartDate=w3cdtf(),
        weather=T("Smurf.Vo.User.Weather", metaId="sunny", endDate=w3cdtf(time.time() + 86400)),
        decorations=decorations,
        houses=houses,
        npcs=npcs,
        neighborGifts={},
        debrises=debrises,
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
        engagedSupply=0,
        supplyLimit=100,
        isReady=True,
    )


def ensure_player_schema(data):
    """Backfill/migrate older save files to the latest map and schema version."""
    changed = False
    if "cookies" not in data:
        data["cookies"] = 1
        changed = True
    m = data.get("map")
    if isinstance(m, dict):
        if not m.get("weather"):
            m["weather"] = T("Smurf.Vo.User.Weather", metaId="sunny", endDate=w3cdtf(time.time() + 86400))
            changed = True
        if not m.get("daytimeStartDate"):
            m["daytimeStartDate"] = w3cdtf()
            changed = True
        if data.get("schemaVersion", 0) < MAP_SCHEMA_VERSION or len(m.get("areas", {})) < AREA_GRID_SIZE * AREA_GRID_SIZE:
            decorations, houses, debrises, npcs = build_default_village_objects()
            m["areas"] = build_default_areas()
            m["decorations"] = decorations
            m["houses"] = houses
            m["debrises"] = debrises
            m["npcs"] = npcs
            data["schemaVersion"] = MAP_SCHEMA_VERSION
            changed = True
    return changed


def _hydrate_template(value, replacements):
    """Recursively replace string placeholders in a village template structure."""
    if isinstance(value, str):
        return replacements.get(value, value)
    if isinstance(value, list):
        return [_hydrate_template(item, replacements) for item in value]
    if isinstance(value, dict):
        return {
            replacements.get(k, k) if isinstance(k, str) else k: _hydrate_template(v, replacements)
            for k, v in value.items()
        }
    return value


def load_initial_village_template(base_dir=None):
    """Load the raw villages/initial.json template, or return None if unavailable."""
    root = base_dir or os.path.dirname(os.path.abspath(__file__))
    tpl_path = os.path.join(root, "villages", "initial.json")
    if not os.path.isfile(tpl_path):
        return None
    try:
        with open(tpl_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and "profile" in data and "map" in data:
            return data
    except (OSError, ValueError):
        return None
    return None


def build_new_player_from_template(uid, base_dir=None):
    """Instantiate a new player save from villages/initial.json with safe fallback."""
    now = w3cdtf()
    weather_end = w3cdtf(time.time() + 86400)
    template = load_initial_village_template(base_dir=base_dir)
    if template is not None:
        replacements = {
            "__UID__": str(uid),
            "__MAP_ID__": f"{uid}_map",
            "__NOW__": now,
            "__WEATHER_END__": weather_end,
        }
        return _hydrate_template(copy.deepcopy(template), replacements)
    return {
        "cookies": 1,
        "schemaVersion": MAP_SCHEMA_VERSION,
        "profile": mk_game_profile(uid),
        "map": mk_user_map(uid),
    }


def _make_house_meta(hid, art_class, npc_id, rows=3, cols=3):
    ge = _grid_entity(f"ge_{hid}", art_class, rows=rows, cols=cols)
    return T(
        "Smurf.Vo.Meta.Tile.House",
        _id=hid,
        type="House",
        npcId=npc_id,
        gridEntity=ge,
        collisionCode=1,
        levels={
            "1": T("Smurf.Vo.Meta.Util.House.Level", _id="1", gridEntity=ge, unlockLevel=1),
        },
    )


def _make_shop_good(gid, target_type, target_id, tab_id, blue_cost=50, order=1):
    return T(
        "Smurf.Vo.Meta.Item.ShopGoods",
        _id=gid,
        targetType=target_type,
        targetId=target_id,
        tabs={tab_id: order},
        cost={"blue": blue_cost},
        unlockLevel=1,
        isActive=True,
        isDisplay=True,
    )


def mk_metadata():
    """Build Universe metadata containing maps, artClass mappings, avatars, and village entities."""
    return T(
        "Smurf.Vo.Meta.Util.Universe",
        config=T(
            "Smurf.Vo.Meta.Config",
            _id="config",
            dayDuration=14400,
            nightDuration=14400,
            transitionDuration=4,
            energyRechargeInterval=300,
            seasonId="spring",
            freeStallPromteTime=86400,
            supplyLimit=100,
        ),
        maps={
            "default_map": T(
                "Smurf.Vo.Meta.Map",
                _id="default_map",
                name="Default Map",
                rows=MAP_ROWS,
                cols=MAP_COLS,
                teleportX=TELEPORT_X,
                teleportY=TELEPORT_Y,
                normalGridEntity=_grid_entity("grid_normal", "Grassland", rows=10, cols=10),
                cursedGridEntity=_grid_entity("grid_cursed", "Cursed", rows=10, cols=10),
            )
        },
        areas={"area_default": T("Smurf.Vo.Meta.Tile.Area", _id="area_default", rows=10, cols=10)},
        artClass=T(
            "Smurf.Vo.Meta.ArtClass",
            lookup={
                "GroundAssets_1_Normal": "GroundAssets_Package.swf",
                "GroundAssets_1_Cursed": "GroundAssets_Package.swf",
                "Grassland": "Ground_Package.swf",
                "Cursed": "Ground_Package.swf",
                "Asset_Currency_Blue": "Smurfette_Package3.swf",
                "Avatar_Smurf_Original": "Smurf_Original_Package3.swf",
                "Avatar_Smurf_Original_Icon": "Avatar_Smurf_Default_Icon_Package.swf",
                "Avatar_Sassette_Original": "Sassette_Original_Package3.swf",
                "Avatar_Sassette_Original_Icon": "Avatar_Sassette_Default_Icon_Package.swf",
                "Avatar_Hackus_Original": "Hackus_Original_Package.swf",
                "Avatar_Vexy_Original": "Vexy_Original_Package.swf",
                "Decoration_PapaSquare": "PapaSquare_Package.swf",
                "Decoration_DogwoodTree": "DogwoodTree_Package.swf",
                "Decoration_OakSapling": "OakSapling_Package.swf",
                "Decoration_PineSapling": "PineSapling_Package.swf",
                "Decoration_BlueFlowerPatch": "BlueFlowerPatch_Package.swf",
                "Decoration_FlowerBed": "FlowerBed_Package.swf",
                "Decoration_CobblestonePath": "CobblestonePath_Package.swf",
                "House_BrainyHouse_Lv1": "BrainyHouse_Lv1and2.swf",
                "House_FarmerHouse_Lv1": "FarmerHouse_Lv1andlv2.swf",
                "House_ClumsyHouse_Lv1": "ClumsyHouse_Lv1AndLv2.swf",
                "Bush01": "Bush01_Package.swf",
                "Bush02": "Bush02_Package.swf",
                "Rock01": "Rock01_Package.swf",
                "Rock02": "Rock02_Package.swf",
                "NPC_Papa": "Papa_Package2.swf",
                "NPC_Smurfette": "Smurfette_Package3.swf",
                "NPC_Farmer": "Farmer_Package3.swf",
            },
        ),
        soundClass=T("Smurf.Vo.Meta.SoundClass", lookup={}),
        currencies={
            "blue": T("Smurf.Vo.Meta.Currency", _id="blue", name="Blueberries"),
            "red": T("Smurf.Vo.Meta.Currency", _id="red", name="Smurfberries"),
            "smurfiness": T("Smurf.Vo.Meta.Currency", _id="smurfiness", name="Smurfiness"),
            "energy": T("Smurf.Vo.Meta.Currency", _id="energy", name="Energy"),
            "xp": T("Smurf.Vo.Meta.Currency", _id="xp", name="XP"),
        },
        levelUps={
            str(i): T(
                "Smurf.Vo.Meta.LevelUp",
                _id=str(i),
                xpLimit=i * 100,
                energyLimit=50 + i * 5,
                initialEnergyLimit=50,
                plowlandLimit=10 + i * 2,
            )
            for i in range(1, 51)
        },
        socialLevelUps={
            str(i): T("Smurf.Vo.Meta.SocialLevelUp", _id=str(i), xpLimit=i * 100)
            for i in range(1, 31)
        },
        vipLevels={},
        items={},
        buildings={},
        avatars={
            "Avatar_Smurf_Original": T(
                "Smurf.Vo.Meta.Avatar",
                _id="Avatar_Smurf_Original",
                type="Avatar",
                icon="Avatar_Smurf_Original_Icon",
                gridEntity=_grid_entity("ge_smurf", "Avatar_Smurf_Original"),
                isPremium=False,
                unlocked=True,
            ),
            "Avatar_Sassette_Original": T(
                "Smurf.Vo.Meta.Avatar",
                _id="Avatar_Sassette_Original",
                type="Avatar",
                icon="Avatar_Sassette_Original_Icon",
                gridEntity=_grid_entity("ge_sassette", "Avatar_Sassette_Original"),
                isPremium=False,
                unlocked=True,
            ),
            "Avatar_Hackus_Original": T(
                "Smurf.Vo.Meta.Avatar",
                _id="Avatar_Hackus_Original",
                type="Avatar",
                icon="Avatar_Hackus_Original",
                gridEntity=_grid_entity("ge_hackus", "Avatar_Hackus_Original"),
                isPremium=False,
                unlocked=True,
            ),
            "Avatar_Vexy_Original": T(
                "Smurf.Vo.Meta.Avatar",
                _id="Avatar_Vexy_Original",
                type="Avatar",
                icon="Avatar_Vexy_Original",
                gridEntity=_grid_entity("ge_vexy", "Avatar_Vexy_Original"),
                isPremium=False,
                unlocked=True,
            ),
        },
        decorations={
            "deco_papa_square": T("Smurf.Vo.Meta.Tile.Decoration", _id="deco_papa_square", type="Decoration", gridEntity=_grid_entity("ge_ps", "Decoration_PapaSquare", 4, 4), collisionCode=0),
            "deco_dogwood": T("Smurf.Vo.Meta.Tile.Decoration", _id="deco_dogwood", type="Decoration", gridEntity=_grid_entity("ge_dw", "Decoration_DogwoodTree", 2, 2), collisionCode=1),
            "deco_oak": T("Smurf.Vo.Meta.Tile.Decoration", _id="deco_oak", type="Decoration", gridEntity=_grid_entity("ge_oak", "Decoration_OakSapling", 1, 1), collisionCode=1),
            "deco_pine": T("Smurf.Vo.Meta.Tile.Decoration", _id="deco_pine", type="Decoration", gridEntity=_grid_entity("ge_pine", "Decoration_PineSapling", 1, 1), collisionCode=1),
            "deco_blue_flowers": T("Smurf.Vo.Meta.Tile.Decoration", _id="deco_blue_flowers", type="Decoration", gridEntity=_grid_entity("ge_bf", "Decoration_BlueFlowerPatch", 1, 1), collisionCode=0),
            "deco_flower_bed": T("Smurf.Vo.Meta.Tile.Decoration", _id="deco_flower_bed", type="Decoration", gridEntity=_grid_entity("ge_fb", "Decoration_FlowerBed", 1, 1), collisionCode=0),
            "deco_path": T("Smurf.Vo.Meta.Tile.Decoration", _id="deco_path", type="Decoration", gridEntity=_grid_entity("ge_path", "Decoration_CobblestonePath", 1, 1), collisionCode=0),
        },
        houses={
            "house_brainy": _make_house_meta("house_brainy", "House_BrainyHouse_Lv1", "npc_papa"),
            "house_farmer": _make_house_meta("house_farmer", "House_FarmerHouse_Lv1", "npc_farmer"),
            "house_clumsy": _make_house_meta("house_clumsy", "House_ClumsyHouse_Lv1", "npc_smurfette"),
        },
        farmlands={},
        workshops={},
        crops={},
        recipes={},
        grounds={},
        mines={},
        ponds={},
        barns={},
        pets={},
        monsters={},
        leagueBuildings={},
        leagueMapLevels={},
        shopTabs={
            "tab_deco": T("Smurf.Vo.Meta.Tab.Shop", _id="tab_deco", parentId="", isVisible=True, rank=1),
            "sub_deco": T("Smurf.Vo.Meta.Tab.Shop", _id="sub_deco", parentId="tab_deco", isVisible=True, rank=1),
            "tab_house": T("Smurf.Vo.Meta.Tab.Shop", _id="tab_house", parentId="", isVisible=True, rank=2),
            "sub_house": T("Smurf.Vo.Meta.Tab.Shop", _id="sub_house", parentId="tab_house", isVisible=True, rank=1),
        },
        shopGoods={
            "sg_dogwood": _make_shop_good("sg_dogwood", "Decoration", "deco_dogwood", "sub_deco", 100, 1),
            "sg_oak": _make_shop_good("sg_oak", "Decoration", "deco_oak", "sub_deco", 50, 2),
            "sg_pine": _make_shop_good("sg_pine", "Decoration", "deco_pine", "sub_deco", 50, 3),
            "sg_blue_flowers": _make_shop_good("sg_blue_flowers", "Decoration", "deco_blue_flowers", "sub_deco", 30, 4),
            "sg_flower_bed": _make_shop_good("sg_flower_bed", "Decoration", "deco_flower_bed", "sub_deco", 40, 5),
            "sg_path": _make_shop_good("sg_path", "Decoration", "deco_path", "sub_deco", 10, 6),
            "sg_house_brainy": _make_shop_good("sg_house_brainy", "House", "house_brainy", "sub_house", 250, 1),
            "sg_house_farmer": _make_shop_good("sg_house_farmer", "House", "house_farmer", "sub_house", 250, 2),
            "sg_house_clumsy": _make_shop_good("sg_house_clumsy", "House", "house_clumsy", "sub_house", 250, 3),
        },
        shopKits={},
        featuredGoods={
            "fg_dogwood": T(
                "Smurf.Vo.Meta.Item.FeaturedGoods",
                _id="fg_dogwood",
                artClassName="Decoration_DogwoodTree",
                isActive=True,
                tab="tab_deco",
                targetTab="sub_deco",
            ),
            "fg_brainy": T(
                "Smurf.Vo.Meta.Item.FeaturedGoods",
                _id="fg_brainy",
                artClassName="House_BrainyHouse_Lv1",
                isActive=True,
                tab="tab_house",
                targetTab="sub_house",
            ),
        },
        events={},
        seasons={
            "spring": T(
                "Smurf.Vo.Meta.Season",
                _id="spring",
                weatherOdds={"sunny": T("Smurf.Vo.Meta.Util.Weather.Odds", _id="sunny", duration=3600, odds=100)},
                categories={},
            )
        },
        weathers={
            "sunny": T(
                "Smurf.Vo.Meta.Weather",
                _id="sunny",
                intensity=0,
                maximum=0,
                dayColorBias=T("Smurf.Vo.Meta.Util.Weather.ColorBias", _id="cb_day", red=1.0, green=1.0, blue=1.0),
                nightColorBias=T("Smurf.Vo.Meta.Util.Weather.ColorBias", _id="cb_night", red=0.7, green=0.7, blue=0.9),
                forces={},
                startPoint="Top",
                soundFile="",
            )
        },
        debrises={
            "debris_bush1": T("Smurf.Vo.Meta.Tile.Debris", _id="debris_bush1", type="Debris", gridEntity=_grid_entity("ge_b1", "Bush01", 1, 1), collisionCode=1, hp=1, stepAmount=1, cutCost={}, cutDrop={}),
            "debris_bush2": T("Smurf.Vo.Meta.Tile.Debris", _id="debris_bush2", type="Debris", gridEntity=_grid_entity("ge_b2", "Bush02", 1, 1), collisionCode=1, hp=1, stepAmount=1, cutCost={}, cutDrop={}),
            "debris_rock1": T("Smurf.Vo.Meta.Tile.Debris", _id="debris_rock1", type="Debris", gridEntity=_grid_entity("ge_r1", "Rock01", 1, 1), collisionCode=1, hp=1, stepAmount=1, cutCost={}, cutDrop={}),
            "debris_rock2": T("Smurf.Vo.Meta.Tile.Debris", _id="debris_rock2", type="Debris", gridEntity=_grid_entity("ge_r2", "Rock02", 1, 1), collisionCode=1, hp=1, stepAmount=1, cutCost={}, cutDrop={}),
        },
        quests={},
        tutorials={},
        actions={},
        drops={},
        creatures={},
        collections={},
        collectables={},
        badges={},
        shards={},
        lotteries={},
        powers={},
        potions={},
        unlocks={},
        craftLevels={},
        craftingLevels={},
        craftRecipes={},
        trades={},
        tradeLevels={},
        npcOrders={},
        treasureMaps={},
        treasureMapLevels={},
        treasureHunts={},
        neighborGifts={},
        fakeNeighbors={},
        packages={},
        customOffers={},
        neighborRewards={},
        fogs={},
        categories={},
        houseCollects={
            str(i): T(
                "Smurf.Vo.Meta.Util.House.Collect",
                _id=str(i),
                collectInterval=3600,
                collectDrop={
                    "group_1": {
                        "drop_1": T(
                            "Smurf.Vo.Meta.Item.Drop",
                            _id="drop_1",
                            targetType="Currency",
                            targetId="smurfiness",
                            min=10 * i,
                            max=10 * i,
                            odds=100,
                        )
                    }
                },
                collectBonus={str(r): r * 5 for r in range(6)},
            )
            for i in range(1, 6)
        },
        wonders={},
        npcs={
            "npc_papa": T("Smurf.Vo.Meta.Tile.Npc", _id="npc_papa", type="NPC", gridEntity=_grid_entity("ge_papa", "NPC_Papa"), orderRatio=1.0),
            "npc_smurfette": T("Smurf.Vo.Meta.Tile.Npc", _id="npc_smurfette", type="NPC", gridEntity=_grid_entity("ge_smurfette", "NPC_Smurfette"), orderRatio=1.0),
            "npc_farmer": T("Smurf.Vo.Meta.Tile.Npc", _id="npc_farmer", type="NPC", gridEntity=_grid_entity("ge_farmer", "NPC_Farmer"), orderRatio=1.0),
        },
        dealers={
            "dealer_1": T("Smurf.Vo.Meta.Tile.Dealer", _id="dealer_1", gridEntity=_grid_entity("ge_dealer", "Avatar_Smurf_Original"))
        },
    )
