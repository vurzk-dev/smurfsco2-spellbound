"""Game data. The original tables are lost: ids come from the client and its art, many numbers from the game's wiki and from videos, the rest is ours."""
import calendar, json, math, os, random, re, time, zlib
import art_mix
from amf import Obj as T

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def load(name):
    with open(os.path.join(ROOT, 'data', name), encoding='utf8') as f:
        return json.load(f)


ART = load('artindex.json')      # art class -> library files
ART.update({f'Avatar_{k}_Original_Icon': [f'{k}_Original_Icon_Package.swf'] for k in ('Hackus', 'Vexy')})      # made by portrait_fix.icon()
BOUNDS = load('bounds.json')     # art class -> x, y, width, height, frames (and for some animals the box of the animal itself)
art_mix.register(ART, BOUNDS)
MAP_ID, SIZE = 'Home', 100             # tiles along each side: what the client itself assumes until it is told (IsometricSetting)
STALLS = 10                              # how many animals a village can keep without a barn
natural = lambda s: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]
now = lambda dt=0: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() + dt))
then = lambda text: calendar.timegm(time.strptime(text[:19], '%Y-%m-%dT%H:%M:%S'))
by_id = lambda *items: {i['_id']: i for i in items}


def lookups():
    art, sound = {}, {}
    for name, files in ART.items():
        best = max(files, key=natural)
        (sound if best.startswith('Sound_') else art)[name] = best
    return art, sound


def grid(art, n, height=None, place=True):
    """The client crops art to its bounds; registration puts the crop's bottom centre on the bottom of an n x n diamond (tile = 48x24 px)."""
    _, _, w, h, *more = BOUNDS.get(art, [0, 0, 48 * n, 24 * n])
    left, top, wide, tall = more[1:] or (0, 0, w, h)          # some animals stand on an invisible sheet much bigger than themselves
    return T('Smurf.Vo.Meta.Util.GridEntity', artClassName=art, rows=n, cols=n, height=int(height or max(24, tall - 24 * n)),
             registrationX=round(-left - wide / 2) if place else 0, registrationY=round(24 * n - top - tall) if place else 0)


MONEY = ('blue', 'red', 'smurfiness', 'energy', 'xp', 'socialXp')


def kind_of(id):
    if id in MONEY:
        return 'Currency'
    return next((kind for kind in ('Resource', 'Collectable') if f'{kind}_{id}' in ART), 'credit' if id == 'credit' else 'Decoration')      # some recipes yield or need decorations




def cost(**kw):
    """cost(blue=50, Wheat=3) -> price table the client understands; anything that is not money is taken from the chest"""
    return {k: T('Smurf.Vo.Meta.Item.Cost', _id=k, targetType=kind_of(k), targetId=k, amount=v) for k, v in kw.items() if v}


def drop(**kw):
    """drop(blue=(5, 10, 100), Wheat=(3, 3, 100)) -> every entry is its own package: (min, max, percent chance)"""
    out = {}
    item = lambda id, kind, lo, hi, odds: T('Smurf.Vo.Meta.Item.Drop', _id=id, targetType=kind, targetId=id, min=lo, max=hi, odds=odds)
    for k, (lo, hi, odds) in kw.items():
        out[k] = {k: item(k, kind_of(k), lo, hi, odds)}
        if odds < 100:
            out[k]['empty'] = item('empty', 'empty', 0, 0, 100 - odds)
    return out


def icon(art):
    return art + '_Icon' if art + '_Icon' in ART else art


def tile(alias, id, art, n, **kw):
    f = dict(_id=id, isActive=True, canMove=True, canSell=True, sellPrice={}, collisionCode=1, icon=icon(art))
    f.update(kw)
    f.setdefault('gridEntity', grid(art, n))
    return T('Smurf.Vo.Meta.' + alias, **f)


DEBRIS = ('Rock', 'Leaves1', 'Leaves2', 'Sticks1', 'Sticks2', 'Sticks3', 'Vine1', 'Vine2', 'Weed1', 'Weed2', 'Weed3')
BUSHES = ('Leaves1', 'Sticks1', 'Sticks2', 'Vine1', 'Weed1', 'Weed2')             # these are big bushes as long as they are cursed
# What clearing it yields. The client cuts min + random * (max - min) down to a whole number, so the second number is never reached.
LITTER = {'Rock': dict(Pebbles=(3, 6, 100), Stone=(1, 2, 60)), 'Leav': dict(Leaves=(2, 4, 100)), 'Stic': dict(Sticks=(3, 6, 100)), 'Vine': dict(Vine=(3, 6, 100)),
          'Weed': dict(Leaves=(1, 3, 100), Vine=(1, 2, 50))}
# What the storm left in the cursed land, usable once it is freed -> art, art while cursed, tiles, strokes to clear it, what each stroke yields
RUINS = {'BlueBrokenHouse': ('BlueBrokenHouse_Full', 'BlueBrokenHouse_Cursed', 5, 4, dict(blue=(30, 50, 100), xp=(4, 6, 100), Planks=(1, 1, 50))),
         'RedBrokenHouse': ('RedBrokenHouse_Full', 'RedBrokenHouse_Cursed', 5, 4, dict(blue=(30, 50, 100), xp=(4, 6, 100), Stone=(1, 2, 50))),
         'CauldronChunk1': ('GargamelCauldronChunk_01', 'GargamelCauldronChunk_Cursed_01', 3, 2, dict(blue=(40, 60, 100), xp=(4, 6, 100))),
         'CauldronChunk2': ('GargamelCauldronChunk_02', 'GargamelCauldronChunk_Cursed_02', 3, 2, dict(blue=(40, 60, 100), xp=(4, 6, 100))),
         'CauldronChunk3': ('GargamelCauldronChunk_03', 'GargamelCauldronChunk_Cursed_03', 4, 3, dict(blue=(40, 60, 100), red=(2, 4, 100), xp=(4, 6, 100))),
         'SuppliesSack': ('SuppliesSack_Full', 'SuppliesSack_Cursed', 1, 1, dict(Sticks=(3, 5, 100), Vine=(2, 4, 100), xp=(5, 8, 100))),
         'TreasureSack': ('TreasureSack_Full', 'TreasureSack_Cursed', 1, 1, dict(blue=(150, 250, 100), xp=(5, 8, 100))),
         'TreasureChest': ('TreasureChest_Full', 'TreasureChest_Cursed', 2, 1, dict(red=(10, 20, 100), blue=(200, 400, 100), xp=(10, 15, 100)))}
HOUSES = sorted({m[1] for k in ART if (m := re.fullmatch(r'House_([A-Za-z]+)_Lv1', k))})
NPCS = [n for n in ('Papa', 'Farmer', 'Handy', 'Hefty', 'Brainy', 'Clumsy', 'Greedy', 'Jokey', 'Lazy',
                    'Smurfette', 'Harmony', 'Miner', 'Painter', 'Vanity', 'Wild', 'Baby', 'Tracker', 'Archeologist') if 'NPC_' + n in ART]


def home_level(h):
    """A house can be bought once its owner can be turned back from stone."""
    return wake_level()[re.sub('(Tree)?[Hh]ouse$', '', h)]


def wake_level():
    return {head[1]: int(head[2]) for head, _ in table('kurtarma.txt')}


def parts(text):
    """'Sand 1, Pebbles 7' -> {'Sand': 1, 'Pebbles': 7}"""
    return {k: int(v) for k, v in (x.split() for x in text.strip('* ').split(','))}


def looks(h, lv, winter=False):
    """The picture of a house; a few were never drawn with snow."""
    if winter:
        found = next((k for k in (f'House_{h}_Winter_Lv{lv}', f'House_{h}_Snowy_Lv{lv}') if k in BOUNDS), None)
        if found:
            return found
    return f'House_{h}_Lv{lv}'


def dress(m, winter):
    """Houses, barns, the grass and the sky for the time of the year."""
    for h, house in m['houses'].items():
        for lv, step in house['levels'].items():
            step['gridEntity'] = grid(looks(h, int(lv), winter), 4)
    for b, barn in m['barns'].items():
        barn['gridEntity'] = grid(f'Barn_{b}_Winter' if winter and f'Barn_{b}_Winter' in BOUNDS else f'Barn_{b}', barn['gridEntity']['rows'])
    for place in m['maps'].values():
        place['normalGridEntity'] = grid('Grassland_Winter' if winter else 'Grassland', 10)


def sky(winter):
    """The weather over a village. It ends long after anyone stops playing: the client would pick the next one by chance."""
    return T('Smurf.Vo.User.Weather', metaId='Snowy' if winter else 'Sunny', endDate=now(10 * 365 * 86400))


def house(h, stuff):
    """Buy -> gather (levels[1].upgradeCost) -> hammer stepAmount times -> finished, then upgrade through the levels. Their unlockLevel is set in settle()."""
    levels, first = {}, home_level(h)
    for lv, need in enumerate(stuff, 1):
        levels[str(lv)] = T('Smurf.Vo.Meta.Util.House.Level', _id=str(lv), gridEntity=grid(looks(h, lv), 4), upgradeCost=cost(**parts(need)),
                            upgradeDrop=drop(xp=(20 * lv, 20 * lv, 100)), unlockLevel=1, unlockType='level')
    return tile('Tile.House', h, f'House_{h}_Lv1', 4, levels=levels, categories={}, collectCost={}, stepCost=cost(energy=1),
                stepAmount=3, jobTitles={}, price=cost(blue=80 if first == 1 else 120 if first == 2 else round(20 * first + 8 * first ** 2, -1)), unlockLevel=first, unlockType='level', smurfiness=10,
                sellPrice=cost(blue=20 * first + first ** 2), gridEntity=grid('House_Construction', 4), stashTabId='StashBuildings_SmurfHouses')


AVAILABLE = {}                           # thing -> the player level from which it can be had; filled by settle()
EARLIEST = {}                            # recipe -> the player level at which it can first be made; filled by settle()


def settle(m):
    """The level from which each thing can be had at all, through everything it is made of; a better house opens when its materials can be."""
    far = 10 ** 6
    got = {k: 1 for loot in LITTER.values() for k in loot}
    built = {h: {0: 1} for h in m['houses']}
    places = {'farming': 'farmingWorkshops', 'crafting': 'craftingWorkshops', 'mining': 'miningWorkshops', 'fishing': 'fishingWorkshops'}
    have = lambda need: max([got.get(i['targetId'], far) for i in need.values() if i['targetType'] != 'Currency'], default=1)
    for d in m['decorations'].values():
        if kind_of(d['_id']) == 'Decoration':
            got.setdefault(d['_id'], d['unlockLevel'])
        for id in (k for k in d['collectDrop'] if k != 'xp'):
            got[id] = min(got.get(id, far), d['unlockLevel'])
    for d in m['currencies']:
        got[d] = 1
    while True:
        before = json.dumps([got, built], sort_keys=True)
        for k, h in m['houses'].items():
            for n in range(1, len(h['levels']) + 1):
                built[k][n] = max(h['unlockLevel'] + (1 if h['unlockLevel'] < 3 else 2) * (n - 1), built[k][n - 1], have(h['levels'][str(n)]['upgradeCost']))
        for kind, box in places.items():
            for r in m[kind + 'Recipes'].values():
                at = m[box][r['workshopId']]
                owner = r['unlockHouseId'] or at.get('unlockHouseId')
                EARLIEST[r['_id']] = lv = max(r.get('unlockLevel') or 1, at['unlockLevel'], have(r.get('ingredients', {})), built[owner][r['unlockHouseLevel']] if owner else 1)
                for id in r['product']:
                    got[id] = min(got.get(id, far), lv)
        if json.dumps([got, built], sort_keys=True) == before:
            break
    for k, h in m['houses'].items():
        for n, up in h['levels'].items():
            up['unlockLevel'] = built[k][int(n)]
            if up['unlockLevel'] >= far:
                raise ValueError(f'evler.txt: {k} {n}: bir malzeme hiçbir yerden gelmiyor')
    for box in places:
        for r in m[box + 'Recipes'].values():
            if EARLIEST[r['_id']] >= far:
                raise ValueError(f"{r['_id']}: bir malzeme hiçbir yerden gelmiyor")
    AVAILABLE.update(got)
    return got


THEMES = (('Christmas', 'Christmas|Santa|Nutcracker|Ice(?!Cream)|Igloo|Snow(?!Cone)|Frozen|Winter|NewYear|SkiSet|Holly|HolidayLamp|Gingerbread|CandyCane|Pinecone'),
          ('Halloween', 'Haunted|Halloween|Pumpkin|Scary|Spooky|Witch|Tomb|BubblingCauldron|ToyGhost|CandyCorn|BlackCandy'),
          ('Basic', 'Fence|Gate|Path|Road|Patch$|Tile|FlooringMat|RiverPiece|Stonewall|MetalPortal|RedCarpet$'),
          ('Crafted', 'Trophy|Puzzle'),
          ('Seasonal', 'Easter|MagicEgg|Shamrock|StPatrick|Thanksgiving|Turkey|Fall|Harvest|Cornucopia|^Spring|Beach|Surf|Diving|DragonBoat|LeafPile'),
          ('Romance', 'Love|Heart|Valentine|Cupid|Wedding|Romantic|Rose|Perfume|^Doll'),
          ('Magic', 'Magic|Crystal|Alchemy|Spell|Wand|Flying|GlowFruit|Zeppelin|GemTree|Robot|Unicorn|GlassBall'),
          ('Food', 'Banquet|Snack|FruitB|FruitS|Candy|Chocolate|Cream|SnowCone|Popcorn|CakeStand|Gumball|Coffee|Picnic|BBQ|RootBeer|MixingBowl|Cauldron|Champagne'),
          ('Nature', 'Flower|Tree|Bush|Bonsai|Shrub|Sapling|Canthus|Carnation|Orchid|Garden|Greenhouse|Topiary|Waterfall|Lily|Patch|BirdFeeder|Bouquet'),
          ('Artsy', 'Painting|Painter|Easel|Statue|Cello|Harp|Piano|Trumpet|Bongo|Music|Column|Puppet|Stage|Cinema|Noise|Mirror'),
          ('Work', 'Tool|[Mm]ill$|Crane$|Tractor|Hammer$|Pick$|Masonry|Silo|Hay|SawHorse|Shovel|Rake|barrow|Well|Wagon|Scarecrow|Briefcase|Water(lift|ingCan)|WaterTrough|Washtub'),
          ('Comfort', 'Seat|Sofa|Chair|Bench|Bed|Pillow|Carpet|carpet|Rug|Lamp|Lantern|Torch|Candle|Tub|Hammock|Stool|Table|Pavilion|Gazebo|Umbrella|BeanBag|Throne|HotSpring|Brazier'),
          ('Fun', '.'))
PRICES = {'ShovelStand': (120, 2), 'Toolbox': (270, 2), 'TorchStand': (570, 4), 'PlainWoodenFence': (100, 2), 'JumpRopes': (280, 3), 'Pick': (570, 5), 'Hammer': (480, 5)}       # as in the videos
TIERS = ('GoodDecoration', 'GreatDecoration', 'FantasticDecoration')


def decoration(art):
    """Footprint, price and shop shelf are derived from the art itself, so every surviving decoration is usable."""
    name = art[11:]
    w, _, frames = BOUNDS[art][2:5]
    vary = zlib.crc32(name.encode()) % 100
    fence = frames == 18 and bool(re.search('Fence|Stonewall', name))   # 18 frames: one per neighbour combination
    path = frames == 38                                                 # 38 frames: paths drawn from four quarter tiles
    n = 1 if fence or path else 2 if re.match('Fireworks|MusicBox', name) else min(8, max(1, round(w / 48)))
    theme = next(t for t, pat in THEMES if re.search(pat, name))
    tier = 0 if n == 1 else 1 if n <= 3 else 2
    if path or fence:
        price, lv = cost(blue=10 + vary // 5), 1
    elif tier == 2:
        price, lv = cost(red=20 * n + vary // 2), 4 + vary // 8
    else:
        price, lv = cost(blue=round((40 + vary) * n * n, -1)), 1 + (vary // 20 if tier == 0 else vary // 12)
    amount = next(iter(price.values()))['amount'] * (4 if tier == 2 else 1)
    kw = {}
    if name == 'PapaSquare':                                            # every village is founded with one; it lies under Papa Smurf's statue
        price, lv, amount = cost(blue=10), 1, 10
    if name in PRICES:
        price, lv = cost(blue=PRICES[name][0]), PRICES[name][1]
        amount = PRICES[name][0]
    if path or name == 'PapaSquare':
        kw['collisionCode'] = 2                                         # lies flat on the ground: one can walk and build on it
    if path:
        kw['gridEntity'] = T('Smurf.Vo.Meta.Util.GridEntity', artClassName=art, rows=1, cols=1, height=24, registrationX=-24, registrationY=0)
    d = tile('Tile.Decoration', name, art, n, categories={}, price=price, unlockLevel=lv, unlockType='level', collectDrop={}, collectCost={},
             collectInterval=0, limit=0, bonusRange=0, smurfiness=0, comboSize=4 if path else 1, canAutoConnect=path or fence,
             sellPrice=cost(blue=max(2, amount // 4)), continuousBuild=path or fence, stashTabId='StashDecorations_' + theme, **kw)
    d.tab = f'{TIERS[tier]}_{theme}'
    return d


def table(name):
    """data/*.txt -> [(header cells, [row cells, ...]), ...]"""
    out = []
    with open(os.path.join(ROOT, 'data', name), encoding='utf8') as f:
        for line in f:
            cells = [c.strip() for c in line.strip().strip('[]').split('|')]
            if line.startswith('['):
                out.append((cells, []))
            elif line.strip() and not line.startswith('#'):
                out[-1][1].append(cells)
    return out


def workplace(alias, id, art, npc, n, level, price, stash='StashBuildings_Workshop', **kw):
    """A building where one Smurf works; he stands in front of it and the player collects from beside him."""
    return tile(f'Industry.{alias}.Workshop', id, art, n, npcId=npc, price=price, unlockLevel=level, unlockType='level', smurfiness=0,
                canSell=False, continuousBuild=False, stashTabId=stash, npcStandRows=n + 1, npcStandCols=max(1, n // 2),
                collectRows=n + 1, collectCols=n, **kw)


def job(alias, id, place, art, minutes, price, product, house=None, level=1, animation=0, hands_on=True, **kw):
    """Something to grow, make, dig or fish. Level 1 recipes are free, later ones ask for a better house of the Smurf at work."""
    secs = minutes * 60
    kw.setdefault('gridEntity', grid(art, 1))
    secs = math.ceil(secs)
    return tile(f'Industry.{alias}.Recipe', id, art, 1, workshopId=place, animationType=animation, harvestCost=cost(energy=1), product=product,
                price=price, workDuration=secs if hands_on else 2, waitDuration=0 if hands_on else secs - 2,      # sowing takes 2 s
                unlockHouseId=house if level > 1 else None, unlockHouseLevel=level, unlockByRecipe=False, canMove=False, canSell=False, **kw)


LIVING = {'Papa': 'Avatar_Smurf_PapaSmurf'}            # of NPC_Papa only the statue is left; portrait_fix.statue() adds it to this one
CROP_ICON = {'BigMushroom': 'Farming_BigMushroon_Icon', 'Suagrbeet': 'Farming_Sugarbeet_Icon'}
STARS = {'1': 5, '2': 15, '3': 40}        # times a recipe must be made for its bronze, silver and gold star


def industry(m):
    """Fields, workshops, mines and ponds. What a thing is worth follows from what went into it."""
    worth, shelf = {}, {}

    def stock(id, value, tab):
        worth[id] = max(worth.get(id, 1), math.ceil(value))          # the dearest way to get it counts
        shelf.setdefault(id, tab)

    m['farmingWorkshops'] = by_id(
        workplace('Farming', 'SmallPlot', 'Farming_FarmPlot_2X2', None, 2, 1, cost(blue=50), 'StashBuildings_FarmPlots',
                  size='2x2', dynamicUbiCredits={}, unlockHouseId=None),
        workplace('Farming', 'BigPlot', 'Farming_FarmPlot_4X4', 'Farmer', 4, wake_level()['Farmer'], cost(blue=500), 'StashBuildings_FarmPlots',
                  size='4x4', dynamicUbiCredits={}, unlockHouseId='FarmerHouse'))
    for (tab,), rows in table('ekinler.txt'):
        big = tab == 'Big'
        for id, art, lv, mins, n in rows:
            lv, mins, n = int(lv), int(mins), int(n)
            rank = lv * 5 if big else lv
            price = round(10 + 4 * rank + mins / 10)
            stock(id, (price + 8 + 2.2 * mins ** .5 + rank) / n, 'Crops')
            m['farmingRecipes'][id] = job(
                'Farming', id, 'BigPlot' if big else 'SmallPlot', 'Farming_' + art, mins, cost(blue=price),
                drop(**{id: (n, n, 100)}, xp=(round(2 + .6 * mins ** .5),) * 2 + (100,)), 'FarmerHouse' if big else None, lv if big else 1,
                hands_on=False, size='4x4' if big else '2x2', unlockLevel=1 if big else lv, timeLimit=None, seasonLimit=None,
                icon=CROP_ICON.get(art, f'Farming_{art}_Icon'), gridEntity=grid('Farming_' + art, 4 if big else 2))
            if big:                # the farmer tends a big field for a fifth of the time, then it grows by itself
                m['farmingRecipes'][id].update(workDuration=mins * 12, waitDuration=mins * 48)
    for head, rows in table('toplama.txt'):
        if head == ['Deco']:
            for id, mins, lv, blue, loot in rows:
                got = {k: (*map(int, q.split('-')), int(p)) for k, q, p in (x.split() for x in loot.split(','))}
                m['decorations'][id].update(price=cost(blue=int(blue)), sellPrice=cost(blue=int(blue) // 4), unlockLevel=int(lv), collectInterval=60 * int(mins), collectCost=cost(energy=1),
                                            collectDrop=drop(**{k: (lo, hi + 1, p) for k, (lo, hi, p) in got.items()}))
                for k in got:
                    stock(k, 5, 'Materials')
            continue
        kind, id, npc, house, lv, price = head
        alias, box, tool = ('Mining', 'mining', 'MiningTool_') if kind == 'Mine' else ('Fishing', 'fishing', 'FishingBait_')
        art = f'{kind}_{id}'
        n = round(BOUNDS[art][2] / 48)
        m[box + 'Workshops'][id] = workplace(alias, id, art, npc, n, int(lv), cost(blue=int(price)), **({'effectX': 0, 'effectY': 0} if kind == 'Pond' else {}))
        for tid, mins, hlv, blue, loot in rows:
            got = {r: (*map(int, q.split('-')), int(p)) for r, q, p in (x.split() for x in loot.split(','))}
            units = sum((lo + hi) / 2 * p / 100 for lo, hi, p in got.values())
            # The client cuts min + random * (max - min) down to a whole number, so max has to lie one above the highest amount.
            loot = drop(**{r: (lo, hi + (hi > lo), p) for r, (lo, hi, p) in got.items()}, xp=(round(2 + .6 * int(mins) ** .5),) * 2 + (50,))
            loot['xp']['xp2'] = T('Smurf.Vo.Meta.Item.Drop', **{**loot['xp']['xp'], '_id': 'xp2'})      # two halves: else the tool card shows xp as the find
            del loot['xp']['empty']                       # the second half fills the rest of the odds
            for r in got:
                stock(r, (int(blue) + 6 + 2 * int(mins) ** .5) / units, 'Materials')
            m[box + 'Recipes'][tid] = job(alias, tid, id, art, int(mins), cost(blue=int(blue)), loot,
                                          house, int(hlv), animation=1, icon=tool + tid, gridEntity=grid(art, n))
    for loot in LITTER.values():
        for k in loot:
            stock(k, 4, 'Materials')
    minutes = lambda text: float(text[:-1]) * {'s': 1 / 60, 'm': 1, 'h': 60}[text[-1]]
    coin = {'blue': 1, 'red': 8, 'sm': .2}                 # what is paid in, as blue mushrooms
    todo = []
    for (id, npc, house, lv, price), rows in table('tarifler.txt'):
        m['craftingWorkshops'][id] = workplace('Crafting', id, 'Workshop_' + id, npc, 4, int(lv), cost(blue=int(price)))
        todo += [(id, house, *r) for r in rows]
    for d in (d for k, d in m['decorations'].items() if kind_of(k) == 'Decoration'):      # bought ones are worth their price
        worth[d['_id']] = sum(c['amount'] * coin[k] for k, c in d['price'].items())
    while todo:                    # a recipe can be priced once all its ingredients are
        left = {r[2].split('*')[0] for r in todo}
        ready = [r for r in todo if all(k in worth and (k not in left or kind_of(k) == 'Decoration') for k in parts(r[6]))]
        if not ready:
            raise ValueError('tarifler.txt: no source for the ingredients of ' + ', '.join(r[2] for r in todo))
        for place, house, what, time_, hlv, fee, need in ready:
            what, _, n = what.partition('*')
            mins, need, n = minutes(time_), parts(need), int(n or 1)
            fee = {k: int(v) for k, v in (x.split()[-2:] if ' ' in x.strip() else ('blue', x) for x in fee.split(','))}
            if kind_of(what) == 'Resource':
                stock(what, (sum(v * coin[k] for k, v in fee.items()) + 1.15 * sum(worth[k] * v for k, v in need.items()) + 4 + 1.5 * mins ** .5) / n, 'Products')
            art = f'{kind_of(what)}_{what}'                     # the button of the recipe window shows only blue; other money stands among the ingredients
            id = what if what not in m['craftingRecipes'] else f'{place}_{what}'        # two workshops may make the same thing
            m['craftingRecipes'][id] = job('Crafting', id, place, art, mins, cost(blue=fee.get('blue')), drop(**{what: (n, n, 100)}), house, int(hlv),
                                           ingredients=cost(smurfiness=fee.get('sm'), red=fee.get('red'), **need), levels=dict(STARS))
        todo = [r for r in todo if r not in ready]
    m['resources'] = by_id(*(T('Smurf.Vo.Meta.Resource', _id=k, isActive=True, icon='Resource_' + k, artClassName='Resource_' + k, isPremium=False, canAsk=False,
                               canSell=True, price={}, sellPrice=cost(blue=math.ceil(v)), ubiCredit=max(1, round(v / 120)), stockLimit=0, stashFrame=None,
                               stashTabId='StashResources_' + shelf[k]) for k, v in worth.items() if k in shelf))
    m['farmingWorkshopLevels'] = {str(i): T('Smurf.Vo.Meta.Industry.Farming.Level.WorkshopCommon', _id=i, houseId='FarmerHouse', limit=i) for i in range(1, 6)}
    m['craftingRecipeLevels'] = {str(i): T('Smurf.Vo.Meta.Industry.Crafting.Level.RecipeCommon', _id=str(i), percent=.1 * i,
                                           rewardDrop=drop(xp=(20 * i * i,) * 2 + (100,), red=(5 * i,) * 2 + (100,))) for i in (1, 2, 3)}
    # Finishing early costs smurfiness or gems; the client takes the smallest step that covers the time left.
    for box, alias in (('speedUps', 'Industry'), ('cropSpeedUps', 'Crop')):
        m[box] = {str(60 * t): T('Smurf.Vo.Meta.SpeedUp.' + alias, _id=60 * t, ubiCredit=i + 1, price=cost(smurfiness=5 * (i + 1) ** 2 // 2 + 3))
                  for i, t in enumerate((5, 15, 30, 60, 120, 240, 480, 720, 1440))}


POPULAR = 'Popular'


def shop(m):
    """Shelves: top tabs with sub tabs, and one ShopGoods per item on sale."""
    tab = lambda kind, id, parent, rank, art: T('Smurf.Vo.Meta.Tab.' + kind, _id=id, parentId=parent, rank=rank, icon=art, isVisible=True)
    shops, goods, used = [], [], {}

    def sell(kind, item, *tabs):
        shelf = {}
        for t in tabs:
            used[t] = shelf[t] = used.get(t, -1) + 1
        goods.append(T('Smurf.Vo.Meta.Item.ShopGoods', _id=f'{kind}#{item["_id"]}', targetType=kind, targetId=item['_id'], ubiCredit=0,
                       vipLevel=0, tabs=shelf, remainingNumber=0))

    amount = lambda d: sum(c['amount'] for c in d['price'].values())
    square = m['decorations']['PapaSquare']
    sell('Decoration', square, 'Buildings_SmurfHouses', square.tab, square.tab.split('_')[0] + '_All')
    for h in sorted(m['houses'].values(), key=lambda h: h['unlockLevel']):
        sell('House', h, 'Buildings_SmurfHouses')
    for p in m['farmingWorkshops'].values():
        sell('Farming_Workshop', p, 'Buildings_FarmPlots')
    sell('Decoration', m['decorations']['SandPlot'], 'Buildings_FarmPlots', m['decorations']['SandPlot'].tab, m['decorations']['SandPlot'].tab.split('_')[0] + '_All')
    for kind, box in (('Crafting', 'craftingWorkshops'), ('Fishing', 'fishingWorkshops'), ('Mining', 'miningWorkshops')):
        for w in m[box].values():
            sell(kind + '_Workshop', w, 'Buildings_Workshop')
    for c in m['farmingRecipes'].values():       # the client opens these two tabs by these exact names
        sell('Farming_Recipe', c, 'Regular' if c['size'] == '2x2' else 'Big', 'Crops_All')
    extras.shelves(m, sell)
    for d in sorted(m['decorations'].values(), key=lambda d: (d['unlockLevel'], amount(d))):
        if not re.search('Cursed|Trophy|Puzzle|PapaSquare|SandPlot', d['_id']):
            sell('Decoration', d, d.tab, d.tab.split('_')[0] + '_All')
    for a in sorted(m['avatars'].values(), key=amount):
        sell('Avatar', a, 'AvatarClothes_ChangeAvatar')
    for r, (top, art) in enumerate((('Buildings', 'BuildingsIcon'), ('Crops', 'Crops'), *((t, t) for t in TIERS), ('AvatarClothes', 'AvatarClothes'), ('Consumables', 'Consumables'))):
        shops.append(tab('Shop', top, None, r, 'UI_Tab_' + art))
    for i, t in enumerate(['SmurfHouses', 'FarmPlots', 'Workshop', 'Creature', 'SpecialBuilding', 'ChangeAvatar', 'All', 'Basic'] + [t for t, _ in THEMES if t != 'Basic']):
        shops += [tab('Shop', k, k.split('_')[0], i, 'UI_SubTab_' + t) for k in used if k.endswith('_' + t)]
    shops += [tab('Shop', 'Regular', 'Crops', 1, 'UI_SubTab_RegularCrops'), tab('Shop', 'Big', 'Crops', 2, 'UI_SubTab_BigCrops'), tab('Shop', 'Potions', 'Consumables', 0, 'UI_SubTab_Potions')]
    # The "Popüler" panel beside the shop shows the first two goods of a tab that is never drawn itself.
    shops.append(T('Smurf.Vo.Meta.Tab.Shop', _id=POPULAR, parentId=None, rank=99, icon='UI_Tab_BuildingsIcon', isVisible=False))
    for want in ('Maypole', 'ToyTrain', 'HandyHouse'):       # all at rank 0: the client inserts each at the front
        next(g for g in goods if g['targetId'] == want)['tabs'][POPULAR] = 0
    stash = [('StashBuildings', None, 0, 'UI_Tab_BuildingsIcon'), ('StashBuildings_All', 'StashBuildings', 0, 'UI_SubTab_All'),
             ('StashBuildings_SmurfHouses', 'StashBuildings', 1, 'UI_SubTab_SmurfHouses'),
             ('StashBuildings_FarmPlots', 'StashBuildings', 2, 'UI_SubTab_FarmPlots'), ('StashBuildings_Workshop', 'StashBuildings', 3, 'UI_SubTab_Workshop'), ('StashBuildings_SpecialBuilding', 'StashBuildings', 4, 'UI_SubTab_SpecialBuilding'),
             ('Creatures', None, 3, 'UI_Tab_Creature'), (extras.STABLE, 'Creatures', 0, 'UI_SubTab_Creature'),
             ('StashConsumables', None, 4, 'UI_Tab_Consumables'), ('StashConsumables_Potions', 'StashConsumables', 0, 'UI_SubTab_Potions'),
             ('StashResources', None, 2, 'UI_Tab_Resources'), ('StashResources_All', 'StashResources', 0, 'UI_SubTab_All'),
             ('StashResources_Crops', 'StashResources', 1, 'UI_SubTab_RegularCrops'), ('StashResources_Products', 'StashResources', 2, 'UI_SubTab_Crafted'),
             ('StashResources_Materials', 'StashResources', 3, 'UI_SubTab_Mine'),
             ('StashDecorations', None, 1, 'UI_Tab_GoodDecoration'), ('StashDecorations_All', 'StashDecorations', 0, 'UI_SubTab_All')]
    stash += [('StashDecorations_' + t, 'StashDecorations', i + 1, 'UI_SubTab_' + t) for i, (t, _) in enumerate(THEMES)]
    m['shopTabs'], m['stashTabs'], m['shopGoods'] = by_id(*shops), by_id(*(tab('Stash', *s) for s in stash)), by_id(*goods)


def offers(m):
    """Every new level offers one of the big decorations for half its price in gems."""
    big = sorted((d for d in m['decorations'].values() if 'red' in d['price']), key=lambda d: (d['price']['red']['amount'], d['_id']))
    for d in big:
        d['ubiCredit'] = max(4, d['price']['red']['amount'] // 10)
    for n, up in ((int(k), v) for k, v in m['levelUps'].items()):
        d = big[(n * 7) % len(big)]
        up['offerSpecialGoodsId'] = id = f'Seviye_{n}'
        m['specialGoods'][id] = T('Smurf.Vo.Meta.Basis.Goods', _id=id, targetType='Decoration', targetId=d['_id'], ubiCredit=d['ubiCredit'] // 2, vipLevel=0)


def level(alias, n, **kw):
    return {str(i): T('Smurf.Vo.Meta.' + alias, **{'_id': str(i), 'rewardDrop': {}, **{k: f(i) for k, f in kw.items()}})
            for i in range(1, n + 1)}


EMPTY = '''wonders farmingWorkshops farmingRecipes craftingWorkshops miningWorkshops miningRecipes fishingWorkshops
fishingRecipes craftingRecipes zones camps craftingRecipeLevels farmingWorkshopLevels speedUps cropSpeedUps
specialGoods featuredGoods gifts news grounds wallPosts products barns pets monsters neighborGifts
fakeNeighbors packages customOffers neighborRewards fogs categories quests questChains shopKits tutorials
potions collectables collectionThemes collections leagueBuildings events lotteries treasureMaps vips vipGoods
redeemItems stars shards randomOrders dealers stalls npcOrders'''.split()

# What used to go to the Facebook wall. Nothing is sent any more, but without an entry the button breaks and its window, reward included, stays stuck.
POSTS = '''levelUp socialLevelUp Tame_Creature Build_Smurfhouse Build_Wonder Build_Stall Upgrade_Smurfhouse Upgrade_Wonder Upgrade_LeagueBuilding
Finish_QuestChain Gain_Collection Gain_Theme Gain_HonorLevel Gain_LeagueLevel Unlock_League Unlock_Smurf Change_Avatar Perchase_Product
Gain_BronzeStar Gain_SilverStar Gain_GoldStar Help_Reward Daily_Lottery Surpass_Treasure Gain_Treasure Share_Game Gain_VipDailyBonus Build_Camp'''.split()


def metadata():
    art, sound = lookups()
    m = T('Smurf.Vo.Meta.Util.Universe', **{k: {} for k in EMPTY})
    m['wallPosts'] = by_id(*(T('Smurf.Vo.Meta.Facebook.WallPost', _id=k, verb='', object='', imageUrl='', reward={}, objectId='', streamPublish=False,
                               openGraphFeed=False) for k in POSTS))
    m['artClass'] = T('Smurf.Vo.Meta.ArtClass', lookup=art)
    m['soundClass'] = T('Smurf.Vo.Meta.SoundClass', lookup=sound)
    m['config'] = T('Smurf.Vo.Meta.Config', mostPopularTabId=POPULAR, dayDuration=1200, nightDuration=600, transitionDuration=10,
                    initialEnergyLimit=30, smurfinessLimit=100000, energyRechargeInterval=120, seasonId='Summer',
                    supplyLimit=STALLS, monsterSpawnPercent=8, fighterNpcId='Hefty', curerNpcId='Wild', joinLeagueLevel=99, createLeagueLevel=99,
                    enableLotteryLevel=1, savePapaLevel=99, dailySocialXpLimit=neighbors.FRIENDLY, neighborActionPerUserLimit=neighbors.HELP,
                    configLeagueMapIds=[], eventAutoPopupInterval=99999, eventPopupFreezeInterval=99999,
                    neighborGiftLimit=0, neighborGiftSpawnTime=99999, shardGoals=10, dealPeriod=company.TRADE_EVERY,
                    stallNpcBuyTime=99999, maxNpcOrderLevel=company.FULL, neighborSpawnPerTime=0, neighborActionIdleTime=10,
                    pricePerGameLevel=1, pricePerSocialLevel=1, pricePerHouseLevel=1, frictionlessPaymentCreditLimit=1)
    m['maps'] = by_id(T('Smurf.Vo.Meta.Map', _id=MAP_ID, name='Home', rows=SIZE, cols=SIZE, teleportX=1220, teleportY=1100,
                        normalGridEntity=grid('Grassland', 10), cursedGridEntity=T('Smurf.Vo.Meta.Util.GridEntity', artClassName='Cursed', rows=10, cols=10, height=24,
                                           registrationX=-240, registrationY=0)))
    m['seasons'] = by_id(T('Smurf.Vo.Meta.Season', _id='Summer', weatherOdds=by_id(T('Smurf.Vo.Meta.Util.Weather.Odds', _id='Sunny', duration=86400, odds=100)), categories={}))
    tint = lambda r, g, b: T('Smurf.Vo.Meta.Util.Weather.ColorBias', red=r, green=g, blue=b)
    m['weathers'] = by_id(T('Smurf.Vo.Meta.Weather', _id='Sunny', intensity=0, maximum=0, particle=None, forces={},
                            dayColorBias=tint(1.0, 1.0, 1.0), nightColorBias=tint(0.5, 0.55, 0.8)),
                          T('Smurf.Vo.Meta.Weather', _id='Snowy', intensity=1, maximum=90, startPoint='Top', dayColorBias=tint(0.95, 0.98, 1.0), nightColorBias=tint(0.5, 0.55, 0.8),
                            particle=T('Smurf.Vo.Meta.Util.Weather.Particle', _id='snow', mass=1, xSpeed=1.0, ySpeed=0.7, angle=0, lifecycle=0, artClassName='snow', deadArtClassName=''),
                            forces={'calm': T('Smurf.Vo.Meta.Util.Weather.Force', _id='calm', force=0, angle=0, s=0, damping=0, looping=False)}))      # without a force nothing moves
    skins = sorted(k[7:] for k in ART if re.match('Avatar_(Smurf|Sassette|Halloween)', k) and not re.search('Icon|Ring|Papa', k)) + ['Hackus_Original', 'Vexy_Original']      # at the end: the price follows from the place
    m['avatars'] = by_id(*(tile('Avatar', a, 'Avatar_' + a, 1, type='Avatar', speed=5, gridEntity=grid('Avatar_' + a, 1, 80, False),
                                price=cost(blue=10) if a in ('Smurf_Original', 'Sassette_Original') else cost(red=50 + 10 * i))
                           for i, a in enumerate(skins)))
    m['npcs'] = by_id(*(tile('Tile.Npc', n, 'NPC_' + n, 1, speed=3, orderRatio=0, gridEntity=grid(LIVING.get(n, 'NPC_' + n), 1, 80, False)) for n in NPCS))
    m['houses'] = by_id(*(house(h, stuff) for h, *stuff in table('evler.txt')[0][1]))
    m['decorations'] = by_id(*(decoration(k) for k in BOUNDS if k.startswith(('Decoration_', 'Dacoration_')) and not re.search(r'(?i)icon$|_Cursed$|[.]', k)))
    m['houseCollects'] = {str(lv): T('Smurf.Vo.Meta.Util.House.Collect', _id=str(lv), collectInterval=300, collectCost=cost(energy=1), collectBonus={},
                                     collectDrop=drop(smurfiness=(10 + 5 * lv, 10 + 5 * lv, 100), blue=(25 + 10 * lv, 35 + 20 * lv, 100), xp=(5 + lv, 5 + lv, 100), red=(1, 2 * lv, 30)))
                          for lv in range(1, 7)}
    m['debrises'] = by_id(*(tile('Tile.Debris', k, f'Debris_{k}_Full', 1, name=k, hp=1, canMove=False, canSell=False, stepCost={}, stepAmount=1,
                                 cutCost=cost(energy=1), cutDrop=drop(blue=(5, 20, 100), xp=(2, 4, 100), red=(1, 2, 20), **LITTER[k[:4]]),
                                 cutGridEntity=grid(f'Debris_{k}_Half', 1), cursedGridEntity=grid(f'Debris_{k}_Cursed', 1))
                            for k in DEBRIS),
                          *(tile('Tile.Debris', k, 'Debris_' + full, n, name=k, hp=hp, canMove=False, canSell=False, stepCost={}, stepAmount=1,
                                 cutCost=cost(energy=1), cutDrop=drop(**loot), cutGridEntity=grid('Debris_' + full, n), cursedGridEntity=grid('Debris_' + cursed, n))
                            for k, (full, cursed, n, hp, loot) in RUINS.items()))
    m['grounds'] = by_id(*(tile('Tile.Ground', k[13:], k, 1, icon=k) for k in BOUNDS if k.startswith('GroundAssets_')))
    m['fogs'] = by_id(*(T('Smurf.Vo.Meta.Tile.Fog', _id=k, gridEntity=grid(k, 4)) for k in FOGS))
    sizes = (('Small', 1), ('Mdium', 25), ('Big', 100))
    m['currencies'] = by_id(*(T('Smurf.Vo.Meta.Currency', _id=c, ubiCredit=0, canAsk=False,
                                artClassNames={f'Resource_{a}{z}': v for z, v in sizes if f'Resource_{a}{z}' in ART})
                              for c, a in (('blue', 'BlueFavor'), ('red', 'RedFavor'), ('smurfiness', 'Smurfiness'), ('energy', 'Energy'),
                                           ('xp', 'XPIcon'), ('socialXp', 'SocialXPIcon'), ('credit', 'GoldenDimond'))))
    industry(m)
    settle(m)
    extras.fill(m)
    company.fill(m)
    wonders.fill(m)
    stars.fill(m)
    m['levelUps'] = level('LevelUp', 70, xpLimit=lambda i: 100 * (i - 1) + 30 * (i - 1) * (i - 2) if i <= 30 else 27260 + 900 * (i - 30), energyLimit=lambda i: 30 + i, plowlandLimit=lambda i: 6 + 2 * i,
                          rewardDrop=lambda i: drop(red=(20 + 5 * i, 20 + 5 * i, 100), blue=(60 * i, 60 * i, 100)))
    m['socialLevelUps'] = level('SocialLevelUp', 20, xpLimit=lambda i: 15 * i * (i - 1), rewardDrop=lambda i: drop(red=(5 * i, 5 * i, 100), blue=(100 * i, 100 * i, 100)))
    m['leagueLevelUps'] = level('League.LevelUp', 5, xpLimit=lambda i: 100 * (i - 1), memberLimit=lambda i: 10 * i)
    m['leagueHonorLevelUps'] = level('League.HonorLevelUp', 5, honorLimit=lambda i: 100 * (i - 1))
    shop(m)
    offers(m)
    neighbors.fill(m)
    return m


def new_profile(uid):
    counter = {k: {} for k in '''boughtProducts premiumIncreases plotUnlockTimes potions dailyNeighborGifts crafts craftLevel
        finishedQuests startedQuests dailyGifts hiringRequest leagueInviteRequest finishedEvents startedEvents'''.split()}
    return T('Smurf.Vo.User.Profile', _id=uid, name=uid, currentMapId=MAP_ID, isDisplayNews=False, isPlayingSound=False, zoomRate=1.0,
             currencies=T('Smurf.Vo.User.Currencies', _id=uid, blue=100, red=0, smurfiness=0, energy=30, xp=0, socialXp=0),
             avatar=T('Smurf.Vo.User.Avatar', _id='avatar', metaId='Smurf_Original', x=740, y=620, isFlipped=False),
             avatarClothes={'Smurf_Original': 1}, treasureMaps={},
             neighbors=by_id(T('Smurf.Vo.User.Neighbor', _id=uid, type='self', name=uid, firstName=uid, level=1)),
             ubiCredit=0, level=1, socialLevel=1, counter=T('Smurf.Vo.User.Counter', **counter), neighborActions={},
             serverDate=now(), lastRechargeDate=now(), lastDealDate=now(), saleMasks={}, stash={}, unlock={}, currentTutorialId='',
             scrap=T('Smurf.Vo.User.Scrap', _id=uid, messageCount=0), collections={}, collectables={}, collectionProgress=0,
             badges={}, shards={}, isPapaUnlocked=True, invitedFriends={}, vipLevel=0)


START = {(4, 4), (4, 5), (5, 4), (5, 5)}                     # the 10x10 blocks the curse did not reach
# Where the storm caught everybody. Papa, Handy and Smurfette stand in the free clearing, everyone else in the cursed land around it.
STOOD = {'Papa': (45, 45), 'Handy': (52, 44), 'Smurfette': (50, 58), 'Farmer': (55, 63), 'Greedy': (64, 56), 'Lazy': (44, 64), 'Jokey': (65, 45), 'Hefty': (43, 36),
         'Miner': (36, 54), 'Vanity': (54, 35), 'Wild': (34, 43), 'Baby': (36, 46), 'Brainy': (62, 61), 'Painter': (67, 32), 'Clumsy': (33, 66), 'Harmony': (38, 38),
         'Tracker': (25, 55), 'Archeologist': (75, 36)}
SQUARE = 4                                                   # Papa Smurf stands this far into the square, on its middle
FOGS = ('CursedFog_Small_1', 'CursedFog_Small_2', 'CursedFog_Small_3')
block = lambda x, y: (int(x) // 10, int(y) // 10)
ring = lambda x, y: max(4 - x, x - 5, 4 - y, y - 5)              # how many blocks away from the clearing


def areas():
    """10x10 blocks of land; all but the clearing in the middle starts cursed and is bought back. A block with a statue opens when its Smurf can be saved.
    The player's own map lists only free land. The client takes the cursed rest from a template map (see proto_map)."""
    n, out, wake = SIZE // 10, [], wake_level()
    for x in range(n):
        for y in range(n):
            step, free, far = (x * 5 + y * 3 + 2) % 6, (x, y) in START, ring(x, y)
            here = [wake[k] for k, at in STOOD.items() if block(*at) == (x, y)]
            lv = min(here) if here else 12 + 3 * step if far < 3 else 12 * far - 8 + 2 * step        # the further from the clearing, the later
            price = {} if free else cost(smurfiness=40 * lv, blue=60 * lv, red=lv // 3 if lv > 5 else 0)
            fog = lambda level: by_id(T('Smurf.Vo.User.Tile.Fog', _id=f'f{x}_{y}_{level}', metaId=FOGS[(x + 2 * y + level) % 3], x=10 * x + 3, y=10 * y + 3, isFlipped=step % 2 == 0, level=level))
            out.append(T('Smurf.Vo.User.Tile.Area', _id=f'{x}_{y}', x=x, y=y, isCursed=not free, fogs={} if free else {'2': fog(2), '3': fog(3)}, level=0 if free else 1,
                         unlockLevel=0 if free else lv, unlockType='level', unlockCost=price))
    return by_id(*out)


# The bigger things in the cursed land: service, kind, tile
SIGHTS = (('Decoration', 'Windmill', 32, 32), ('Debris', 'BlueBrokenHouse', 61, 34), ('Debris', 'CauldronChunk3', 65, 65), ('Debris', 'RedBrokenHouse', 31, 61),
          ('Decoration', 'BirdFeeder', 42, 66), ('Debris', 'CauldronChunk1', 32, 56), ('Debris', 'CauldronChunk2', 57, 31), ('Debris', 'SuppliesSack', 53, 66),
          ('Debris', 'TreasureSack', 67, 53), ('Debris', 'BlueBrokenHouse', 42, 23), ('Debris', 'RedBrokenHouse', 72, 44), ('Debris', 'BlueBrokenHouse', 54, 73),
          ('Debris', 'RedBrokenHouse', 23, 43), ('Debris', 'CauldronChunk3', 73, 63), ('Debris', 'CauldronChunk2', 23, 73), ('Debris', 'TreasureChest', 24, 24),
          ('Debris', 'TreasureChest', 75, 24), ('Debris', 'TreasureChest', 24, 63), ('Debris', 'TreasureChest', 74, 75), ('Debris', 'TreasureSack', 63, 25),
          ('Debris', 'TreasureSack', 45, 74), ('Debris', 'SuppliesSack', 74, 54))


def piece(kind, id, meta, x, y, cursed):
    t = T('Smurf.Vo.User.Tile.' + kind, _id=id, metaId=meta, type=kind, x=x, y=y, isFlipped=False, isCursed=cursed)
    if kind == 'Debris':
        t['currentStep'] = 0
    return t


def scatter(rnd, n, spots, taken):
    """n of the spots, none next to another or to something taken"""
    out, taken = [], set(taken)
    for x, y in rnd.sample(spots, len(spots)):
        if len(out) < n and not any((x + i, y + j) in taken for i in (-1, 0, 1) for j in (-1, 0, 1)):
            out.append((x, y))
            taken.add((x, y))
    return out


def wilds(x, y):
    """What stands in one cursed block. It is the same every time, so nothing has to be saved until the land is freed."""
    far = ring(x, y) > 2
    rnd, taken, out = random.Random(1000 + 100 * x + y if far else 100 * (x - 2) + y - 2), {at for at in STOOD.values()}, []
    beyond = [('Debris', rnd.choice(sorted(RUINS)), 10 * x + 3, 10 * y + 3)] if far and (x + 2 * y) % 3 == 0 else []
    for kind, meta, a, b in (*SIGHTS, *beyond):
        if block(a, b) == (x, y):
            out.append((kind, meta, a, b))
            n = RUINS[meta][2] if kind == 'Debris' else 3
            taken |= {(a + i, b + j) for i in range(n) for j in range(n)}
    spots = [(10 * x + i, 10 * y + j) for i in range(1, 9) for j in range(1, 9)]
    out += [('Debris', rnd.choice(BUSHES if rnd.random() < .75 else DEBRIS), a, b) for a, b in scatter(rnd, 9 if far else 15, spots, taken)]         # thinner far out, or a big map is slow
    return [piece(kind, f'c{x}_{y}_{i}', meta, a, b, True) for i, (kind, meta, a, b) in enumerate(out)]


def proto_map(owned, taken=()):
    """Template the client lays under the player's map: every block the player does not own yet appears cursed.
    Ruffle runs the client's code slowly, and the client goes through every object on the map in every frame: with all that the curse left
    on all of the map the game ran at a sixth of its speed. So the bushes and litter of a cursed block are only shown next to free land,
    where they can be seen and are freed next; further out stand only the big ruins. Freeing a block gives all it holds all the same (wilds).
    Tufts and flowers on the ground grow on free land only, clear of what the player has built."""
    m = T('Smurf.Vo.User.Map', **{k: {} for k in '''houses decorations debrises npcs farmlands workshops grounds mines ponds barns
        pets monsters leagueBuildings wonders camps dealers stalls neighborGifts'''.split()})
    m.update(_id=MAP_ID, metaId=MAP_ID, protoId=None, name='Home', areas=areas())
    for id, a in m['areas'].items():
        free, rnd = id in owned, random.Random(7 + 100 * a['x'] + a['y'])
        near = any(f"{a['x'] + i}_{a['y'] + j}" in owned for i in (-1, 0, 1) for j in (-1, 0, 1))
        for t in () if free else wilds(a['x'], a['y']):
            if near or t['type'] == 'Decoration' or t['metaId'] in RUINS:
                m['decorations' if t['type'] == 'Decoration' else 'debrises'][t['_id']] = t
        if not free:
            continue
        art = sorted((k[13:] for k in BOUNDS if k.startswith('GroundAssets_') and k.endswith('Normal')), key=natural)
        spots = [(10 * a['x'] + i, 10 * a['y'] + j) for i in range(10) for j in range(10)]
        for i, (x, y) in enumerate(scatter(rnd, 6, spots, STOOD.values())):
            if (x, y) not in taken:
                m['grounds'][f'g{id}_{i}'] = T('Smurf.Vo.User.Tile.Ground', _id=f'g{id}_{i}', metaId=rnd.choice(art), type='Ground', x=x, y=y, isFlipped=False, isCursed=False)
    return m


def papa(npc, stone):
    """Papa Smurf is the only one the client does not centre on his tile by itself; the statue is bigger than he is."""
    w, h = BOUNDS['NPC_Papa'][2:4] if stone else (70, 95)
    place = T('Smurf.Vo.Meta.Util.GridEntity', artClassName=LIVING['Papa'], rows=1, cols=1, height=80, registrationX=round(-w / 2), registrationY=round(26 - h))
    return T(npc.alias, **{**npc, 'gridEntity': place})


def villagers():
    """Everyone who has a job. They are stone until the quest in data/kurtarma.txt that saves them is done."""
    return by_id(*(T('Smurf.Vo.User.Tile.Npc', _id=f'n{i}', metaId=k, type='NPC', x=STOOD[k][0], y=STOOD[k][1], isFlipped=False,
                     isCursed=True, orderLevel=0) for i, k in enumerate(NPCS)))


PATH = [(40, 53), (41, 53), (42, 53), (43, 53), (43, 54), (43, 55), (44, 55), (45, 55), (45, 56), (45, 57), (40, 54), (41, 54), (42, 54), (44, 54), (44, 56), (46, 56), (46, 57)]


def widen(m, by=2):
    """A village from when the map had 60 tiles along each side: everything moves by so many blocks, so it lies in the middle of the bigger map as it did before."""
    moved = lambda id: re.sub(r'^([cf]?)(\d+)_(\d+)(?=_|$)', lambda k: f'{k[1]}{int(k[2]) + by}_{int(k[3]) + by}', id)      # land, its fog and what stood on it are named after the block
    for kind, box in m.items():
        if kind == 'weather' or not isinstance(box, dict):
            continue
        land = kind == 'areas'
        for t in box.values():
            if 'x' not in t:
                continue
            t.update(x=t['x'] + (by if land else 10 * by), y=t['y'] + (by if land else 10 * by))
            for lv, fogs in (t.get('fogs') or {}).items() if land else ():
                for fog in fogs.values():
                    fog.update(_id=moved(fog['_id']), x=fog['x'] + 10 * by, y=fog['y'] + 10 * by)
                t['fogs'][lv] = {fog['_id']: fog for fog in fogs.values()}
            if land or kind in ('debrises', 'decorations'):
                t['_id'] = moved(t['_id'])
        if land or kind in ('debrises', 'decorations'):
            m[kind] = {t['_id']: t for t in box.values()}


def new_map():
    """One clearing in the cursed forest: the square with Papa Smurf's statue, a torch, a bit of path, the litter of the storm and not a single house."""
    rnd = random.Random(7)
    edge = [(x, y) for x in range(40, 60) for y in range(40, 60) if not (42 <= x <= 56 and 42 <= y <= 55)]
    near = [(x + i, y + j) for x, y in [STOOD['Handy']] for i in range(-2, 4) for j in range(-2, 4)]
    sx, sy = (c - SQUARE for c in STOOD['Papa'])
    taken = {*PATH, *((sx + i, sy + j) for i in range(8) for j in range(8)), *(STOOD[k] for k in ('Papa', 'Handy', 'Smurfette'))}
    litter = scatter(rnd, 26, edge, taken)
    litter += scatter(rnd, 6, near, taken | set(litter))
    m = T('Smurf.Vo.User.Map', **{k: {} for k in '''houses farmlands neighborGifts workshops grounds mines ponds barns pets monsters
        leagueBuildings wonders camps dealers stalls'''.split()})
    m.update(_id=MAP_ID, metaId=MAP_ID, protoId=MAP_ID, name='Home', areas={k: a for k, a in areas().items() if not a['isCursed']}, engagedSupply=0, supplyLimit=STALLS, daytimeStartDate=now(),
             weather=sky(False), npcs=villagers(),
             debrises=by_id(*(piece('Debris', f'd{i}', rnd.choice(DEBRIS), x, y, False) for i, (x, y) in enumerate(litter))),
             decorations=by_id(piece('Decoration', 'square', 'PapaSquare', sx, sy, False), piece('Decoration', 'torch', 'TorchStand', 50, 42, False), *(piece('Decoration', f'path{i}', 'DirtPatch', x, y, False) for i, (x, y) in enumerate(PATH))))
    return m


import company, extras, neighbors, stars, wonders        # at the end: they build on everything above
