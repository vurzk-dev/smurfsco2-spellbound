"""Plays quest chains of data/gorevler.txt the way a player would, against the real server code:  python tools/play_quests.py [chain ...]
Everything a task needs is grown, dug, made or bought at the chain's own level; only waiting is skipped (and added up).  Nothing is given except money.
Shows for every quest what it takes: started jobs, energy, hours of work, blue spent and earned."""
import collections, os, random, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'server'))
import game, quests, world

M, KIND = game.META, {'farming': ('Farmland', 'farmlands', 'Farming'), 'crafting': ('Craft', 'workshops', 'Crafting'), 'mining': ('Mine', 'mines', 'Mining'), 'fishing': ('Pond', 'ponds', 'Fishing')}
RECIPES = {id: (kind, r) for kind in KIND for id, r in M[kind + 'Recipes'].items()}
LIMIT = 5000                 # jobs; more than that for one chain counts as stuck


game.Game.save = lambda self: None            # nothing is kept


class Player:
    def __init__(self, path, chain, level):
        self.g, self.n, self.chain = game.Game(path), 0, chain
        g, self.level = self.g, level
        for q in game.QUESTS:                        # whoever is at this point has every Smurf but Papa, and the chains before
            if q.startswith(quests.RESCUE) and q != quests.RESCUE + 'Papa':
                g.wake(q)
            if q.rsplit('_', 1)[0] != chain and q != quests.RESCUE + 'Papa':
                g.profile['counter']['finishedQuests'][q] = world.now()
        c = g.profile['currencies']
        c['xp'], g.profile['level'] = M['levelUps'][str(level)]['xpLimit'], level
        self.jobs = self.energy = self.minutes = self.spent = 0
        self.call('User', 'get', [])
        self.call('House', 'build', [self.thing('HandyHouse')])
        self.raise_house('HandyHouse', 1)

    def call(self, *a):
        c = self.g.profile['currencies']
        c.update(blue=10 ** 7, red=10 ** 6, smurfiness=10 ** 7, energy=200)
        self.g.profile['lastRechargeDate'] = world.now()
        r = self.g.call(*a)
        assert r is not False, a
        self.energy += 200 - min(200, c['energy'])
        self.spent += max(0, 10 ** 7 - c['blue'])
        return r

    def thing(self, meta, id=None, **kw):
        self.n += 1
        return dict(_id=id or f'n{self.n}', metaId=meta, x=30, y=30, isFlipped=False, **kw)

    def have(self, id):
        return self.g.profile['stash'].get(f'{world.kind_of(id)}#{id}', {}).get('amount', 0)

    def roll(self, drop):
        """What the client picks from a drop table (ItemUtils.pickItems)."""
        out = []
        for pack in drop.values():
            d, = random.choices(list(pack.values()), [x['odds'] for x in pack.values()])
            if d['targetType'] != 'empty':
                out.append(dict(targetType=d['targetType'], targetId=d['targetId'], amount=int(d['min'] + random.random() * (d['max'] - d['min']))))
        return out

    # --- getting things ---
    def need(self, table, path=()):
        wants = [c for c in (table or {}).values() if c['targetType'] in ('Resource', 'Decoration')]
        while any(self.have(c['targetId']) < c['amount'] for c in wants):          # making one can use up another
            for c in wants:
                self.get(c['targetId'], c['amount'], path)
                if self.jobs > LIMIT:
                    raise RuntimeError('takes forever')

    def get(self, id, n, path=()):
        if id in path:
            raise RuntimeError('circle: ' + ' < '.join((*path, id)))
        while self.have(id) < n:
            if id in M['decorations'] and id not in M['resources'] and world.EARLIEST.get(id) is None:
                self.call('User', 'buyItemToStash', [f'Decoration#{id}', '', None])
                continue
            ways = [r for k, (kind, r) in RECIPES.items() if id in r['product'] and id not in r.get('ingredients', {}) and world.EARLIEST[k] <= self.level]
            ways = [r for r in ways if not set(r.get('ingredients', {})) & set(path)]
            beds = [d for d in M['decorations'].values() if id in d['collectDrop'] and d['unlockLevel'] <= self.level]
            if ways:
                self.work(min(ways, key=lambda r: (r['workDuration'] + r['waitDuration']) * 1.0 + 60 * len(r.get('ingredients', {}))), (*path, id))
            elif beds:
                self.bed(min(beds, key=lambda d: d['collectInterval']))
            elif any(id in loot for loot in world.LITTER.values()):
                self.weed()
            else:
                raise RuntimeError(f'nowhere to get {id} at level {self.level}')

    def bed(self, meta):
        own = next((d for d in self.g.map['decorations'].values() if d['metaId'] == meta['_id']), None)
        if own is None:
            self.call('Decoration', 'build', [self.thing(meta['_id'])])
            return
        own['lastCollectDate'] = world.now(-10 ** 6)
        self.minutes += meta['collectInterval'] / 60
        self.call('Decoration', 'collect', [own, self.roll(meta['collectDrop'])])
        self.step()

    def weed(self):
        box = self.g.map['debrises']
        if not box:
            self.g.sprouted = 0
            self.call('Map', 'get', ['Home'])
        d = random.choice(list(box.values()))
        self.call('Debris', 'cut', [d, self.roll(M['debrises'][d['metaId']]['cutDrop'])])
        self.step()

    def step(self):
        self.jobs += 1
        if self.jobs > LIMIT:
            raise RuntimeError('takes forever')

    def raise_house(self, id, level):
        h = next((h for h in self.g.map['houses'].values() if h['metaId'] == id), None)
        if h is None:
            if M['houses'][id]['unlockLevel'] > self.level:
                raise RuntimeError(f'{id} opens at {M["houses"][id]["unlockLevel"]}')
            self.call('House', 'build', [t := self.thing(id)])
            h = self.g.map['houses'][t['_id']]
        while h['level'] < level:
            up = M['houses'][id]['levels'][str(h['level'] + 1)]
            if up['unlockLevel'] > self.level:
                raise RuntimeError(f"{id} {h['level'] + 1} opens at {up['unlockLevel']}")
            self.need(up['upgradeCost'], (f'{id}{h["level"] + 1}',))
            if h['buildStatus'] != game.FINISHED:
                self.call('House', 'gather', [h])
                while h['buildStatus'] != game.FINISHED:
                    self.call('House', 'buildStep', [h])
            else:
                self.call('House', 'upgrade', [h, []])

    def work(self, r, path=()):
        kind = RECIPES[r['_id']][0]
        service, box, name = KIND[kind]
        if world.EARLIEST[r['_id']] > self.level:
            raise RuntimeError(f"{r['_id']} opens at {world.EARLIEST[r['_id']]}")
        if r['unlockHouseId']:
            self.raise_house(r['unlockHouseId'], r['unlockHouseLevel'])
        place = next((p for p in self.g.map[box].values() if p['metaId'] == r['workshopId']), None)
        if place is None:
            self.call(service, 'build', [t := self.thing(r['workshopId'])])
            place = self.g.map[box][t['_id']]
        self.need({**{'p' + k: v for k, v in r['price'].items()}, **r.get('ingredients', {})}, path)
        job = self.thing(r['_id'], workshopId=place['_id'])
        self.call(service, 'startWork', [job, None, None])
        self.finish(service, place, job, r)

    def finish(self, service, place, job, r):
        place['recipe']['finishDate'] = world.now(-1)
        self.minutes += (r['workDuration'] + r['waitDuration']) / 60
        loot = self.roll(r['product'])
        self.call(service, 'finishCraft' if service == 'Craft' else 'finishWork', [job, loot, 0])
        self.step()

    # --- animals ---
    def beast(self, cure, only=None):
        kinds = [k for k in M['monsters'] if M['monsters'][k]['spawnConditions']['lv']['args'] and int(M['monsters'][k]['spawnConditions']['lv']['args']) <= self.level and only in (None, k)]
        if not kinds:
            raise RuntimeError(f'{only} does not come at level {self.level}')
        k = random.choice(kinds)
        if cure:                                   # the medicine first, as it has to be there in time
            self.need(M['monsters'][k]['cureCost'], (k,))
        potion = next((p for p in M['potions'].values() if p['buff']['arg0'] == k and p['unlockLevel'] <= self.level), None)
        if potion is None:
            raise RuntimeError('no bait for ' + k)
        self.call('User', 'buyItemToStash', [f"Potion#{potion['_id']}", '', None])
        self.call('Potion', 'consume', [dict(targetType='Potion', targetId=potion['_id'], amount=1)])
        house = next(iter(self.g.map['houses']))
        m = self.thing(k, occupiedHouseId=house, status='beatable')
        self.call('Monster', 'spawn', [m])
        meta = M['monsters'][k]
        for _ in range(meta['hp']):
            self.call('Monster', 'fight', [m, self.roll(meta['fightDrop']), None])
        if cure:
            self.call('Monster', 'cure', [m, self.roll(meta['cureDrop'])])
        self.step()

    def wonder(self, id, level):
        meta, own = M['wonders'][id], next((w for w in self.g.map['wonders'].values() if w['metaId'] == id), None)
        if own is None:
            self.call('Wonder', 'build', [t := self.thing(id)])
            own = self.g.map['wonders'][t['_id']]
        while own['level'] < level:
            self.need(meta['levels'][str(own['level'] + 1)]['upgradeCost'], (id,))
            if own['level']:
                self.g.next_stage(M, id, collections.defaultdict(str), pay=True)
            else:
                self.call('Wonder', 'gather', [own])
                self.call('Wonder', 'complete', [own])

    # --- quests ---
    def do(self, q, t):
        own, a, n = self.g.profile['counter']['startedQuests'][q['_id']], t['args'].split(','), int(t['targetValue'] or 1)
        open_ = lambda: not self.g.is_done(own, t)
        while open_():
            if t['type'] == 'talkTo':
                assert a[1] in game.BOOK.talks and not self.g.stone(a[0]), a
                break
            elif t['type'] == 'getCounter':
                if a[0] == 'DefeatMonsterAction':
                    self.beast(False)
                elif a[0] == 'CureMonsterAction':
                    self.beast(True)
                elif a[0] == 'FinishWorkOnSafariAction':
                    camp = next(iter(self.g.map['camps'].values()), None)
                    if camp is None:
                        raise RuntimeError('no camp')
                    z = min((z for z in M['zones'].values() if z['workshopId'] == camp['metaId'] and z['unlockLevel'] <= self.level), key=lambda z: z['waitDuration'])
                    job = self.thing(z['_id'], workshopId=camp['_id'])
                    self.call('Exploration', 'startWork', [job, None, None])
                    self.finish('Exploration', camp, job, z)
                elif a[0] == 'FinishVisitNeighborAction':
                    who, n = next(x for x in self.g.profile['neighbors'].items() if x[1]['type'] == 'npc')
                    n['energy'] = 5                               # the next morning
                    for _ in range(5):
                        self.call('Neighbor', 'helpNeighbor', [who, {}, [], 'Water', None])
                    self.call('Neighbor', 'finishVisit', [who, []])
                elif a[0] == 'PrayWonderAction':
                    w = next(iter(self.g.map['wonders'].values()))
                    w['lastPrayDate'] = world.now(-10 ** 6)
                    self.call('Wonder', 'pray', [w, self.roll(M['wonders'][w['metaId']]['levels'][str(w['level'])]['prayDrop'])])
                elif a[0] == 'ClearDebrisAction':
                    self.weed()
                elif a[0] == 'CollectHouseAction':
                    h = next(iter(self.g.map['houses'].values()))
                    h['lastCollectDate'] = world.now(-10 ** 6)
                    self.call('House', 'collect', [h, []])
                    self.step()
                elif a[0] == 'UnlockMapAreaAction':
                    land = [x for x in world.areas().values() if x['_id'] not in self.g.map['areas'] and x['unlockLevel'] <= self.level]
                    if not land:
                        raise RuntimeError('no land to free')
                    self.call('Map', 'unlockArea', [min(land, key=lambda x: x['unlockLevel'])])
                elif len(a) == 2:
                    self.work(RECIPES[a[1]][1])
                else:
                    raise RuntimeError('cannot play ' + t['args'])
            elif t['type'] == 'getBuildingAmount':
                table = game.BOOK.place(a[1])
                if M[table][a[1]]['unlockLevel'] > self.level:
                    raise RuntimeError(f"{a[1]} opens at {M[table][a[1]]['unlockLevel']}")
                if table == 'houses':
                    self.raise_house(a[1], 1)
                    continue
                if table == 'wonders':
                    self.wonder(a[1], 1)
                    continue
                service = {'decorations': 'Decoration', 'barns': 'Barn', 'camps': 'Exploration', 'farmingWorkshops': 'Farmland', 'craftingWorkshops': 'Craft', 'miningWorkshops': 'Mine', 'fishingWorkshops': 'Pond'}[table]
                self.need(M[table][a[1]]['price'])
                self.call(service, 'build', [self.thing(a[1], id=a[1] if table == 'camps' else None)])
            elif t['type'] == 'hasWonderAtLevel':
                self.wonder(a[0], int(a[1]))
            elif t['type'] == 'hasHouseAtLevel':
                self.raise_house(a[0], int(a[1]))
            elif t['type'] == 'getPetAmount':
                self.beast(True, a[0])
            elif t['type'] == 'getCollectableAmount':
                # the best odds for the time
                odds = lambda r: r['product'][a[0]][a[0]]['odds'] / (r['workDuration'] + r['waitDuration'] + 240)
                self.work(max((r for k, (_, r) in RECIPES.items() if a[0] in r['product'] and world.EARLIEST[k] <= self.level), key=odds))
            elif t['type'] in ('collectAndRemove', 'getStashedItemAmount'):
                self.get(a[1], n)
            elif t['type'] == 'isPlayerReachedLevel':
                self.level = self.g.profile['level'] = int(a[0])
            else:
                raise RuntimeError('cannot play ' + t['type'])
        self.call('Quest', 'finishTask', [q, t['_id']])

    def play(self, id):
        q = game.QUESTS[id]
        before = (self.jobs, self.energy, self.minutes, self.spent)
        for t in q['condition']['terms'].values():
            ok = (t['args'] in self.g.profile['counter']['finishedQuests'] if t['type'] == 'isQuestFinished' else self.level >= int(t['args']) if t['type'] == 'isPlayerReachedLevel' else True)
            assert ok, (id, 'does not open:', t['args'])
        sent = dict(_id=id, metaId=id, tasks={t: 0 for t in q['tasks']})
        self.call('Quest', 'start', [sent])
        for t in q['tasks'].values():
            self.do(sent, t)
        self.call('Quest', 'finish', [sent])
        self.call('Quest', 'reward', [sent, []])
        assert id in self.g.profile['counter']['finishedQuests']
        return [b - a for a, b in zip(before, (self.jobs, self.energy, self.minutes, self.spent))]


def run(chain, seed=0):
    random.seed(seed)
    ids = sorted((q for q in game.QUESTS if q.rsplit('_', 1)[0] == chain), key=lambda q: int(q.rsplit('_', 1)[1]))
    level = int(game.QUESTS[ids[0]]['condition']['terms']['lv_ok']['args'])
    with tempfile.TemporaryDirectory() as tmp:
        p, out = Player(os.path.join(tmp, 'p.json'), chain, level), []
        for id in ids:
            try:
                out.append((id, p.play(id)))
            except (RuntimeError, ValueError, AssertionError, KeyError) as e:
                out.append((id, f'STUCK: {type(e).__name__} {e}'))
                break
        return out


if __name__ == '__main__':
    import statistics
    heads = [h for h, _ in world.table('gorevler.txt')]
    chosen, failed = [a for a in sys.argv[1:] if a[0] != '-'] or [h[0] for h in heads], 0
    print(f"{'quest':16}{'jobs':>6}{'energy':>8}{'hours':>8}{'blue':>8}   middle of 15 games")
    for chain in chosen:
        runs = [run(chain, s) for s in range(15)]
        bad = next((r[-1] for r in runs if isinstance(r[-1][1], str)), None)
        for i in range(min(map(len, runs)) - bool(bad)):
            mid = [statistics.median(r[i][1][k] for r in runs) for k in range(4)]
            print(f'{runs[0][i][0]:16}{mid[0]:6.0f}{mid[1]:8.0f}{mid[2] / 60:8.1f}{mid[3]:8.0f}')
        if bad:
            failed += 1
            print(f'{bad[0]:16} {bad[1]}')
    sys.exit(bool(failed))
