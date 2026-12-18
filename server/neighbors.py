"""The villages next door. Their owners are run by the computer; helping them out brings presents and friendship.
A village looks the same all day and is built anew, a little different, the next morning, so nothing of it has to be saved."""
import datetime, random
import extras, world
from amf import Obj as T
from world import by_id, drop, grid, piece

HELP = 5                                # how often one can help the same neighbour in a day
FRIENDLY = 100                          # friendship that can be earned in a day
# neighbour -> the level at which he introduces himself, his own level, what his village looks like
FOLK = {'Grouchy': dict(since=5, level=14, avatar='Grouchy', home='GrouchyHouse', face='UI_NPCQuestIcon_GrouchySmurf', houses=('HandyHouse', 'FarmerHouse', 'LazyHouse'), shops=('HandyWorkshop',), pets=('Bunny', 'Puppy'),
                        crops=('Wheat', 'Carrot', 'Onion', 'Peas'), likes=('Work', 'Nature')),
        'Snappy': dict(since=10, level=23, avatar='Smurf_SnappySmurf', home=None, face='UI_NPCQuestIcon_SnappySmurf', houses=('JokeyHouse', 'GreedyHouse', 'PainterHouse'), shops=('GreedyBakery',), pets=('Squirrel', 'Beaver'),
                       crops=('Strawberry', 'Lettuce', 'Tomato', 'Potato'), likes=('Fun', 'Food')),
        'Sassette': dict(since=16, level=34, avatar='Sassette_Original', home=None, face='Avatar_Sassette_Original_Icon', houses=('SmurfetteHouse', 'HarmonyHouse', 'Vanityhouse'), shops=('SmurfetteFlowershop',),
                         pets=('SeaGull', 'Hedgehog', 'Fox'), crops=('Muscari', 'RedRoseFlower', 'PinkRoseFlower', 'Cherry'), likes=('Romance', 'Nature', 'Artsy'))}
SIZE = 3                                # blocks along each side of the free land next door


def fill(m):
    """What helping yields, and the present once a neighbour has been helped with everything."""
    for h in m['houses'].values():
        h['neighborInspectDrop'] = extras.loot('smurfiness 5-8 100, xp 2-3 100')
    for d in m['decorations'].values():
        d['neighborCollectDrop'] = extras.loot('smurfiness 3-5 100, xp 1-2 100')
    for box in ('farmingWorkshops', 'craftingWorkshops', 'miningWorkshops', 'fishingWorkshops'):
        for w in m[box].values():
            w.update(neighborInspectDrop=extras.loot('blue 15-25 100, xp 2-3 100'), neighborGreetDrop=extras.loot('blue 15-25 100, xp 2-3 100'))
    for r in m['farmingRecipes'].values():
        r.update(neighborInspectDrop=extras.loot('blue 12-20 100, xp 2-3 100'), neighborGreetDrop=extras.loot('blue 10-16 100, xp 2-3 100'))
    for k, d in m['debrises'].items():
        d['neighborCutDrop'] = {**extras.loot('xp 1-2 100'), **drop(**world.LITTER.get(k[:4], {}))}
    for p in m['pets'].values():
        p['neighborTameDrop'] = extras.loot('red 1-2 100, xp 2-3 100')
    m['neighborRewards'] = by_id(*(T('Smurf.Vo.Meta.NeighborReward', _id=i, visitReward=extras.prize(p)) for i, p in enumerate(('blue 150, red 3, xp 20', 'blue 250, red 6, xp 30', 'red 12, credit 1, xp 40'), 1)))
    old = m['avatars']['Smurf_Original']
    m['avatars']['Grouchy'] = T(old.alias, **{**old, '_id': 'Grouchy', 'icon': 'NPC_Grouchy', 'price': {}, 'gridEntity': grid('NPC_Grouchy', 1, 80, False)})
    home = world.decoration('Decoration_Windmill')
    m['decorations']['GrouchyHouse'] = T(home.alias, **{**home, '_id': 'GrouchyHouse', 'icon': 'House_GrouchyHouse_Lv3', 'gridEntity': grid('House_GrouchyHouse_Lv3', 4), 'collectInterval': 300, 'collectDrop': extras.loot('smurfiness 5-8 100'),
                                                                  'neighborCollectDrop': extras.loot('smurfiness 5-8 100, xp 2-3 100')})
    m['decorations']['GrouchyHouse'].tab = home.tab


def village(m, who, day=None):
    """The map of a neighbour. Grouped around the square: houses, workshops, fields in two rows, then whatever he collects."""
    f, rnd = FOLK[who], random.Random(f'{day or datetime.date.today()}{who}')
    free = {f'{x}_{y}' for x in range(4, 4 + SIZE) for y in range(3, 3 + SIZE)}
    out = world.proto_map(free)
    for a in out['areas'].values():
        if a['_id'] in free:
            a.update(isCursed=False, fogs={}, level=0)
    x0, y0, x1, y1 = 41, 31, 39 + 10 * SIZE, 29 + 10 * SIZE
    taken, ids = set(), iter(range(10 ** 6))

    def put(n, near, gap=1):
        """A free n x n place close to one spot"""
        spots = [(x, y) for x in range(x0, x1 - n) for y in range(y0, y1 - n)]
        rnd.shuffle(spots)
        for x, y in sorted(spots, key=lambda p: (abs(p[0] - near[0]) + abs(p[1] - near[1])) // 3):
            if not any((i, j) in taken for i in range(x - gap, x + n + gap) for j in range(y - gap, y + n + gap)):
                taken.update((i, j) for i in range(x, x + n) for j in range(y, y + n))
                return x, y
        return None

    def add(box, kind, meta, n, near, gap=1, **kw):
        at = put(n, near, gap)
        if at:
            id = f'{who}{next(ids)}'
            out[box][id] = T(world_alias(kind), **{**dict(_id=id, metaId=meta, type=kind, x=at[0], y=at[1], isFlipped=rnd.random() < .5, isCursed=False), **kw})
            return out[box][id]

    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    taken.update((x, y) for x in range(cx - 4, cx + 4) for y in range(cy - 4, cy + 4))
    out['decorations']['square'] = piece('Decoration', 'square', 'PapaSquare', cx - 4, cy - 4, False)
    if f['home']:
        add('decorations', 'Decoration', f['home'], 4, (cx - 9, cy))
    for i, h in enumerate(f['houses']):
        add('houses', 'House', h, 4, ((cx - 8, cy - 8), (cx, cy - 9), (cx + 7, cy - 7))[i], buildStatus=3, level=min(len(m['houses'][h]['levels']), 1 + f['level'] // 9), currentStep=0, bonuses={}, hired={}, lastCollectDate=world.now(86400))
    for i, w in enumerate(f['shops']):
        add('workshops', 'Crafting_Workshop', w, 4, (cx + 8, cy + i * 6), gap=2, recipe=None)
    for i in range(8):
        r = m['farmingRecipes'][rnd.choice(f['crops'])]
        plot = add('farmlands', 'Farming_Workshop', 'SmallPlot', 2, (cx - 4 + 3 * (i % 4), cy + 7 + 3 * (i // 4)), recipe=None)
        if plot:
            ready = -60 if rnd.random() < .5 else rnd.randint(8, 20) * 3600
            plot['recipe'] = T('Smurf.Vo.User.Industry.Farming.Recipe', _id=f"{plot['_id']}r", metaId=r['_id'], workshopId=plot['_id'], x=0, y=0, isFlipped=False, isCursed=False, finishDate=world.now(ready))
    nice = sorted(k for k, d in m['decorations'].items() if getattr(d, 'tab', '').split('_')[-1] in f['likes'] and d['gridEntity']['rows'] <= 4 and not d['canAutoConnect'] and k != 'GrouchyHouse')
    give = [k for k in nice if m['decorations'][k]['collectDrop']]                      # only these can be helped with
    for k in dict.fromkeys(rnd.sample(give, min(len(give), 6)) + rnd.sample(nice, min(len(nice), 12))):
        add('decorations', 'Decoration', k, m['decorations'][k]['gridEntity']['rows'], (rnd.randint(x0, x1), rnd.randint(y0, y1)), lastCollectDate=world.now())
    for k in f['pets']:
        add('pets', 'Pet', k, 1, (rnd.randint(cx - 8, cx + 8), rnd.randint(cy - 8, cy + 8)), lastCollectDate=world.now())
    for _ in range(7):
        add('debrises', 'Debris', rnd.choice(world.DEBRIS), 1, (rnd.randint(x0, x1), rnd.randint(y0, y1)), currentStep=0)
    out['grounds'] = {k: g for k, g in out['grounds'].items() if (g['x'], g['y']) not in taken}
    out.update(_id=who, protoId=None, engagedSupply=0, supplyLimit=99, daytimeStartDate=world.now(), weather=world.sky(m['config']['seasonId'] == 'Winter'))
    return out


def world_alias(kind):
    return {'Pet': 'Smurf.Vo.User.Creature.Pet'}.get(kind) or ('Smurf.Vo.User.Industry.' + kind.replace('_', '.') if kind.endswith('_Workshop') else 'Smurf.Vo.User.Tile.' + kind)


class Neighbors:
    """The same for the rules; mixed into game.Game. How far the player has helped stands in profile.neighbors."""

    def meet(self):
        """Whoever lives next door shows himself from some level on; every morning all of them need help again."""
        p, box, today = self.profile, self.profile['neighbors'], str(datetime.date.today())
        for n in box.values():
            if n['type'] == 'self':
                n.update(energy=1, level=p['level'], socialLevel=p['socialLevel'])          # energy: else the client takes the player for one who has been helped
        for id, f in FOLK.items():
            if p['level'] >= f['since'] and id not in box:
                box[id] = T('Smurf.Vo.User.Neighbor', _id=id, type='npc', name=id, firstName=id, iconUrl=f'/static/artclass/{f["face"]}.png', level=f['level'], socialLevel=1 + f['level'] // 5, energy=HELP)
        if self.helped != today:
            self.helped, p['counter']['dailySocialXpGained'] = today, 0
            for n in box.values():
                if n['type'] == 'npc':
                    n['energy'] = HELP

    def neighbor_action(self, m, method, a):
        p, box = self.profile, self.profile['neighbors']
        if method == 'get':
            if a[0] not in FOLK:                                  # back home
                return dict(profile=p, info=dict(firstName=self.name), neighborActions={})
            f = FOLK[a[0]]
            host = T(p.alias, **{**world.new_profile(a[0]), 'name': a[0], 'level': f['level'], 'currentMapId': a[0], 'avatar': T('Smurf.Vo.User.Avatar', _id='avatar', metaId=f['avatar'], x=740, y=620, isFlipped=False)})
            return dict(profile=host, info=dict(firstName=a[0]), neighborActions={})
        n = box[a[0]]
        if method == 'helpNeighbor':
            if not isinstance(a[2], (list, dict)):                # the last bits of a bush that was cut already
                return True
            if not (len(a) > 4 and a[4] and self.sip(a[4])):      # a potion helps on when all the help of the day is given
                if n['energy'] < 1:
                    raise ValueError(f'{a[0]} has been helped enough today')
                n['energy'] -= 1
            self.earn(a[2])
            if p['counter'].get('dailySocialXpGained', 0) < FRIENDLY:
                p['counter']['dailySocialXpGained'] = p['counter'].get('dailySocialXpGained', 0) + 1
                self.add('Currency', 'socialXp', 1)
        elif method == 'finishVisit':
            if n['energy'] != 0:
                raise ValueError(f'{a[0]} still needs help, or has said thanks already')
            done = min(len(m['neighborRewards']), sum(x['energy'] <= 0 for x in box.values()))
            n['energy'] = -1
            self.earn([dict(targetType=d['targetType'], targetId=d['targetId'], amount=d['min']) for pack in m['neighborRewards'][done]['visitReward'].values() for d in pack.values()])
            self.count('FinishVisitNeighborAction')
        else:
            return False
        return True
