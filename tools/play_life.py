"""Plays a village from its first minute with nothing but what it earns:  python tools/play_life.py [days] [minutes a day] [seed] [-v]
The clock is a pretended one: four sittings a day, every click takes some seconds, energy and work need their real time. Same server code as the game.
Prints for every level when it is reached and what is in the purse, then how long each quest stood open and what it waited for."""
import collections, math, os, random, re, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'server'))
CLOCK = [1.8e9]
time.time = lambda: CLOCK[0]
import game, quests, world
game.Game.save = lambda self: None

M = game.META
SERVICE = {'farmlands': ('Farmland', 'farming'), 'workshops': ('Craft', 'crafting'), 'mines': ('Mine', 'mining'), 'ponds': ('Pond', 'fishing'), 'camps': ('Exploration', '')}
BOX = {'farming': 'farmlands', 'crafting': 'workshops', 'mining': 'mines', 'fishing': 'ponds'}
RECIPES = {id: (kind, r) for kind in BOX for id, r in M[kind + 'Recipes'].items()}
MAKERS = collections.defaultdict(list)
for id, (_, r) in RECIPES.items():
    for k in r['product']:
        MAKERS[k].append(r)
CLICK = 8                                     # seconds a person needs for one thing, walking included
OK, DID, WAIT = range(3)


class Life:
    def __init__(self, minutes=80, sittings=4):
        self.g, self.n = game.Game(os.path.join(tempfile.gettempdir(), 'none', 'x.json')), 0
        self.sit, self.gap = minutes * 60 / sittings, 57600 / sittings          # awake for sixteen hours
        self.born = CLOCK[0]
        self.opened, self.closed, self.why = {}, {}, collections.defaultdict(collections.Counter)
        self.income, self.spent, self.short, self.levels, self.daily = (collections.Counter() for _ in range(3)), None, None, {}, []
        self.earned, self.paid, self.broke = self.income
        self.needed, self.task = set(), None
        self.g.call('User', 'get', [])
        self.g.call('Map', 'get', ['Home'])

    # --- basics ---
    @property
    def purse(self):
        return self.g.profile['currencies']

    @property
    def level(self):
        return self.g.profile['level']

    def call(self, *a, tag=None, quick=False):
        before = dict(self.purse)
        r = self.g.call(*a)
        assert r is not False, a
        tag = tag or a[0]
        for k in ('blue', 'red', 'smurfiness', 'xp'):
            d = self.purse[k] - before[k]
            (self.earned if d > 0 else self.paid)[k, tag] += d
        if not quick:
            CLOCK[0] += CLICK
        while str(self.level + 1) in M['levelUps'] and self.purse['xp'] >= M['levelUps'][str(self.level + 1)]['xpLimit']:
            old = dict(self.purse)
            self.g.call('User', 'levelUp', [self.roll(M['levelUps'][str(self.level + 1)]['rewardDrop'])])
            for k in ('blue', 'red'):
                self.earned[k, 'level'] += self.purse[k] - old[k]
            self.levels[self.level] = (self.day(), dict(self.purse))
        return r

    def day(self):
        return (CLOCK[0] - self.born) / 86400

    def thing(self, meta, id=None, **kw):
        self.n += 1
        return dict(_id=id or f'n{self.n}', metaId=meta, x=30, y=30, isFlipped=False, **kw)

    def have(self, id):
        return self.g.profile['stash'].get(f'{world.kind_of(id)}#{id}', {}).get('amount', 0)

    def roll(self, drop):
        out = []
        for pack in drop.values():
            d, = random.choices(list(pack.values()), [x['odds'] for x in pack.values()])
            if d['targetType'] != 'empty':
                out.append(dict(targetType=d['targetType'], targetId=d['targetId'], amount=int(d['min'] + random.random() * (d['max'] - d['min']))))
        return out

    def wait(self, why):
        self.why[self.task][why] += 1
        return WAIT

    def afford(self, table):
        """Money for this? Sells what no open quest needs when blue is short."""
        for c in (table or {}).values():
            if c['targetType'] == 'Currency' and self.purse.get(c['targetId'], 0) < c['amount']:
                if c['targetId'] == 'blue':
                    for it in list(self.g.profile['stash'].values()):
                        if it['targetType'] == 'Resource' and it['targetId'] not in self.needed and it['amount'] > 2:
                            self.call('User', 'sellStashItem', [dict(it, amount=it['amount'] - 2)], tag='sold')
                            return DID
                if c['targetId'] != 'energy':
                    self.broke[c['targetId'], self.task] += 1
                return self.wait(c['targetId'])
        return OK

    def tired(self, n=1):
        return self.purse['energy'] < n

    # --- getting things ---
    def need(self, table, path=()):
        state = OK
        for c in (table or {}).values():
            if c['targetType'] in ('Resource', 'Decoration'):
                s = self.get(c['targetId'], c['amount'], path)
                if s == DID:
                    return DID
                state = max(state, s)
        return state if state != OK else self.afford(table)

    def get(self, id, n, path=()):
        self.needed.add(id)
        if self.have(id) >= n:
            return OK
        if id in path:
            return self.wait('circle ' + id)
        if id in M['decorations'] and id not in M['resources'] and not MAKERS[id]:
            s = self.afford(M['decorations'][id]['price'])
            if s == OK:
                self.call('User', 'buyItemToStash', [f'Decoration#{id}', '', None], tag='decoration')
                return DID
            return s
        beds = sorted((d for d in M['decorations'].values() if id in d['collectDrop'] and d['unlockLevel'] <= self.level), key=lambda d: d['collectInterval'])
        if beds and not any(d['_id'] not in path for d in beds):
            beds = []
        if beds:
            return self.bed(beds[0], 2 if n > 8 else 1)
        if any(id in loot for loot in world.LITTER.values()) and self.weed():
            return DID
        ways = [r for r in MAKERS[id] if world.EARLIEST[r['_id']] <= self.level and not set(r.get('ingredients', {})) & set(path)]
        if not ways:
            return self.wait(f'level for {id}' if MAKERS[id] else f'weeds for {id}')
        ways.sort(key=lambda r: r['workDuration'] + r['waitDuration'] + 600 * len(r.get('ingredients', {})))
        return self.work(ways[0], (*path, id), math.ceil((n - self.have(id)) / max(1, r_min(ways[0], id))))

    def bed(self, meta, want):
        own = [d for d in self.g.map['decorations'].values() if d['metaId'] == meta['_id']]
        ripe = [d for d in own if time.time() - game.stamp(d['lastCollectDate']) >= meta['collectInterval']]
        if ripe:
            if self.tired():
                return self.wait('energy')
            self.call('Decoration', 'collect', [ripe[0], self.roll(meta['collectDrop'])])
            return DID
        if len(own) < want:
            s = self.afford(meta['price'])
            if s == OK:
                self.call('Decoration', 'build', [self.thing(meta['_id'])])
                return DID
            return s
        return self.wait(meta['_id'])

    def weed(self):
        box = [d for d in self.g.map['debrises'].values()]
        if not box or self.tired():
            return False
        d = random.choice(box)
        self.call('Debris', 'cut', [d, self.roll(M['debrises'][d['metaId']]['cutDrop'])])
        return True

    def home(self, id, level):
        """The house of somebody, at this level."""
        h = next((h for h in self.g.map['houses'].values() if h['metaId'] == id), None)
        meta = M['houses'][id]
        if h is None:
            if meta['unlockLevel'] > self.level:
                return self.wait(f'level {meta["unlockLevel"]}')
            s = self.afford(meta['price'])
            if s == OK:
                self.call('House', 'build', [self.thing(id)], tag='house')
                return DID
            return s
        if h['level'] >= level:
            return OK
        up = meta['levels'][str(h['level'] + 1)]
        if up['unlockLevel'] > self.level:
            return self.wait(f'level {up["unlockLevel"]}')
        if h['buildStatus'] == game.GATHERED:
            if self.tired():
                return self.wait('energy')
            self.call('House', 'buildStep', [h])
            return DID
        s = self.need(up['upgradeCost'], (f'{id}{h["level"] + 1}',))
        if s == OK:
            self.call('House', 'gather' if h['buildStatus'] == game.PLACED else 'upgrade', [h, self.roll(up['upgradeDrop'])], tag='house')
            return DID
        return s

    def work(self, r, path=(), times=1):
        kind = RECIPES[r['_id']][0]
        box = self.g.map[BOX[kind]]
        self.needed |= set(r.get('ingredients', {}))
        if world.EARLIEST[r['_id']] > self.level:
            return self.wait(f"level {world.EARLIEST[r['_id']]}")
        if r['unlockHouseId']:
            s = self.home(r['unlockHouseId'], r['unlockHouseLevel'])
            if s != OK:
                return s
        meta = M[kind + 'Workshops'][r['workshopId']]
        if self.g.stone(meta['npcId']):
            return self.wait('stone ' + meta['npcId'])
        own = [p for p in box.values() if p['metaId'] == meta['_id']]
        if sum(p['recipe'] is not None and p['recipe']['metaId'] == r['_id'] for p in own) >= times:
            return self.wait('work')
        free = [p for p in own if p['recipe'] is None]
        if not free:
            if not own or kind == 'farming' and meta['_id'] == 'SmallPlot' and len(own) < min(16, M['levelUps'][str(self.level)]['plowlandLimit']) or meta['_id'] == 'BigPlot' and len(own) < 3:
                s = self.afford(meta['price'])
                if s == OK:
                    self.call(SERVICE[BOX[kind]][0], 'build', [self.thing(meta['_id'])], tag='workshop')
                    return DID
                return s
            return self.wait('busy ' + meta['_id'])
        s = self.need({**{'p' + k: v for k, v in r['price'].items()}, **r.get('ingredients', {})}, path)
        if s != OK:
            return s
        self.call(SERVICE[BOX[kind]][0], 'startWork', [self.thing(r['_id'], workshopId=free[0]['_id']), None, None], tag=kind)
        return DID

    # --- quests ---
    def pursue(self, q, t):
        own, a, n = self.g.profile['counter']['startedQuests'][q['_id']], t['args'].split(','), int(t['targetValue'] or 1)
        kind, left = t['type'], n - (own['tasks'].get(t['_id'], 0) if t['type'] == 'getCounter' and not isinstance(own['tasks'].get(t['_id'], 0), str) else 0)
        if kind == 'getCounter':
            if a[0] in ('DefeatMonsterAction', 'CureMonsterAction'):
                return self.beast(a[0][0] == 'C')
            if a[0] == 'FinishWorkOnSafariAction':
                camp = next(iter(self.g.map['camps'].values()), None)
                if camp['recipe']:
                    return self.wait('work')
                z = min((z for z in M['zones'].values() if z['workshopId'] == camp['metaId'] and z['unlockLevel'] <= self.level), key=lambda z: z['waitDuration'])
                s = self.afford(z['price'])
                if s == OK:
                    self.call('Exploration', 'startWork', [self.thing(z['_id'], workshopId=camp['_id']), None, None])
                    return DID
                return s
            if a[0] == 'ClearDebrisAction':
                return DID if self.weed() else self.wait('weeds')
            if a[0] == 'CollectHouseAction':
                return self.wait('houses')
            if a[0] == 'UnlockMapAreaAction':
                return self.land()
            if a[0] == 'FinishVisitNeighborAction':
                return self.visit()
            if a[0] == 'PrayWonderAction':
                return self.wish()
            return self.work(RECIPES[a[1]][1], (), left)
        if kind == 'hasWonderAtLevel':
            return self.wonder(a[0], int(a[1]))
        if kind == 'getBuildingAmount':
            table = game.BOOK.place(a[1])
            if table == 'houses':
                return self.home(a[1], 1)
            if table == 'wonders':
                return self.wonder(a[1], 1)
            service = {'decorations': 'Decoration', 'barns': 'Barn', 'camps': 'Exploration', 'farmingWorkshops': 'Farmland', 'craftingWorkshops': 'Craft', 'miningWorkshops': 'Mine', 'fishingWorkshops': 'Pond'}[table]
            if table == 'decorations' and self.have(a[1]):
                self.call(service, 'place', [self.thing(a[1])])
                return DID
            if M[table][a[1]]['unlockLevel'] > self.level:
                return self.wait(f"level {M[table][a[1]]['unlockLevel']}")
            s = self.need(M[table][a[1]]['price'])
            if s == OK:
                self.call(service, 'build', [self.thing(a[1], id=a[1] if table == 'camps' else None)], tag='workshop' if 'Work' in table else table)
                return DID
            return s
        if kind == 'hasHouseAtLevel':
            return self.home(a[0], int(a[1]))
        if kind == 'getPetAmount':
            return self.beast(True, a[0])
        if kind == 'getCollectableAmount':
            odds = lambda r: r['product'][a[0]][a[0]]['odds'] / (r['workDuration'] + r['waitDuration'] + 240)
            return self.work(max((r for r in MAKERS[a[0]] if world.EARLIEST[r['_id']] <= self.level), key=odds), (), 4)
        if kind in ('collectAndRemove', 'getStashedItemAmount'):
            return self.get(a[1], n)
        return self.wait('level ' + a[0])

    def visit(self):
        who = next((k for k, n in self.g.profile['neighbors'].items() if n['type'] == 'npc' and n['energy'] > 0), None)
        if who is None:
            return self.wait('tomorrow')
        for _ in range(self.g.profile['neighbors'][who]['energy']):
            self.call('Neighbor', 'helpNeighbor', [who, {}, [dict(targetType='Currency', targetId='blue', amount=15), dict(targetType='Currency', targetId='xp', amount=3)], 'Water', None], tag='visit')
        self.call('Neighbor', 'finishVisit', [who, []], tag='visit')
        return DID

    def wonder(self, id, level):
        meta, own = M['wonders'][id], next((w for w in self.g.map['wonders'].values() if w['metaId'] == id), None)
        if own is None:
            if meta['unlockLevel'] > self.level:
                return self.wait(f"level {meta['unlockLevel']}")
            s = self.afford(meta['price'])
            if s == OK:
                self.call('Wonder', 'build', [self.thing(id)], tag='wonder')
                return DID
            return s
        s = self.need(meta['levels'][str(own['level'] + 1)]['upgradeCost'], (id,))
        if s == OK:
            if own['level']:
                self.g.next_stage(M, id, collections.defaultdict(str), pay=True)
            else:
                self.call('Wonder', 'gather', [own], tag='wonder')
                self.call('Wonder', 'complete', [own], quick=True)
            return DID
        return s

    def wish(self):
        own = next(iter(self.g.map['wonders'].values()))
        if not own['level']:
            return self.wonder(own['metaId'], 1)
        step = M['wonders'][own['metaId']]['levels'][str(own['level'])]
        if own['prayCount'] >= step['prayMax'] or self.g.wish_wait(own, step) > 0:
            return self.wait('wish')
        s = self.afford(step['prayCost'])
        if s == OK:
            self.call('Wonder', 'pray', [own, self.roll(step['prayDrop'])], tag='wonder')
            return DID
        return s

    def beast(self, cure, only=None):
        kinds = [k for k in M['monsters'] if int(M['monsters'][k]['spawnConditions']['lv']['args']) <= self.level and only in (None, k)]
        if not kinds:
            return self.wait('level for an animal')
        k = kinds[0]
        if cure:
            s = self.need(M['monsters'][k]['cureCost'], (k,))
            if s != OK:
                return s
        meta, potion = M['monsters'][k], next(p for p in M['potions'].values() if p['buff']['arg0'] == k)
        if self.tired(meta['hp']):
            return self.wait('energy')
        s = self.afford(potion['price'])
        if s != OK:
            return s
        self.call('User', 'buyItemToStash', [f"Potion#{potion['_id']}", '', None], tag='potion')
        self.call('Potion', 'consume', [dict(targetType='Potion', targetId=potion['_id'], amount=1)])
        m = self.thing(k, occupiedHouseId=next(iter(self.g.map['houses'])), status='beatable')
        self.call('Monster', 'spawn', [m], quick=True)
        for _ in range(meta['hp']):
            self.call('Monster', 'fight', [m, self.roll(meta['fightDrop']), None])
        if cure:
            self.call('Monster', 'cure', [m, self.roll(meta['cureDrop'])])
        else:
            self.call('Monster', 'escape', [m], quick=True)
        return DID

    def land(self, id=None):
        left = [x for x in world.areas().values() if x['_id'] not in self.g.map['areas'] and id in (None, x['_id'])]
        x = min(left, key=lambda x: x['unlockLevel'])
        if x['unlockLevel'] > self.level:
            return self.wait(f"level {x['unlockLevel']}")
        s = self.afford(x['unlockCost'])
        if s == OK:
            self.call('Map', 'unlockArea', [x], tag='land')
            return DID
        return s

    def book(self):
        """Closes what is finished, opens what may start, then does something for the open quests."""
        c = self.g.profile['counter']
        for id in list(c['startedQuests']):
            q, own = game.QUESTS[id], c['startedQuests'][id]
            if all(t['type'] == 'talkTo' or self.g.is_done(own, t) for t in q['tasks'].values()):
                for t in q['tasks'].values():
                    self.call('Quest', 'finishTask', [dict(metaId=id), t['_id']], quick=True)
                self.call('Quest', 'reward', [dict(metaId=id), []], tag='quest')
                self.closed[id] = CLOCK[0]
                return True
        for id, q in game.QUESTS.items():
            if id in c['startedQuests'] or id in c['finishedQuests'] or re.search(r'_20\d\d', id):
                continue
            if len(c['startedQuests']) >= 5 and not id.startswith(quests.RESCUE):
                continue
            wants = list(q['condition']['terms'].values())
            if all(self.level >= int(t['args']) if t['type'] == 'isPlayerReachedLevel' else t['args'].replace(',', '_') in self.g.map['areas'] if t['type'] == 'isAreaUnlocked'
                   else t['args'] in c['finishedQuests'] for t in wants):
                self.call('Quest', 'start', [dict(metaId=id)], quick=True)
                self.opened[id] = CLOCK[0]
                return True
        self.needed = set()
        state = False
        for id in sorted(c['startedQuests'], key=lambda k: self.opened[k]):
            self.task = id
            for t in game.QUESTS[id]['tasks'].values():
                if t['type'] != 'talkTo' and not self.g.is_done(c['startedQuests'][id], t) and not state:
                    state = self.pursue(game.QUESTS[id], t) == DID
        if state:
            return True
        self.task = 'land'                       # ground with a statue on it, as soon as its Smurf can be saved
        for id, q in game.QUESTS.items():
            if id.startswith(quests.RESCUE) and id not in c['finishedQuests'] and id not in c['startedQuests']:
                for t in q['condition']['terms'].values():
                    spot = t['args'].replace(',', '_')
                    if t['type'] == 'isAreaUnlocked' and spot not in self.g.map['areas'] and world.areas()[spot]['unlockLevel'] <= self.level:
                        if self.land(spot) == DID:
                            return True
        return False

    # --- the household ---
    def chores(self, left):
        if self.tired():
            return False
        for box, (service, _) in SERVICE.items():
            for p in self.g.map[box].values():
                if p['recipe'] and game.stamp(p['recipe']['finishDate']) <= time.time():
                    r = M[game.WORK[service][2]][p['recipe']['metaId']]
                    job = dict(_id=p['recipe']['_id'], metaId=r['_id'], workshopId=p['_id'])
                    self.call(service, 'finishCraft' if service == 'Craft' else 'finishWork', [job, self.roll(r['product']), 0], tag=box)
                    return True
        for h in self.g.map['houses'].values():
            meta = M['houseCollects'].get(str(h['level']))
            if h['buildStatus'] == game.FINISHED and time.time() - game.stamp(h['lastCollectDate']) >= meta['collectInterval']:
                self.call('House', 'collect', [h, self.roll(meta['collectDrop'])], tag='collect')
                return True
        for p in self.g.map['pets'].values():
            if time.time() - game.stamp(p['lastCollectDate']) >= M['pets'][p['metaId']]['collectInterval']:
                self.call('Pet', 'collect', [p, self.roll(M['pets'][p['metaId']]['collectDrop'])])
                return True
        return False

    def spare(self, left):
        """Nothing for a quest to do: plant, build the next house, upgrade one."""
        self.task = 'spare'
        for p in self.g.map['farmlands'].values():
            if p['recipe'] is None and M['farmingWorkshops'][p['metaId']]['size'] == '2x2':
                horizon = self.gap / 60 if left < 400 else left / 60 / 2
                r = max((r for k, r in M['farmingRecipes'].items() if r['workshopId'] == 'SmallPlot' and world.EARLIEST[k] <= self.level and (r['workDuration'] + r['waitDuration']) / 60 <= max(horizon, 1)),
                        key=lambda r: r['waitDuration'])
                if self.purse['blue'] > 2 * r['price']['blue']['amount'] and (left < 400 or self.purse['energy'] > 12):
                    self.call('Farmland', 'startWork', [self.thing(r['_id'], workshopId=p['_id']), None, None], tag='farming')
                    return True
        for h, meta in sorted(M['houses'].items(), key=lambda x: x[1]['unlockLevel']):
            own = next((x for x in self.g.map['houses'].values() if x['metaId'] == h), None)
            if not self.g.stone(re.sub('(Tree)?[Hh]ouse$', '', h)) and (own is None or own['level'] < len(meta['levels'])):
                if self.home(h, own['level'] + 1 if own else 1) == DID:
                    return True
        return self.purse['energy'] > 20 and self.weed()

    def live(self, days):
        while self.day() < days:
            end = CLOCK[0] + self.sit
            self.g.call('User', 'get', [])
            self.g.call('Map', 'get', ['Home'])
            while CLOCK[0] < end:
                left = end - CLOCK[0]
                if not (self.chores(left) or self.book() or self.spare(left)):
                    CLOCK[0] += 30
            self.daily.append((self.day(), self.level, dict(self.purse)))
            CLOCK[0] += self.gap - self.sit if len(self.daily) % 4 else self.gap - self.sit + 28800
        return self


def r_min(r, id):
    return max(1, sum(d['min'] for d in r['product'].get(id, {}).values()))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a[0] != '-']
    days, minutes, seed = (int(a) if i < len(args) and (a := args[i]) else d for i, d in enumerate((20, 80, 1)))
    random.seed(seed)
    p = Life(minutes).live(days)
    print(f'{"level":>6}{"day":>7}{"blue":>8}{"red":>7}{"smurfy":>8}')
    for lv, (day, c) in p.levels.items():
        if lv < 12 or lv % 2 == 0:
            print(f'{lv:6}{day:7.1f}{c["blue"]:8}{c["red"]:7}{c["smurfiness"]:8}')
    for c in ('blue', 'red', 'smurfiness', 'xp'):
        print(c, 'in:', ', '.join(f'{k[1]} {v}' for k, v in p.earned.most_common() if k[0] == c and v))
        print(c, 'out:', ', '.join(f'{k[1]} {-v}' for k, v in sorted(p.paid.items(), key=lambda x: x[1]) if k[0] == c and v))
    took = sorted(((p.closed.get(k, CLOCK[0]) - v) / 3600, k) for k, v in p.opened.items())
    print('longest open quests (hours):')
    for h, k in took[::-1][:40 if '-v' in sys.argv else 14]:
        print(f'  {k:16}{h:7.1f} {"" if k in p.closed else "STILL OPEN"}  {p.why[k].most_common(4)}')
    print('quests done:', len(p.closed), 'waited for blue:', p.broke.most_common(8))
