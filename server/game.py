"""Rules and the save file. The client animates an action first and then reports it; here it is paid for, applied and stored."""
import datetime, json, math, os, random, re, time
import company, neighbors, quests, stars, wonders, world
from amf import Obj

META = world.metadata()
BOOK, QUESTS = None, {}                 # today's quests and events; every quest offered since the server started
KINDS = {'House': 'houses', 'Decoration': 'decorations', 'Debris': 'debrises', 'Barn': 'barns'}  # service -> map container
# service -> map container, places and recipes in META, item type; here somebody works on something until it is done
WORK = {'Farmland': ('farmlands', 'farmingWorkshops', 'farmingRecipes', 'Farming'), 'Craft': ('workshops', 'craftingWorkshops', 'craftingRecipes', 'Crafting'),
        'Mine': ('mines', 'miningWorkshops', 'miningRecipes', 'Mining'), 'Pond': ('ponds', 'fishingWorkshops', 'fishingRecipes', 'Fishing'),
        'Exploration': ('camps', 'camps', 'zones', 'Exploration')}
ITEMS = {'House': 'houses', 'Decoration': 'decorations', 'Resource': 'resources', 'Barn': 'barns', 'Pet': 'pets', 'Potion': 'potions', 'Camp': 'camps', 'Wonder': 'wonders',
         **{w[3] + '_Workshop': w[1] for w in WORK.values()}}  # item type -> META
EARLY = 5                               # seconds of clock difference forgiven when something is collected
CROWD = 40                              # more cursed animals than any village can have
SPROUT_EVERY, SPROUTS = 600, 20         # one new weed every ten minutes, until there are twenty
PLACED, GATHERED, BUILT, FINISHED = range(4)


def refresh():
    """Puts today's quests and events into META; says whether anything changed."""
    global BOOK
    if BOOK and BOOK.day == datetime.date.today():
        return False
    company.turn(META)
    old, BOOK = BOOK, quests.Book(META)
    for lg, said in (old.texts.items() if old else ()):       # a quest taken yesterday still needs its words
        BOOK.texts[lg] = {**said, **BOOK.texts[lg]}
    QUESTS.update(BOOK.quests)
    META.update(quests=BOOK.quests, questChains=BOOK.chains, events=BOOK.events, tutorials=BOOK.talks)
    return True


refresh()


stamp = world.then


def pack(v):
    if isinstance(v, dict):
        d = {k: pack(x) for k, x in v.items()}
        return {'@': v.alias, **d} if getattr(v, 'alias', '') else d
    return [pack(x) for x in v] if isinstance(v, (list, tuple)) else v


def unpack(d):
    return Obj(d.pop('@'), **d) if '@' in d else d


class Game(company.Company, wonders.Wonders, neighbors.Neighbors, stars.Stars):
    def __init__(self, path):
        self.path, self.name = path, ''
        self.news = []                            # what the client has to be told: something happened outside of the game window
        self.helped = ''                          # the last day the neighbours asked for help
        if os.path.exists(path):
            with open(path, encoding='utf8') as f:
                d = json.load(f, object_hook=unpack)
            self.name = d.get('name', '')
            self.profile, self.map, self.scales, self.sprouted = d['profile'], d['map'], d.get('scales', {}), d.get('sprouted', 0)
            self.spun, self.wishes = d.get('spun', ''), d.get('wishes', {})
            self.helped = d.get('helped', '')
            if d.get('land', 60) < world.SIZE:
                world.widen(self.map)
            here = {n['metaId'] for n in self.map['npcs'].values()}      # villages saved before everyone had a job
            self.map['npcs'].update({f'{k}_': v for k, v in world.villagers().items() if v['metaId'] not in here and not v.update(_id=f'{k}_')})
            if not d.get('story'):
                self.join_story()
            if d.get('story', 0) < 2:             # founded before the story began in a lone clearing: what that beginning teaches is behind it
                done = self.profile['counter']['finishedQuests']
                done.update({q: world.now() for q in QUESTS if q.startswith(quests.BEGIN[:1 if not done else 2])})
            if d.get('story', 0) < 3:
                self.lay_square()
                for t in self.map['decorations'].values():        # flower beds from before they yielded anything; without a date a click on one fails
                    if META['decorations'][t['metaId']]['collectInterval']:
                        t.setdefault('lastCollectDate', world.now(-86400))
        else:
            self.profile, self.map, self.scales, self.sprouted = world.new_profile('player'), world.new_map(), {}, time.time()
            self.spun, self.wishes = '', {}       # the day of the last turn of the wheel; what the Smurfs ask for today
        self.count_shards()

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + '.tmp', 'w', encoding='utf8') as f:
            json.dump({'name': self.name, 'story': 3, 'land': world.SIZE, 'profile': pack(self.profile), 'map': pack(self.map), 'scales': self.scales, 'sprouted': self.sprouted, 'spun': self.spun, 'wishes': pack(self.wishes), 'helped': self.helped}, f, ensure_ascii=False)
        os.replace(self.path + '.tmp', self.path)

    # --- the spell ---
    def join_story(self):
        """A village from before the story: untouched ones start it from the beginning, in the others only Papa is still stone."""
        done = self.profile['counter']['finishedQuests']
        fresh = not done and self.profile['level'] == 1
        for n in self.map['npcs'].values():
            n['isCursed'] = fresh or n['metaId'] == 'Papa'
            if n['isCursed']:
                n['x'], n['y'] = world.STOOD[n['metaId']]
            else:
                done[quests.RESCUE + n['metaId']] = world.now()

    def lay_square(self):
        """Villages founded before the square belonged to the start get it too, under Papa Smurf if he is still stone. Nothing of the player's is moved."""
        box, statue = self.map['decorations'], next(n for n in self.map['npcs'].values() if n['metaId'] == 'Papa')
        square = next((d for d in box.values() if d['metaId'] == 'PapaSquare'), None)
        if square is None:
            if any(k == 'Decoration#PapaSquare' for k in self.profile['stash']):
                return
            full = self.taken(0) | {(n['x'], n['y']) for n in self.map['npcs'].values() if n['isCursed'] and n is not statue}
            land = {(x, y) for a in self.map['areas'].values() for x in range(int(a['x']) * 10, int(a['x']) * 10 + 10) for y in range(int(a['y']) * 10, int(a['y']) * 10 + 10)} - full
            fits = [(x, y) for x, y in land if all((x + i, y + j) in land for i in range(8) for j in range(8))]
            if not fits:
                self.add('Decoration', 'PapaSquare', 1)
                return
            x, y = min(fits, key=lambda p: abs(p[0] + world.SQUARE - statue['x']) + abs(p[1] + world.SQUARE - statue['y']))
            square = box['square'] = world.piece('Decoration', 'square', 'PapaSquare', x, y, False)
        if statue['isCursed']:
            statue.update(x=square['x'] + world.SQUARE, y=square['y'] + world.SQUARE)

    def stone(self, npc):
        return any(n['isCursed'] for n in self.map['npcs'].values() if n['metaId'] == npc)

    def wake(self, quest):
        """The client turns him back by itself when the quest is done and does not report it."""
        for n in self.map['npcs'].values():
            if quest == quests.RESCUE + n['metaId']:
                n['isCursed'] = False

    def unbury(self):
        """Statues cannot be moved by hand, so one that was built over steps aside."""
        statues, taken = [n for n in self.map['npcs'].values() if n['isCursed']], self.taken(0, flat=False)
        for n in statues:
            if (n['x'], n['y']) in taken:
                free = self.free(taken | {(o['x'], o['y']) for o in statues})
                if free:
                    n['x'], n['y'] = min(free, key=lambda p: (p[0] - n['x']) ** 2 + (p[1] - n['y']) ** 2)

    def rename(self, name):
        self.name = self.profile['name'] = name
        for n in self.profile['neighbors'].values():
            if n['type'] == 'self':
                n.update(name=name, firstName=name)
        self.save()

    # --- money ---
    def recharge(self):
        """Energy grows by one every interval while below the level's limit."""
        c, p, step = self.profile['currencies'], self.profile, META['config']['energyRechargeInterval']
        limit = META['levelUps'][str(p['level'])]['energyLimit']
        last = stamp(p['lastRechargeDate'])
        gained = int(max(0, time.time() - last) // step)
        if c['energy'] >= limit:
            p['lastRechargeDate'] = world.now()
        elif gained:
            c['energy'] = min(limit, c['energy'] + gained)
            p['lastRechargeDate'] = world.now(last + gained * step - time.time())

    def add(self, kind, id, n):
        if kind == 'Currency':
            c = self.profile['currencies']
            if c.get(id, 0) + n < 0:
                raise ValueError(f'not enough {id}: has {c.get(id, 0)}, needs {-n}')
            c[id] = c.get(id, 0) + n
        elif kind.lower() == 'credit':
            if self.profile['ubiCredit'] + n < 0:
                raise ValueError('not enough gems')
            self.profile['ubiCredit'] += n
        elif kind in ('Collectable', 'Shard'):
            box = self.profile[kind.lower() + 's']
            box[id] = box.get(id, 0) + n
        elif kind != 'empty':
            key, stash = f'{kind}#{id}', self.profile['stash']
            have = stash[key]['amount'] if key in stash else 0
            if have + n < 0:
                raise ValueError(f'{key} is not in the stash')
            if have + n:
                stash[key] = Obj('Smurf.Vo.User.Item', _id=key, targetType=kind, targetId=id, amount=have + n)
            else:
                stash.pop(key, None)

    def pay(self, table):
        rows = list((table or {}).values())
        c = self.profile['currencies']
        short = [r['targetId'] for r in rows if r['targetType'] == 'Currency' and c.get(r['targetId'], 0) < r['amount']]
        stash = self.profile['stash']
        short += [r['targetId'] for r in rows if r['targetType'] not in ('Currency', 'credit') and stash.get(f"{r['targetType']}#{r['targetId']}", {}).get('amount', 0) < r['amount']]
        if short:
            raise ValueError('not enough ' + ', '.join(short))
        for r in rows:
            self.add(r['targetType'], r['targetId'], -r['amount'])
            if r['targetId'] == 'energy':      # the client grants one experience per energy cost (CostValidator.getXpFromCost)
                self.add('Currency', 'xp', 1)

    def earn(self, items):
        for it in (items.values() if isinstance(items, dict) else items or []):
            self.add(it['targetType'], it['targetId'], int(it['amount']))

    # --- things on the map ---
    def put(self, kind, sent, ripe=False):
        meta = META[KINDS[kind]][sent['metaId']]
        t = Obj('Smurf.Vo.User.Tile.' + kind, _id=sent['_id'], metaId=meta['_id'], type=kind, x=sent['x'], y=sent['y'],
                isFlipped=bool(sent.get('isFlipped')), isCursed=False)
        if kind == 'Barn' and sum(b['metaId'] == meta['_id'] for b in self.map['barns'].values()) >= meta['limit']:
            raise ValueError('no room for another ' + meta['_id'])
        if kind == 'House':
            t.update(buildStatus=PLACED, level=0, currentStep=0, bonuses={}, hired={}, lastCollectDate=world.now())
        elif meta.get('collectInterval'):                 # as in the client: a bought flower bed is in bloom, one from the chest has to grow again
            t['lastCollectDate'] = world.now(-meta['collectInterval'] if ripe else 0)
        self.map[KINDS[kind]][t['_id']] = t

    def tile_action(self, kind, method, a):
        sent, box = a[0], self.map[KINDS[kind]]
        if method == 'build':
            if sent['_id'] in box:
                raise ValueError(sent['_id'] + ' already exists')
            self.pay(META[KINDS[kind]][sent['metaId']]['price'])
            self.put(kind, sent, ripe=True)
        elif method == 'place':
            self.add(kind, sent['metaId'], -1)
            self.put(kind, sent)
        elif method in ('move', 'flip'):
            box[sent['_id']].update(x=sent['x'], y=sent['y'], isFlipped=bool(sent.get('isFlipped')))
        elif method == 'stash':
            self.add(kind, box.pop(sent['_id'])['metaId'], 1)
        elif method == 'sell':
            self.earn(META[KINDS[kind]][box.pop(sent['_id'])['metaId']]['sellPrice'])
        elif kind == 'Debris' and method in ('cut', 'cutDebris', 'clear'):
            t = box.get(sent['_id'])
            if t:
                meta = META['debrises'][t['metaId']]
                if method != 'clear':
                    self.pay(meta['cutCost'])
                    self.earn(a[1])
                    t['currentStep'] += 1
                if method == 'clear' or t['currentStep'] >= meta['hp']:
                    del box[t['_id']]
                    self.count('ClearDebrisAction')
        elif kind == 'Decoration' and method == 'collect':        # flower beds, sand plots, water
            t, meta = box[sent['_id']], META['decorations'][sent['metaId']]
            last = t.get('lastCollectDate')
            if not meta['collectDrop'] or last and time.time() - stamp(last) < meta['collectInterval'] - EARLY:
                raise ValueError(f"nothing to collect from {t['metaId']} yet")
            self.pay(meta['collectCost'])
            self.earn(a[1])
            t['lastCollectDate'] = world.now()
        elif kind == 'House':
            return self.house_action(box[sent['_id']], method, a)
        else:
            return False
        if kind == 'Barn':
            self.count_stalls()
        return True

    def sprout(self):
        """Weeds and twigs grow back while a village has few of them, or quests about clearing up could never be finished."""
        box, due = self.map['debrises'], int((time.time() - self.sprouted) // SPROUT_EVERY)
        if due < 1:
            return
        self.sprouted = time.time()
        free = self.free(self.taken(1) | {(n['x'], n['y']) for n in self.map['npcs'].values() if n['isCursed']})
        for i, (x, y) in enumerate(random.sample(free, min(len(free), due, max(0, SPROUTS - len(box))))):
            id, kind = f's{int(self.sprouted)}_{i}', random.choice(world.DEBRIS)
            box[id] = Obj('Smurf.Vo.User.Tile.Debris', _id=id, metaId=kind, type='Debris', x=x, y=y, isFlipped=False, isCursed=False, currentStep=0)
        self.save()

    def taken(self, margin, flat=True):
        """Every tile something stands on, and those around it."""
        taken = set()
        for name, tables in (('debrises', 'debrises'), ('houses', 'houses'), ('decorations', 'decorations'), ('barns', 'barns'), ('wonders', 'wonders'), *((w[0], w[1]) for w in WORK.values())):
            for t in self.map[name].values():
                if not flat and META[tables][t['metaId']]['collisionCode'] == 2:       # squares and paths: a statue may stand on them
                    continue
                n = META[tables][t['metaId']]['gridEntity']['rows']
                taken |= {(x, y) for x in range(int(t['x']) - margin, int(t['x']) + n + margin) for y in range(int(t['y']) - margin, int(t['y']) + n + margin)}
        return taken

    def free(self, taken):
        return [(x, y) for a in self.map['areas'].values() for x in range(int(a['x']) * 10 + 1, int(a['x']) * 10 + 9)
                for y in range(int(a['y']) * 10 + 1, int(a['y']) * 10 + 9) if (x, y) not in taken]

    def house_action(self, h, method, a):
        meta = META['houses'][h['metaId']]
        if method == 'gather' and h['buildStatus'] == PLACED:
            self.pay(meta['levels']['1']['upgradeCost'])
            h['buildStatus'] = GATHERED
        elif method == 'buildStep' and h['buildStatus'] == GATHERED:
            self.pay(meta['stepCost'])
            h['currentStep'] += 1
            if h['currentStep'] >= meta['stepAmount']:
                h.update(buildStatus=FINISHED, level=1, lastCollectDate=world.now(-86400))
        elif method == 'upgrade' and h['buildStatus'] == FINISHED:
            self.pay(meta['levels'][str(h['level'] + 1)]['upgradeCost'])
            h.update(level=h['level'] + 1, lastCollectDate=world.now(-86400))
            self.earn(a[1])
        elif method == 'collect' and h['buildStatus'] == FINISHED:
            self.pay(META['houseCollects'][str(h['level'])]['collectCost'])
            self.earn(a[1])
            h['lastCollectDate'] = world.now()
            self.count('CollectHouseAction')
        else:
            return False
        return True

    # --- fields, workshops, mines, ponds ---
    def work_action(self, service, method, a):
        box, places, recipes, kind = WORK[service]
        box, item, sent = self.map[box], 'Camp' if service == 'Exploration' else kind + '_Workshop', a[0]
        if method in ('build', 'place'):
            if sent['_id'] in box:
                raise ValueError(sent['_id'] + ' already exists')
            meta = META[places][sent['metaId']]
            self.pay(meta['price']) if method == 'build' else self.add(item, meta['_id'], -1)
            box[sent['_id']] = Obj(f'Smurf.Vo.User.Industry.{kind}.Workshop', _id=sent['_id'], metaId=meta['_id'], type=item, x=sent['x'], y=sent['y'],
                                   isFlipped=bool(sent.get('isFlipped')), isCursed=False, recipe=None)
            if service == 'Exploration':
                box[sent['_id']].update(buildStatus=FINISHED, hired={})
            return True
        if method in ('move', 'flip'):
            box[sent['_id']].update(x=sent['x'], y=sent['y'], isFlipped=bool(sent.get('isFlipped')))
            return True
        if method in ('stash', 'sell'):
            if box[sent['_id']]['recipe']:
                raise ValueError('somebody is still working there')
            meta = META[places][box.pop(sent['_id'])['metaId']]
            self.add(item, meta['_id'], 1) if method == 'stash' else self.earn(meta['sellPrice'])
            return True
        if method == 'recipeLevelUp':
            done, meta = self.profile['counter'], META[recipes][sent['metaId']]
            star = done['craftLevel'].get(meta['_id'], 0) + 1
            if done['crafts'].get(meta['_id'], 0) < meta['levels'][str(star)]:
                raise ValueError('not made often enough')
            done['craftLevel'][meta['_id']] = star
            self.earn(a[1])
            return True
        place = box[sent['workshopId']]                  # the rest is about the thing being grown or made
        now, work = place['recipe'], META[recipes][(place['recipe'] or sent)['metaId']]
        if method == 'startWork':
            if now:
                raise ValueError('busy')
            if work['workshopId'] != place['metaId']:
                raise ValueError(f"{work['_id']} is not made in {place['metaId']}")
            if self.stone(META[places][place['metaId']]['npcId']):
                raise ValueError('whoever works here is still stone')
            self.pay({**work['price'], **{f'i_{k}': v for k, v in work.get('ingredients', {}).items()}})
            faster = self.scales[place['_id']] = quests.scales(a[2] if len(a) > 2 else None)       # this week's event, when it speeds this up
            time_needed = work['workDuration'] * faster.get(kind, 1) + work['waitDuration'] * faster.get(kind + '_Wait', 1)
            place['recipe'] = Obj(f'Smurf.Vo.User.Industry.{kind}.Recipe', _id=sent['_id'], metaId=work['_id'], workshopId=place['_id'], x=0, y=0,
                                  isFlipped=bool(sent.get('isFlipped')), isCursed=False, finishDate=world.now(time_needed))
        elif method == 'speedUp' and now:
            step = META['cropSpeedUps' if service == 'Farmland' and work['size'] == '2x2' else 'speedUps'][str(int(a[1]))]
            self.pay({'key': dict(targetType='credit', targetId='credit', amount=step['ubiCredit'])} if a[2] else step['price'])
            left = stamp(now['finishDate']) - time.time()
            growing = work['waitDuration'] * self.scales.get(place['_id'], {}).get(kind + '_Wait', 1)
            tending = left - growing        # big fields: first the farmer is sent off, then the growing can be hurried
            now['finishDate'] = world.now(growing if service == 'Farmland' and len(a) > 3 and a[3] is False and tending > 0 else 0)
        elif method in ('finishWork', 'finishCraft') and now:
            if stamp(now['finishDate']) - time.time() > EARLY:
                raise ValueError(f"{work['_id']} is not ready before {now['finishDate']}")
            self.pay(work['harvestCost'])
            self.earn(a[1])
            place['recipe'] = None
            self.count({'Farmland': 'HarvestAction', 'Craft': 'FinishCraftAction', 'Mine': 'FinishMiningAction', 'Pond': 'FinishFishingAction', 'Exploration': 'FinishWorkOnSafariAction'}[service], work['_id'])
            if service == 'Craft':
                done = self.profile['counter']['crafts']
                done[work['_id']] = done.get(work['_id'], 0) + 1
        else:
            return False
        return True

    def price_of_unlock(self, kind, id):
        """Gems for opening a recipe or good early: one for every level that is missing."""
        for w in WORK.values():
            if kind == w[3] + '_Recipe' and kind != 'Farming_Recipe':
                r = META[w[2]][id]
                return max(1, r['unlockHouseLevel'] - max([h['level'] for h in self.map['houses'].values() if h['metaId'] == r['unlockHouseId']], default=0))
        table = META['farmingRecipes' if kind == 'Farming_Recipe' else ITEMS[kind]]
        return max(1, table[id].get('unlockLevel', 1) - self.profile['level'])

    # --- player ---
    def user_action(self, method, a):
        p = self.profile
        if method == 'get':
            p.update(serverDate=world.now(), currentTutorialId='')        # anything else hides the event icons
            refresh()
            self.tidy()
            self.meet()
            for id in META['collectionThemes']:
                p['collections'].setdefault(id, Obj('Smurf.Vo.User.Collection.Theme', _id=id, points=0, rewards={}))
            if self.spun != str(datetime.date.today()):
                p['counter']['lastLotteryId'] = 0             # the first turn of every day is free
            return p
        if method == 'getUpdate':
            news, self.news = self.news, []
            return news
        if method == 'levelUp':
            xp, levels = p['currencies']['xp'], META['levelUps']
            reached = max(int(k) for k, v in levels.items() if v['xpLimit'] <= xp)
            if reached > p['level']:
                p['level'] = reached
                p['currencies']['energy'] = levels[str(p['level'])]['energyLimit']
                p['lastRechargeDate'] = world.now()
                self.earn(a[0] if a else [])
        elif method == 'socialLevelUp':
            if META['socialLevelUps'][str(p['socialLevel'] + 1)]['xpLimit'] <= p['currencies'].get('socialXp', 0):
                p['socialLevel'] += 1
                self.earn(a[0] if a else [])
        elif method == 'sellStashItem':
            it = a[0]
            meta = META[ITEMS[it['targetType']]][it['targetId']]
            self.add(it['targetType'], it['targetId'], -it['amount'])
            self.add('Currency', 'blue', meta['sellPrice']['blue']['amount'] * it['amount'])
        elif method == 'buyItemToStash':
            g = META['specialGoods'].get(a[0]) or META['shopGoods'][a[0]]
            if a[0] in META['specialGoods']:        # the offer in the level-up window
                self.add('credit', 'credit', -g['ubiCredit'])
            else:
                self.pay(META[ITEMS[g['targetType']]][g['targetId']]['price'])
            self.add(g['targetType'], g['targetId'], 1)
        elif method in ('switchAvatar', 'chooseAvatar'):
            id = a[0] if isinstance(a[0], str) else a[0]['_id']
            if id not in p['avatarClothes']:
                self.pay(META['avatars'][id]['price'])
                p['avatarClothes'][id] = 1
            p['avatar']['metaId'] = id
        elif method == 'unlock':
            key = f"{a[0]['targetType']}#{a[0]['targetId']}"
            if key not in p['unlock']:
                self.add('credit', 'credit', -self.price_of_unlock(a[0]['targetType'], a[0]['targetId']))
                p['unlock'][key] = Obj('Smurf.Vo.User.Unlock', _id=key, targetType=a[0]['targetType'], targetId=a[0]['targetId'])
        elif method == 'spin':
            return self.spin()
        elif method == 'changeTutorial':
            return True                           # there is no tutorial; the quests of Papa Smurf do its job
        elif method == 'updateOptions':
            for k in ('isPlayingSound', 'isDisplayNews', 'zoomRate'):
                if a and a[0].get(k) is not None:
                    p[k] = a[0][k]
        else:
            return False
        return True

    def unlock_area(self, sent):
        if sent['_id'] not in self.map['areas']:
            area = world.areas()[sent['_id']]
            self.pay(area['unlockCost'])
            area.update(isCursed=False, level=0)
            self.map['areas'][area['_id']] = area
            for t in world.wilds(area['x'], area['y']):             # from now on these things are the player's
                t['isCursed'] = False
                self.map[KINDS[t['type']]][t['_id']] = t
            self.count('UnlockMapAreaAction')
        return True

    # --- animals ---
    def count_stalls(self):
        """How many places there are for animals, and how many of them are taken."""
        self.map['supplyLimit'] = META['config']['supplyLimit'] + sum(META['barns'][b['metaId']]['supply'] for b in self.map['barns'].values())
        self.map['engagedSupply'] = sum(META['pets'][p['metaId']]['requiredSupply'] for p in self.map['pets'].values())

    def keep(self, id, meta, x, y, waited=0):
        self.map['pets'][id] = Obj('Smurf.Vo.User.Creature.Pet', _id=id, metaId=meta, type='Pet', x=x, y=y, isFlipped=False, isCursed=False, lastCollectDate=world.now(-waited))

    def monster_action(self, method, a):
        box, sent = self.map['monsters'], a[0]
        if method == 'spawn':
            if len(box) < CROWD:              # the client decides who comes; one it has shown and we do not know could not be fought
                box[sent['_id']] = Obj('Smurf.Vo.User.Creature.Monster', _id=sent['_id'], metaId=sent['metaId'], type='Monster', x=sent['x'], y=sent['y'], isFlipped=False, isCursed=True,
                                       hp=META['monsters'][sent['metaId']]['hp'], status=sent.get('status') or 'beatable', occupiedHouseId=sent.get('occupiedHouseId'),
                                       occupyDate=world.now(), defeatedDate=None)
            return True
        m = box.get(sent['_id'])
        if m is None:
            return method in ('move', 'escape')           # it is gone already
        meta = META['monsters'][m['metaId']]
        if method == 'move':
            m.update(x=sent['x'], y=sent['y'])
        elif method == 'escape':
            del box[m['_id']]
        elif method == 'fight' and m['hp'] > 0:
            brew = a[2] if len(a) > 2 else None
            if not (brew and self.sip(brew if isinstance(brew, str) else brew['_id'])):
                self.pay(meta['fightCost'])
            self.earn(a[1])
            m['hp'] -= 1
            if not m['hp']:
                m.update(defeatedDate=world.now())
                self.count('DefeatMonsterAction', m['metaId'])
        elif method == 'cure' and not m['hp']:
            if self.stone(META['config']['curerNpcId']):
                raise ValueError('whoever cures animals is still stone')
            self.pay(meta['cureCost'])
            self.earn(a[1])
            del box[m['_id']]
            self.count('CureMonsterAction', m['metaId'])
            if META['pets'].get(m['metaId'], {}).get('canTame'):
                self.keep(m['_id'], m['metaId'], sent['x'], sent['y'])
                self.count_stalls()                       # when the stalls are full, the client sends it to the chest next
        else:
            return False
        return True

    def flee(self):
        """Beaten animals nobody cured are gone, and so are those whose house is."""
        for id, m in list(self.map['monsters'].items()):
            late = m['defeatedDate'] and time.time() - stamp(m['defeatedDate']) > META['monsters'][m['metaId']]['waitCureDuration']
            if late or m['occupiedHouseId'] and m['occupiedHouseId'] not in self.map['houses']:
                del self.map['monsters'][id]

    def pet_action(self, method, a):
        box, sent = self.map['pets'], a[0]
        if method in ('build', 'place'):
            meta = META['pets'][sent['metaId']]
            if sent['_id'] in box:
                raise ValueError(sent['_id'] + ' already exists')
            if self.map['engagedSupply'] + meta['requiredSupply'] > self.map['supplyLimit']:
                raise ValueError('the barns are full')
            if method == 'place':
                self.add('Pet', meta['_id'], -1)
            elif not meta['price']:
                raise ValueError('not for sale')
            else:
                self.pay(meta['price'])
            self.keep(sent['_id'], meta['_id'], sent['x'], sent['y'], meta['collectInterval'] if method == 'build' else 0)
        elif method == 'collect':
            p, meta = box[sent['_id']], META['pets'][sent['metaId']]
            if time.time() - stamp(p['lastCollectDate']) < meta['collectInterval'] - EARLY:
                raise ValueError(f"{p['metaId']} has nothing yet")
            self.pay(meta['collectCost'])
            self.earn(a[1])
            p['lastCollectDate'] = world.now()
            self.count('CollectPetAction', p['metaId'])
        elif method == 'move':
            box[sent['_id']].update(x=sent['x'], y=sent['y'])
        elif method == 'stash':
            self.add('Pet', box.pop(sent['_id'])['metaId'], 1)
        elif method == 'sell':
            self.earn(META['pets'][box.pop(sent['_id'])['metaId']]['sellPrice'])
        else:
            return False
        self.count_stalls()
        return True

    # --- potions, prizes, the wheel ---
    def sip(self, id):
        """One use of a potion that works several times; False when none is at work."""
        box = self.profile['counter']['potions']
        if not box.get(id):
            return False
        box[id] -= 1
        if not box[id]:
            del box[id]
        return True

    def potion_action(self, method, a):
        box = self.profile['counter']['potions']
        if method == 'consume':
            meta = META['potions'][a[0]['targetId']]
            self.add('Potion', meta['_id'], -1)
            if meta['buff']['times']:
                box[meta['_id']] = meta['buff']['times']
            if meta['buff']['type'] == 'instantMature':          # potion_fix.py makes the client do the same
                for t in self.map['farmlands'].values():
                    if t['recipe'] and META['farmingWorkshops'][t['metaId']]['size'] <= meta['buff']['arg0']:
                        t['recipe']['finishDate'] = world.now()
            self.count('UsePotionAction', meta['_id'])
        elif method == 'cancel':
            box.pop(a[0] if isinstance(a[0], str) else a[0]['_id'], None)
        else:
            return False
        return True

    def turn_day(self):
        """A potion turns day into night or back; the clock starts over there."""
        c = META['config']
        day = (time.time() - stamp(self.map['daytimeStartDate'])) % (c['dayDuration'] + c['nightDuration']) < c['dayDuration']
        self.map['daytimeStartDate'] = world.now(-c['dayDuration'] if day else 0)
        return True

    def collection_action(self, method, a):
        theme, id = META['collectionThemes'][a[0]], a[1]
        own = self.profile['collections'].setdefault(a[0], Obj('Smurf.Vo.User.Collection.Theme', _id=a[0], points=0, rewards={}))
        if id in own['rewards']:
            raise ValueError(id + ' was rewarded already')
        if method == 'collectionReward' and id in theme['collections']:
            meta = META['collections'][id]
            if any(self.profile['collectables'].get(k, 0) < i['amount'] for k, i in meta['items'].items()):
                raise ValueError(id + ' is not complete')
            own['points'] += meta['points']
            reward = meta['reward']
        elif method == 'themeReward':
            if own['points'] < theme['level'][id]['points']:
                raise ValueError('not enough points')
            reward = theme['level'][id]['rewards']
        else:
            return False
        own['rewards'][id] = 1
        self.earn([dict(targetType=d['targetType'], targetId=d['targetId'], amount=d['min']) for p in reward.values() for d in p.values()])
        return True

    def spin(self):
        """Every turn opens one roller more and costs what the newest one asks; each open roller yields one thing."""
        book = self.profile['counter']
        last = min(int(book.get('lastLotteryId') or 0), len(META['lotteries']) - 1)
        self.add('credit', 'credit', -META['lotteries'][str(last)]['ubiCredit'])
        won = []
        for i in range(last + 1):
            (package,), = [META['lotteries'][str(i)]['drop'].values()]
            d, = random.choices(list(package.values()), [x['odds'] for x in package.values()])
            won.append(Obj('Smurf.Vo.User.Item', _id=f"{d['targetType']}#{d['targetId']}", targetType=d['targetType'], targetId=d['targetId'], amount=d['min']))
        self.earn(won)
        book['lastLotteryId'] = min(last + 1, len(META['lotteries']) - 1)
        self.spun = str(datetime.date.today())
        return won

    # --- quests and events ---
    def count(self, action, id=None):
        """The client counts by itself and never reports the numbers, so this counts along."""
        for q in self.profile['counter']['startedQuests'].values():
            for t in QUESTS[q['metaId']]['tasks'].values() if q['metaId'] in QUESTS else ():
                done = q['tasks'].get(t['_id'], 0)
                if t['type'] == 'getCounter' and t['args'] in (action, f'{action},{id}') and done not in (quests.DONE, quests.PAID):
                    q['tasks'][t['_id']] = done + 1

    def progress(self, q, t):
        """How far a task is: a number, or yes/no for tasks without a target (ClosureHelper in the client)."""
        value, a = q['tasks'].get(t['_id'], 0), t['args'].split(',')
        if value in (quests.DONE, quests.PAID) or t['type'] == 'getCounter':
            return value
        if t['type'] == 'getBuildingAmount':
            return sum(b['metaId'] == a[1] for b in self.map[a[0]].values())       # the client counts a house from its foundation on
        if t['type'] == 'hasHouseAtLevel':
            return any(h['metaId'] == a[0] and h['level'] >= int(a[1]) for h in self.map['houses'].values())
        if t['type'] == 'hasWonderAtLevel':
            return any(w['metaId'] == a[0] and w['level'] >= int(a[1]) for w in self.map['wonders'].values())
        if t['type'] == 'talkTo':
            return 0                              # only the client hears them talk; it reports the task itself
        if t['type'] == 'getPetAmount':
            return sum(p['metaId'] == a[0] for p in self.map['pets'].values()) + self.profile['stash'].get(f'Pet#{a[0]}', {}).get('amount', 0)
        if t['type'] == 'getCollectableAmount':
            return self.profile['collectables'].get(a[0], 0)
        if t['type'] in ('collectAndRemove', 'getStashedItemAmount'):
            return self.profile['stash'].get('#'.join(a), {}).get('amount', 0)
        return self.profile['level'] >= int(a[0])

    def is_done(self, q, t):
        value = self.progress(q, t)
        return value in (quests.DONE, quests.PAID) or value >= max(1, quests.target(t))

    def quest_action(self, method, a):
        book = self.profile['counter']
        id = a[0] if isinstance(a[0], str) else a[0]['metaId']
        meta, q = QUESTS[id], book['startedQuests'].get(id)
        if method == 'start':
            if q is None and id not in book['finishedQuests']:
                book['startedQuests'][id] = Obj('Smurf.Vo.User.Quest', _id=id, metaId=id, tasks={t: 0 for t in meta['tasks']}, startDate=world.now(),
                                                endDate=None, isFinished=False, isRead=False)
            return True
        if q is None:
            raise ValueError(f'{id} is not running')
        if method == 'read':
            q['isRead'] = True
        elif method == 'startTask':
            for t in meta['tasks']:
                q['tasks'].setdefault(t, 0)
        elif method == 'finishTask':
            t = meta['tasks'][a[1]]
            if q['tasks'].get(a[1]) not in (quests.DONE, quests.PAID):
                if t['type'] != 'talkTo' and not self.is_done(q, t):
                    raise ValueError(f"{id}: {t['args']} is at {self.progress(q, t)}")
                if t['type'] == 'collectAndRemove':
                    self.add(*t['args'].split(','), -quests.target(t))
                q['tasks'][a[1]] = quests.DONE
        elif method == 'buyToFinishTasks':
            open_ = [t for t in meta['tasks'].values() if not self.is_done(q, t)]
            if not a[1]:                            # one task: the one the client has just marked
                open_ = [t for t in open_ if a[0]['tasks'].get(t['_id']) == quests.PAID]
            self.add('credit', 'credit', -sum(quests.gems(t, self.progress(q, t)) for t in open_))
            for t in open_:
                q['tasks'][t['_id']] = quests.PAID
        elif method in ('finish', 'reward'):
            late = [t['args'] for t in meta['tasks'].values() if not self.is_done(q, t)]
            if late:
                raise ValueError(f'{id}: not done yet: {late}')
            q.update(isFinished=True, endDate=q['endDate'] or world.now())
            self.wake(id)
            if method == 'reward':                  # the amounts are fixed, so what the client shows is not needed
                self.earn([dict(targetType=d['targetType'], targetId=d['targetId'], amount=d['min']) for p in meta['drop'].values() for d in p.values()])
                del book['startedQuests'][id]
                book['finishedQuests'][id] = world.now()
        elif method == 'expire':
            del book['startedQuests'][id]
            book['finishedQuests'][id] = world.now()
        else:
            return False
        return True

    def event_action(self, method, a):
        book = self.profile['counter']
        if method == 'getSaleMask':
            return {}
        id = a[0] if isinstance(a[0], str) else a[0]['_id']
        if method == 'start':
            book['startedEvents'][id] = world.now()
        elif method in ('finish', 'expire'):
            book['startedEvents'].pop(id, None)
        else:
            return False
        return True

    def tidy(self):
        """Forgets quests and events that no longer exist: yesterday's, or ones taken out of the tables."""
        book, dated = self.profile['counter'], lambda k: re.search(r'_20\d\d', k)
        for box, here in (('startedQuests', META['quests']), ('startedEvents', META['events'])):
            book[box] = {k: v for k, v in book[box].items() if k in here}
        book['finishedQuests'] = {k: v for k, v in book['finishedQuests'].items() if k in META['quests'] or not dated(k)}
        for q in book['startedQuests'].values():
            q['tasks'] = {t: q['tasks'].get(t, 0) for t in META['quests'][q['metaId']]['tasks']}

    def call(self, service, method, a):
        """Returns the reply, or False when nothing here knows the request."""
        self.recharge()
        if service == 'User':
            r = self.user_action(method, a)
        elif service == 'Map' and method == 'get' and a and a[0] in neighbors.FOLK:
            return neighbors.village(META, a[0])
        elif service == 'Neighbor' and a:
            r = self.neighbor_action(META, method, a)
        elif service == 'Wonder' and a:
            r = self.wonder_action(META, method, a)
        elif service == 'Map' and method == 'get':
            self.sprout()
            self.unbury()
            self.flee()
            self.send_off()
            self.count_stalls()
            self.map['weather'] = world.sky(META['config']['seasonId'] == 'Winter')
            return self.map
        elif service == 'Map' and method == 'unlockArea':
            r = self.unlock_area(a[0])
        elif service == 'Map' and method == 'savePapa':
            r = self.save_papa(META)
        elif service == 'Map' and method == 'switchDayNight':
            r = self.turn_day()
        elif service == 'Monster' and a:
            r = self.monster_action(method, a)
        elif service == 'Pet' and a:
            r = self.pet_action(method, a)
        elif service == 'Potion' and a:
            r = self.potion_action(method, a)
        elif service == 'Collection' and len(a) > 1:
            r = self.collection_action(method, a)
        elif service == 'Quest' and a:
            r = self.quest_action(method, a)
        elif service == 'Event':
            r = self.event_action(method, a)
        elif service == 'Dealer':
            r = self.dealer_action(method, META)
            if method == 'start':
                return r                          # None: nobody comes
        elif service == 'Npc' and a:
            r = self.npc_action(method, a)
        elif service == 'House' and method == 'purchaseResource':
            it = a[0]                             # something missing from a recipe, bought with gems
            rate = META[ITEMS[it['targetType']]][it['targetId']]['ubiCredit']
            if it['amount'] < 1 or not rate:
                raise ValueError('not for sale')
            self.add('credit', 'credit', -math.ceil(rate * it['amount']))
            self.add(it['targetType'], it['targetId'], int(it['amount']))
            r = True
        elif service in WORK and a:
            r = self.work_action(service, method, a)
        elif service in KINDS and a:
            r = self.tile_action(service, method, a)
        else:
            return False
        if method not in ('get', 'getUpdate') and r:
            self.save()
        return r
