"""Who and what comes to the village besides work: the seasons the houses like, travelling traders, the wishes of the Smurfs."""
import datetime, random, re, time
import world
from amf import Obj as T
from world import by_id, cost, drop, grid, tile

SEASONS = ('Winter', 'Spring', 'Summer', 'Fall')
TRADERS = {'Beaver': 'Creature_Beaver_Normal', 'Fox': 'Creature_Fox_Normal'}
TRADE_EVERY = 40 * 60                    # seconds between two traders
PATIENCE = 12 * 3600                     # a trader nobody talks to leaves after that
WISHES = 3                               # how many Smurfs wish for something each day
FULL = 20                                # fulfilled wishes that fill the bar of a Smurf
# What decorations remind of: first by their names, then by the shelf they stand on; the rest is spread evenly.
LIKE = (('Summer', 'Summer|Coco'), ('Winter', 'Christmas|Santa|Nutcracker|Ice(?!Cream)|Igloo|Snow(?!Cone)|Frozen|Winter|NewYear|Ski|Holly|HolidayLamp|Gingerbread|CandyCane|Pinecone|Crystal|Hot'),
        ('Fall', 'Haunted|Halloween|Pumpkin|Scary|Spooky|Witch|Tomb|Thanksgiving|Turkey|Fall|Harvest|Cornucopia|LeafPile|Scarecrow|Hay|Mushroom|Wagon|Mill|Book|Barrel'),
        ('Spring', 'Easter|MagicEgg|Shamrock|StPatrick|^Spring|Flower|Love|Heart|Valentine|Cupid|Wedding|Rose|Garden|Bird|Butterfly|Lily|Tulip|Orchid|Bouquet|Sapling'),
        ('Summer', 'Beach|Surf|Diving|DragonBoat|Sand|Cream|SnowCone|Umbrella|Hammock|Pool|Water|Fountain|Boat|Fruit|Palm|Sun|Picnic|BBQ|Shell|Ship|Swing'))


def season(day=None):
    return SEASONS[(day or datetime.date.today()).month % 12 // 3]


def fill(m):
    """The parts of the tables that belong here; runs before the shop puts things on its shelves."""
    bonus(m)
    m['dealers'] = by_id(*(tile('Tile.Dealer', k, art, 1, type='Dealer', speed=3, avatarIcon='UI_RandomOrder_' + k, gridEntity=grid(art, 1, 60)) for k, art in TRADERS.items()))


# --- decorations and the houses beside them ---
def bonus(m):
    """A decoration brings a season to the houses around it. A house likes the season of the year and one of its own, and pays for it in smurfiness."""
    m['categories'] = by_id(*(T('Smurf.Vo.Meta.Category', _id=s, artClassName='Category_' + s) for s in SEASONS))
    sunny = m['seasons']['Summer']
    m['seasons'] = by_id(*(T(sunny.alias, **{**sunny, '_id': s}) for s in SEASONS))
    for i, (k, d) in enumerate(sorted(m['decorations'].items())):
        n = d['gridEntity']['rows']
        if d['canAutoConnect'] or k == 'PapaSquare':
            continue
        like = next((s for s, pattern in LIKE if re.search(pattern, k)), SEASONS[i % 4])
        d.update(categories={like: min(4, n)}, bonusRange=2 if n < 3 else 3)
    for lv, c in m['houseCollects'].items():
        c['collectBonus'] = {str(i): 10 * i for i in range(6 + int(lv))}            # a better house can take in more: up to 60 % ... 100 %
    turn(m)


def turn(m, day=None):
    """What the houses like today."""
    m['config']['seasonId'] = today = season(day)
    for i, h in enumerate(sorted(m['houses'])):
        m['houses'][h]['categories'] = {today: 0, SEASONS[i % 4]: 0}
    world.dress(m, today == 'Winter')
    for k, when in m.visitors.items():              # animals that only come at one time of the year
        m['monsters'][k]['spawnConditions']['lv']['args'] = str(m['pets'][k]['unlockLevel'] if today in when else 999)


# --- what can be asked for ---
def can_make(m, g):
    """Everything the player can lay hands on now: the recipes whose place stands, whose Smurf is awake and whose house is good enough, through all they need."""
    stand = {t['metaId'] for box in ('farmlands', 'workshops', 'mines', 'ponds') for t in g.map[box].values()}
    house = {}
    for h in g.map['houses'].values():
        house[h['metaId']] = max(h['level'], house.get(h['metaId'], 0))
    have = {k for loot in world.LITTER.values() for k in loot}
    for d in g.map['decorations'].values():
        have |= set(m['decorations'][d['metaId']]['collectDrop'])
    todo = []
    for kind, box in (('farming', 'farmingWorkshops'), ('crafting', 'craftingWorkshops'), ('mining', 'miningWorkshops'), ('fishing', 'fishingWorkshops')):
        for r in m[kind + 'Recipes'].values():
            at = m[box][r['workshopId']]
            if (at['_id'] in stand and not g.stone(at['npcId']) and (r.get('unlockLevel') or 1) <= g.profile['level']
                    and (not r['unlockHouseId'] or house.get(r['unlockHouseId'], 0) >= r['unlockHouseLevel']) and not r.get('timeLimit')):
                todo.append(r)
    while True:
        ready = [r for r in todo if all(i['targetType'] == 'Currency' or i['targetId'] in have for i in r.get('ingredients', {}).values())]
        if not ready:
            return {k for k in have if k in m['resources']}
        todo = [r for r in todo if r not in ready]
        for r in ready:
            have |= {k for k, pack in r['product'].items() if k not in pack or pack[k]['odds'] >= 50}


def basket(m, rnd, ids, level, kinds):
    """Some of these things, together worth about what the player's level can spare -> {thing: how many}, what they would sell for"""
    worth = lambda k: m['resources'][k]['sellPrice']['blue']['amount']
    aim = 50 + 16 * level
    ids = sorted(k for k in ids if worth(k) <= aim)
    picked = rnd.sample(ids, min(len(ids), kinds))
    out = {k: max(1, min(15, round(aim / len(picked) / worth(k) * rnd.uniform(.7, 1.2)))) for k in picked}
    return out, sum(worth(k) * n for k, n in out.items())


def wish(m, rnd, g, npc, id):
    """What one Smurf wants today; it mostly has to do with his own work."""
    near, level = can_make(m, g), g.profile['level']
    own = {i['targetId'] for r in m['craftingRecipes'].values() if m['craftingWorkshops'][r['workshopId']]['npcId'] == npc for i in r['ingredients'].values()}
    own |= {k for r in m['farmingRecipes'].values() for k in r['product']} if npc == 'Farmer' else set()
    need, value = basket(m, rnd, near & own if len(near & own) > 2 else near, level, rnd.choice((1, 2, 2, 3)))
    if not need:
        return None
    pay = dict(blue=10 * round(.15 * value + level), xp=15 + 4 * level, red=level // 4 + 2)
    return T('Smurf.Vo.Meta.NpcOrder', _id=id, npcId=npc, baseCost=cost(**need), baseDrop=drop(**{k: (n, n, 100) for k, n in pay.items()}))


def offer(m, rnd, g):
    """A trader: takes things from the chest and gives money, or something that is harder to come by."""
    near, level = can_make(m, g), g.profile['level']
    need, value = basket(m, rnd, near, level, rnd.choice((1, 2, 2)))
    if len(near) < 4 or not need:
        return None
    who = rnd.choice(sorted(TRADERS))
    pay = {'xp': ('Currency', 10 + 2 * level)}
    rare = [k for k, r in m['resources'].items() if k not in near and k not in need and k in world.AVAILABLE and world.AVAILABLE[k] <= level + 8 and r['sellPrice']['blue']['amount'] <= 1.4 * value]
    kind = rnd.random()
    if kind < .35 and rare:
        what = rnd.choice(sorted(rare))
        pay[what] = 'Resource', max(1, min(10, round(1.4 * value / m['resources'][what]['sellPrice']['blue']['amount'])))
    elif kind < .6:
        pay['red'] = 'Currency', max(2, round(value / 14))
    else:
        pay['blue'] = 'Currency', 10 * round(.14 * value + .5 * level)
    if rnd.random() < .08:
        pay['credit'] = 'credit', 1
    spots = g.free(g.taken(1))
    if not spots:
        return None
    middle = world.SIZE / 2
    x, y = min(rnd.sample(spots, min(len(spots), 25)), key=lambda p: abs(p[0] - middle) + abs(p[1] - middle))
    return T('Smurf.Vo.User.Tile.Dealer', _id='dealer', metaId=who, type='Dealer', x=x, y=y, isFlipped=False, isCursed=False, cost={k: T('Smurf.Vo.User.Item', _id=f'Resource#{k}', targetType='Resource', targetId=k, amount=n) for k, n in need.items()},
             reward={k: T('Smurf.Vo.User.Item', _id=f'{t}#{k}', targetType=t, targetId=k, amount=n) for k, (t, n) in pay.items()})


class Company:
    """The same for the rules; mixed into game.Game. self.wishes: {'day': when they were made, 'all': {id: wish}}"""

    def wishes_of_today(self, m):
        """The table of wishes as the client gets it. One that a Smurf is still waiting for outlives the day."""
        today, waiting = str(datetime.date.today()), {n['metaOrderId'] for n in self.map['npcs'].values() if n.get('metaOrderId')}
        if self.wishes.get('day') != today:
            kept = {k: w for k, w in self.wishes.get('all', {}).items() if k in waiting}
            rnd, busy = random.Random(f'{today}{self.path[-20:]}'), {w['npcId'] for w in kept.values()}
            awake = sorted(n['metaId'] for n in self.map['npcs'].values() if not n['isCursed'] and n['metaId'] not in busy)
            for npc in rnd.sample(awake, max(0, min(len(awake), WISHES - len(kept)))) if self.profile['level'] > 3 else ():
                id = f'{npc}_{today}'
                w = wish(m, rnd, self, npc, id)
                if w:
                    kept[id] = w
            self.wishes = {'day': today, 'all': kept}
            if kept:
                self.save()
        return self.wishes['all']

    def npc_action(self, method, a):
        """The client picks the wish itself, and it is always the one of the day."""
        n = next((n for n in self.map['npcs'].values() if n['_id'] == a[0]['_id']), None)
        if n is None:
            return False
        if method == 'start':
            id = a[0].get('metaOrderId') or next((k for k, w in self.wishes.get('all', {}).items() if w['npcId'] == n['metaId']), None)
            if id not in self.wishes.get('all', {}):
                raise ValueError(f"{n['metaId']} wishes for nothing")
            n['metaOrderId'] = id
        elif method in ('finish', 'skip'):
            w = self.wishes.get('all', {}).get(n.get('metaOrderId'))
            if w is None:
                raise ValueError(f"{n['metaId']} wishes for nothing")
            if method == 'finish':
                self.pay(w['baseCost'])
                self.earn([dict(targetType=d['targetType'], targetId=d['targetId'], amount=d['min']) for pack in w['baseDrop'].values() for d in pack.values()])
                n['orderLevel'] = min(FULL, n.get('orderLevel', 0) + 1)
            n.update(metaOrderId=None, lastOrderDate=world.now())
        elif method == 'move':
            n.update(x=a[0]['x'], y=a[0]['y'])
        else:
            return False
        return True

    def dealer_action(self, method, m):
        """At most one trader is in the village. Answers with him, or None when nobody comes."""
        box, p = self.map['dealers'], self.profile
        if method == 'start':
            if not box:
                d = offer(m, random.Random(), self) if p['level'] > 2 else None
                p['lastDealDate'] = world.now()
                if d:
                    box[d['_id']] = d
                self.save()
            return next(iter(box.values()), None)
        if method in ('finish', 'skip'):
            for d in list(box.values()):
                if method == 'finish':
                    self.pay(d['cost'])
                    self.earn(d['reward'])
                box.clear()
            p['lastDealDate'] = world.now()
            return True
        return False

    def send_off(self):
        """A trader does not wait for ever."""
        last = self.profile.get('lastDealDate')
        if self.map['dealers'] and (not last or time.time() - world.then(last) > PATIENCE):
            self.map['dealers'].clear()
