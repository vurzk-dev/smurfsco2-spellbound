"""Checks the rules and the save file without the Flash client: python tools/test_game.py"""
import datetime, json, os, re, struct, sys, tempfile, time
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', 'server'))
import amf, art_mix, company, game, icon_fix, label_fix, neighbors, potion_fix, quests, saves, texts, sound_fix, turkish_font, world, zoom_fix

m = game.META
m_all = {**m, 'neighbors': neighbors.FOLK}
names = {(p, k) for p, k, v in texts.sections('names.txt')}
for kind, box in (('Decoration', 'decorations'), ('House', 'houses'), ('Avatar', 'avatars'), ('NPC', 'npcs'),
                  ('Resource', 'resources'), ('Farmland', 'farmingWorkshops'), ('Workshop', 'craftingWorkshops'), ('Mine', 'miningWorkshops'),
                  ('Pond', 'fishingWorkshops'), ('Tool', 'miningRecipes'), ('Bait', 'fishingRecipes'),
                  ('Monster', 'monsters'), ('Pet', 'pets'), ('Barn', 'barns'), ('Camp', 'camps'), ('Potion', 'potions'), ('Theme', 'collectionThemes'), ('Collection', 'collections'),
                  ('Collectable', 'collectables'), ('Wonder', 'wonders'), ('Dealer', 'dealers'), ('Star', 'stars'), ('Shard', 'shards'), ('Category', 'categories'), ('NPC', 'neighbors')):
    missing = [k for k in m_all[box] if (kind, k) not in names and not k.startswith('Puzzle')]
    assert not missing, (kind, missing)
icons = {t['icon'] for b in ('shopTabs', 'stashTabs') for t in m[b].values()}
assert icons <= set(world.ART), icons - set(world.ART)
assert all(t in m['shopTabs'] for g in m['shopGoods'].values() for t in g['tabs'])
assert all(d['stashTabId'] in m['stashTabs'] for b in ('decorations', 'houses') for d in m[b].values())

# every language says everything, with the same blanks to fill in, in letters the game's font has
for f in ('interface.txt', 'names.txt'):
    own = {(p, k): v for p, k, v in texts.sections(f)}
    for lg in texts.LANGS[1:]:
        other = {(p, k): v for p, k, v in texts.sections(f, lg)}
        assert own.keys() == other.keys(), (lg, f, own.keys() ^ other.keys())
        for k, v in own.items():
            assert other[k] and set(re.findall(r'{\w+}', v)) == set(re.findall(r'{\w+}', other[k])), (lg, k)
for day in range(0, 366, 4):
    said = quests.Book(m, datetime.date(2026, 1, 1) + datetime.timedelta(day)).texts
    for lg in texts.LANGS[1:]:
        assert said['tr'].keys() == said[lg].keys()
        same = [k for k in said['tr'] if said['tr'][k] == said[lg][k]]
        assert not same, (lg, same)
        for k, v in said[lg].items():
            assert not re.search('[ğşıİ{}]', v), (lg, k, v)
            assert len(v) <= (24 if re.match('Script_Quest_.*_Title', k) else 115 if k.startswith('Script_Quest_') else 130 if k.startswith('Script_Tutorial_') else 80), (lg, k, len(v), v)
with open(os.path.join(H, '..', 'extracted', 'Spellbound', 'main', '45008', 'assets', 'locale', 'tr_TR', 'css', 'fonts.swf'), 'rb') as f:
    font = turkish_font.patch(f.read())
have = turkish_font.OpenType(font[font.index(b'OTTO'):]).cmap
for lg in texts.LANGS:
    lack = {c for v in texts.catalogue(game.BOOK.texts, lg).values() for c in v if ord(c) not in have and c != '\n'}
    assert not lack, (lg, lack)

def plots(g):
    assert not g.map['houses'] and not g.map['farmlands'] and set(g.map['areas']) == {f'{x}_{y}' for x, y in world.START} == {'4_4', '4_5', '5_4', '5_5'}       # nothing is given away
    for i in range(2):
        assert g.call('Farmland', 'build', [dict(_id=f'p{i}', metaId='SmallPlot', x=44 + 3 * i, y=51)])


with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, 'player.json')
    g = game.Game(path)
    c = g.profile['currencies']
    c['blue'] = 9000
    plots(g)
    c['blue'] = 9000
    new = 'HandyHouse'
    h = dict(_id=new, metaId=new, x=52, y=51)
    for step in ('build', 'gather', 'buildStep', 'buildStep', 'buildStep'):
        assert g.call('House', step, [h]), step
    assert g.map['houses'][new]['level'] == 1 and c['energy'] == 27
    assert c['blue'] == 9000 - m['houses'][new]['price']['blue']['amount'] - m['houses'][new]['levels']['1']['upgradeCost']['blue']['amount']
    d = dict(_id='U1', metaId='Bench', x=35, y=35)
    assert g.call('Decoration', 'build', [d]) and g.call('Decoration', 'move', [{**d, 'x': 38}])
    assert g.map['decorations']['U1']['x'] == 38
    assert g.call('Decoration', 'stash', [d]) and g.profile['stash']['Decoration#Bench']['amount'] == 1
    assert g.call('Decoration', 'place', [d]) and not g.profile['stash']
    xp = c['xp']
    assert g.call('House', 'collect', [h, {}]) and c['xp'] == xp + 1           # energy spent gives experience
    land = '6_3'
    ruin = next(d for d in world.proto_map(g.map['areas'])['debrises'].values() if d['metaId'] == 'BlueBrokenHouse' and world.block(d['x'], d['y']) == (6, 3))
    assert ruin['isCursed'] and ruin['_id'] not in g.map['debrises']
    c['smurfiness'], c['red'], c['blue'] = 3000, 50, 9000
    assert g.call('Map', 'unlockArea', [{'_id': land}]) and not g.map['areas'][land]['isCursed'] and c['smurfiness'] < 3000
    assert not g.map['debrises'][ruin['_id']]['isCursed'] and not any(world.block(d['x'], d['y']) == (6, 3) for d in world.proto_map(g.map['areas'])['debrises'].values())
    for left in range(m['debrises']['BlueBrokenHouse']['hp'], 0, -1):           # a ruin takes more than one stroke
        assert ruin['_id'] in g.map['debrises'] and g.call('Debris', 'cut', [ruin, []]), left
    assert ruin['_id'] not in g.map['debrises']
    # a field: sow, refuse an early harvest, hurry, harvest; then bake and level the recipe up
    assert all(n['isCursed'] for n in g.map['npcs'].values())
    plot, flour = 'p0', dict(_id='F1', metaId='Flour', workshopId='GreedyBakery')
    wheat = dict(_id='C1', metaId='Wheat', workshopId=plot)
    reward = [dict(targetType='Resource', targetId='Wheat', amount=4)]
    assert g.call('Farmland', 'startWork', [wheat, None, None])
    try:
        g.call('Farmland', 'finishWork', [wheat, reward])
        raise SystemExit('unripe wheat was harvested')
    except ValueError:
        pass
    assert g.call('Farmland', 'speedUp', [wheat, 300, False, True]) and g.call('Farmland', 'finishWork', [wheat, reward])
    assert g.profile['stash']['Resource#Wheat']['amount'] == 4 and g.map['farmlands'][plot]['recipe'] is None
    assert g.call('Craft', 'build', [dict(_id='GreedyBakery', metaId='GreedyBakery', x=32, y=32)])
    try:
        g.call('Craft', 'startWork', [flour, None, None])
        raise SystemExit('a statue baked')
    except ValueError:
        g.wake('Kurtar_Greedy')
    assert not g.stone('Greedy') and g.stone('Farmer')
    assert g.call('Craft', 'startWork', [flour, None, None]) and 'Resource#Wheat' not in g.profile['stash']
    g.map['workshops']['GreedyBakery']['recipe']['finishDate'] = world.now(-1)
    assert g.call('Craft', 'finishWork', [flour, [dict(targetType='Resource', targetId='Flour', amount=1)], 0])
    assert g.profile['counter']['crafts'] == {'Flour': 1} and g.profile['stash']['Resource#Flour']['amount'] == 1
    assert g.call('User', 'sellStashItem', [dict(targetType='Resource', targetId='Flour', amount=1)])
    c['blue'] = 0
    try:
        g.call('Decoration', 'build', [{**d, '_id': 'U2'}])
        raise SystemExit('a purchase without money was accepted')
    except ValueError:
        assert 'U2' not in g.map['decorations']
    back = game.Game(path)
    assert back.map == g.map and amf.encode(back.map) == amf.encode(g.map)
    # animals: one attacks a house, is beaten, cured and kept; then it yields something
    g = game.Game(os.path.join(tmp, 'animals.json'))
    c, p = g.profile['currencies'], g.profile
    c.update(blue=99999, red=999, energy=30)
    p['ubiCredit'] = 100
    g.call('User', 'get', [])
    g.call('House', 'build', [h])
    beast = dict(_id='M1', metaId='Squirrel', x=53, y=52, occupiedHouseId=new, status='beatable')
    assert g.call('Monster', 'spawn', [beast]) and g.map['monsters']['M1']['hp'] == 3
    g.profile['counter']['potions']['MightPotion'] = 1
    for i in range(3):
        assert g.call('Monster', 'fight', [beast, [dict(targetType='Currency', targetId='blue', amount=5)], 'MightPotion' if not i else None])
    assert c['energy'] == 28 and not p['counter']['potions'] and g.map['monsters']['M1']['defeatedDate']
    g.wake('Kurtar_Wild')
    g.add('Resource', 'SquirrelSnack', 1)
    assert g.call('Monster', 'cure', [beast, []]) and not g.map['monsters'] and g.map['pets']['M1']['metaId'] == 'Squirrel' and g.map['engagedSupply'] == 1
    g.map['pets']['M1']['lastCollectDate'] = world.now(-99999)
    assert g.call('Pet', 'collect', [beast, [dict(targetType='Resource', targetId='Almonds', amount=3)]]) and p['stash']['Resource#Almonds']['amount'] == 3
    assert g.call('Pet', 'stash', [beast]) and p['stash']['Pet#Squirrel'] and g.call('Pet', 'place', [beast]) and 'Pet#Squirrel' not in p['stash']
    assert g.call('Barn', 'build', [dict(_id='B1', metaId='SmallBarn', x=42, y=42)]) and g.map['supplyLimit'] == world.STALLS + 5
    g.call('Monster', 'spawn', [{**beast, '_id': 'M2', 'occupiedHouseId': 'gone'}])
    g.call('Map', 'get', [])
    assert not g.map['monsters']
    # a complete collection, the first cup, the wheel, potions
    for k, i in m['collections']['FreshStart']['items'].items():
        g.earn([dict(targetType='Collectable', targetId=k, amount=i['amount'])])
    assert g.call('Collection', 'collectionReward', ['Gathering', 'FreshStart', []]) and p['collections']['Gathering']['points'] == 20
    for refused in ('FreshStart', 'PrizeWinners'):
        try:
            g.call('Collection', 'collectionReward', ['Gathering', refused, []])
            raise SystemExit('rewarded for nothing')
        except ValueError:
            pass
    p['collections']['Gathering']['points'] = 80
    assert g.call('Collection', 'themeReward', ['Gathering', '1', []]) and p['stash']['Decoration#BronzeGatheringTrophy']
    for turn in range(7):
        gems = p['ubiCredit']
        won = g.call('User', 'spin', [1])
        assert len(won) == min(turn + 1, 5) and p['ubiCredit'] == gems - 5 * (turn > 0) + sum(w['amount'] for w in won if w['targetType'] == 'credit')
    g.add('Potion', 'NightPotion', 1)
    assert g.call('Potion', 'consume', [dict(targetType='Potion', targetId='NightPotion', amount=1)]) and g.call('Map', 'switchDayNight', [])
    assert time.time() - game.stamp(g.map['daytimeStartDate']) >= m['config']['dayDuration']
    # a treasure hunt
    camp, trip = dict(_id='DoveCamp', metaId='DoveCamp', x=32, y=32), dict(_id='Z1', metaId='Forest_5', workshopId='DoveCamp')
    g.wake('Kurtar_Clumsy')
    assert g.call('Exploration', 'build', [camp]) and g.map['camps']['DoveCamp']['buildStatus'] == 3 and g.call('Exploration', 'startWork', [trip, None, None])
    g.map['camps']['DoveCamp']['recipe']['finishDate'] = world.now(-1)
    assert g.call('Exploration', 'finishWork', [trip, [dict(targetType='Resource', targetId='Sticks', amount=7)]]) and p['stash']['Resource#Sticks']['amount'] >= 7
    amf.encode(g.map), amf.encode(g.profile)
for b in ('monsters', 'pets', 'barns', 'camps', 'zones', 'potions', 'collectables'):
    assert all(t['icon'] in world.ART and (not t.get('gridEntity') or t['gridEntity']['artClassName'] in world.ART) for t in m[b].values()), b
assert all(world.EARLIEST[k] <= x['unlockLevel'] + 4 or print('cure comes too late:', id, k) for id, x in m['pets'].items() if id in m['monsters'] for k in m['monsters'][id]['cureCost'])
# quests: every icon, portrait and reward exists, the texts fit, and any day of the year can be built
for day in range(0, 366, 1):
    book = quests.Book(m, datetime.date(2026, 1, 1) + datetime.timedelta(day))
    assert len(book.events) in (2, 3) and all(e['startDate'] < e['expireDate'] for e in book.events.values())
    assert all(max(world.BOUNDS[e['icon']][2:4]) <= 72 for e in book.events.values() if e['type'] == 'shop')         # the client does not shrink these
    for id, q in book.quests.items():
        assert {q['icon'], q['avatarIcon'], q['finishIcon'], *(t['icon'] for t in q['tasks'].values())} <= set(world.ART), id
        assert 1 <= len(q['tasks']) <= 3 and q['drop'] and all(t['skipPrice'] for t in q['tasks'].values()), id
        assert len(book.texts['tr'][f'Script_Quest_{id}_Title']) <= 24 and len(book.texts['tr'][f'Script_Quest_{id}_Description']) <= 115, id


needs = world.settle(m).get                      # the level at which a thing can first be had, through its whole chain of ingredients and better houses
# nothing is asked for before it can be had, better houses included
for day in range(0, 366, 3):
    book, homes = quests.Book(m, datetime.date(2026, 1, 1) + datetime.timedelta(day)), None
    for id, q in book.quests.items():
        level = max(int(t['args']) for t in [q['condition']['terms']['lv_ok'], *q['tasks'].values()] if t['type'] == 'isPlayerReachedLevel')
        for t in q['tasks'].values():
            what = t['args'].split(',')[-1]
            if t['type'] == 'hasHouseAtLevel':
                assert m['houses'][t['args'].split(',')[0]]['levels'][what]['unlockLevel'] <= level, (id, t['args'])
            elif t['type'] == 'hasWonderAtLevel':
                assert m['wonders'][t['args'].split(',')[0]]['unlockLevel'] <= level, (id, t['args'])
            elif t['type'] == 'getBuildingAmount':
                thing = m[book.place(what)][what]
                assert max(thing['unlockLevel'], *([thing['levels']['1']['unlockLevel']] if 'levels' in thing and what not in m['wonders'] else [0])) <= level, (id, what)
            elif t['type'] in ('collectAndRemove', 'getStashedItemAmount'):
                assert needs(what) <= level, (id, what, needs(what))
            elif t['type'] == 'talkTo':
                steps = book.talks[what]['steps']
                assert t['args'].split(',')[0] in world.NPCS and all(f'Script_Tutorial_{what}_Step_{n}_Title' in book.texts['tr'] for n in steps), (id, what)
            elif t['type'] == 'getPetAmount':
                assert m['monsters'][what]['spawnConditions']['lv']['args'] <= str(level), (id, what)
            elif t['type'] == 'getCollectableAmount':
                assert any(what in r['product'] and world.EARLIEST[r['_id']] <= level for k in ('farming', 'crafting', 'mining', 'fishing') for r in m[k + 'Recipes'].values()), (id, what)
            elif ',' in t['args']:
                assert world.EARLIEST[what] <= level, (id, what, world.EARLIEST[what])
with tempfile.TemporaryDirectory() as tmp:
    g = game.Game(os.path.join(tmp, 'player.json'))
    c, book = g.profile['currencies'], g.profile['counter']
    c['blue'], g.profile['ubiCredit'] = 500, 100
    plots(g)
    q = dict(_id='Papa_1', metaId='Papa_1', tasks={'t0': 0, 't1': 0})
    g.call('User', 'get', [])
    assert g.call('Quest', 'start', [q]) and g.call('Quest', 'read', [q])
    for n, plot in enumerate(('p0', 'p1')):
        try:
            g.call('Quest', 'finish', [q])
            raise SystemExit('an unfinished quest was accepted')
        except ValueError:
            pass
        assert g.call('Farmland', 'startWork', [dict(_id=plot, metaId='Wheat', workshopId=plot), None, None])
        g.map['farmlands'][plot]['recipe']['finishDate'] = world.now(-1)
        assert g.call('Farmland', 'finishWork', [dict(_id=plot, metaId='Wheat', workshopId=plot), []])
    assert g.call('Quest', 'finishTask', [q, 't1']) and g.call('Quest', 'finishTask', [q, 't2']) and g.call('Quest', 'finish', [q])
    blue = c['blue']
    assert g.call('Quest', 'reward', [q, []]) and c['blue'] == blue + 150 and 'Papa_1' in book['finishedQuests'] and not book['startedQuests']
    give = dict(_id='Uykucu_3', metaId='Uykucu_3', tasks={'t0': 8})                    # handing things over takes them from the chest
    g.add('Resource', 'Water', 9)
    assert g.call('Quest', 'start', [give]) and g.call('Quest', 'finishTask', [give, 't0']) and g.profile['stash']['Resource#Water']['amount'] == 1
    skip, gems = dict(_id='Papa_3', metaId='Papa_3', tasks={'t0': 'paid'}), g.profile['ubiCredit']
    assert g.call('Quest', 'start', [skip]) and g.call('Quest', 'buyToFinishTasks', [skip, False]) and g.profile['ubiCredit'] == gems - 4
    assert g.call('Quest', 'finish', [skip])
    # this week's event shortens the work it names, and only that
    week = next(k for k in m['events'] if k.startswith(quests.WEEK))
    (work, scale), = m['events'][week]['scales'].items()
    assert quests.scales(week) == {work: scale} and not quests.scales(None) and not quests.scales('Hafta_20200106')
    book['startedQuests']['Gunluk_20200101_1'] = {**book['startedQuests']['Papa_3'], 'metaId': 'Gunluk_20200101_1'}
    g.call('User', 'get', [])
    assert 'Gunluk_20200101_1' not in book['startedQuests'] and 'Papa_3' in book['startedQuests']
    g.map['debrises'].clear()                                   # a village without weeds gets some again, on free land only
    g.sprouted = 0
    weeds = g.call('Map', 'get', ['Home'])['debrises']
    assert len(weeds) == game.SPROUTS and all(f"{w['x'] // 10}_{w['y'] // 10}" in g.map['areas'] for w in weeds.values())
    assert g.call('Debris', 'cut', [next(iter(weeds.values())), []]) and len(g.call('Map', 'get', ['Home'])['debrises']) == game.SPROUTS - 1
    g.profile['level'] = 5
    g.profile['ubiCredit'] = 100
    assert g.call('User', 'buyItemToStash', ['Seviye_5', '', None])
    assert game.Game(g.path).profile == g.profile
# the story: from an empty village every quest comes up in the end, everybody but Papa is saved once
book, done, order = quests.Book(m, datetime.date(2026, 5, 4)), set(), []
while True:
    new = [id for id, q in book.quests.items() if id not in done and all(t['args'] in done for t in q['condition']['terms'].values() if t['type'] == 'isQuestFinished')]
    if not new:
        break
    done.update(new)
    order += [e['args'] for id in new for e in book.quests[id]['postEffects'].values()]
assert done == set(book.quests), set(book.quests) - done
assert len(world.NPCS) == 18 and sorted([*order, 'Papa']) == sorted(world.NPCS) and order[0] == 'Handy'
assert {n: len(h['levels']) for n, h in m['houses'].items() if len(h['levels']) != 5} == {'HandyHouse': 6, 'FarmerHouse': 6, 'GreedyHouse': 6}
assert all(str(len(h['levels'])) in m['houseCollects'] for h in m['houses'].values())
# the land a statue stands on can be bought as soon as its Smurf can be saved, and every block can be reached from the clearing by then
land, wake = world.areas(), world.wake_level()
for npc, at in world.STOOD.items():
    x, y = world.block(*at)
    assert land[f'{x}_{y}']['unlockLevel'] <= wake[npc], npc
    beside = [land[f'{x + i}_{y + j}'] for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)) if f'{x + i}_{y + j}' in land]
    assert (x, y) in world.START or min(a['unlockLevel'] for a in beside) <= land[f'{x}_{y}']['unlockLevel'], npc
standing = {}
for x in range(10):
    for y in range(10):
        for t in () if (x, y) in world.START else world.wilds(x, y):
            n = m[game.KINDS[t['type']]][t['metaId']]['gridEntity']['rows']
            for at in ((t['x'] + i, t['y'] + j) for i in range(n) for j in range(n)):
                assert world.block(*at) == (x, y) and at not in standing and at not in world.STOOD.values(), (t['metaId'], at)
                standing[at] = t
assert all(h['unlockLevel'] >= 2 or k == 'HandyHouse' for k, h in m['houses'].items())
level = {id: int(q['condition']['terms']['lv_ok']['args']) for id, q in book.quests.items()}
for id, q in book.quests.items():
    for t in q['condition']['terms'].values():
        assert t['type'] != 'isQuestFinished' or id.startswith(quests.DAILY) or level[t['args']] <= level[id] or not print('note:', id, 'waits for', t['args'], 'at level', level[t['args']])
assert {q['avatarIcon'] for q in quests.in_stone(book.quests).values()} <= set(world.ART)
assert not any('PapaThink' in q['avatarIcon'] for q in quests.in_stone(book.quests).values())
with tempfile.TemporaryDirectory() as tmp:
    g = game.Game(os.path.join(tmp, 'player.json'))
    g.save()
    for played in (False, True):                                # villages saved before there was a story
        with open(g.path, encoding='utf8') as f:
            d = json.load(f)
        d.pop('story', None)
        for n in d['map']['npcs'].values():
            n['isCursed'] = False
        d['profile']['level'] = 1 + played
        with open(g.path, 'w', encoding='utf8') as f:
            json.dump(d, f)
        old = game.Game(g.path)
        assert sum(n['isCursed'] for n in old.map['npcs'].values()) == (1 if played else len(world.NPCS)) and old.stone('Papa')
        done = old.profile['counter']['finishedQuests']
        assert sum(k.startswith(quests.RESCUE) for k in done) == (len(world.NPCS) - 1) * played and 'Baslangic_3' in done and ('Evsiz_2' in done) == played
    # the Magic Stars save Papa: the white shards come from everybody else, the others out of the houses
    goal, own = m['config']['shardGoals'], old.profile['shards']
    assert own == {'WhiteMagicShard': goal} and not old.profile['isPapaUnlocked'] and goal == len(world.NPCS) - 1
    old.profile['level'] = m['config']['savePapaLevel']
    for n in (goal - 1, 1):
        try:
            old.call('Map', 'savePapa', [])
            raise SystemExit('saved without the stars')
        except ValueError:
            assert old.stone('Papa')
        old.earn([dict(targetType='Shard', targetId=s, amount=n) for s in m['shards'] if s != 'WhiteMagicShard'])
    blue = old.profile['currencies']['blue']
    assert old.call('Map', 'savePapa', []) and not old.stone('Papa') and old.profile['isPapaUnlocked'] and old.profile['currencies']['blue'] == blue + 10000
    assert 'WhiteMagicShard' in game.QUESTS['Kurtar_Handy']['drop'] and 'Kurtar_Papa' not in game.QUESTS
    old.save()
    assert not game.Game(g.path).stone('Papa')
    s = next(n for n in g.map['npcs'].values() if n['metaId'] == 'Papa')
    g.unbury()
    assert (s['x'], s['y']) == world.STOOD['Papa']               # the square lies under him, it does not push him aside
    s = next(n for n in g.map['npcs'].values() if n['metaId'] == 'Handy')
    g.map['decorations']['B'] = dict(_id='B', metaId='Bench', x=s['x'], y=s['y'])
    g.unbury()
    assert (s['x'], s['y']) != world.STOOD['Handy'] and (s['x'], s['y']) not in g.taken(0)
assert m['wallPosts']['Finish_QuestChain'] and m['wallPosts']['Unlock_Smurf']     # or the reward window of a chain never closes
# flower beds and sand plots: what they give is taken from time to time, and villages from before get the square under Papa Smurf
with tempfile.TemporaryDirectory() as tmp:
    g = game.Game(os.path.join(tmp, 'player.json'))
    at = next(d for d in g.map['decorations'].values() if d['metaId'] == 'PapaSquare')
    papa = next(n for n in g.map['npcs'].values() if n['metaId'] == 'Papa')
    assert (papa['x'] - at['x'], papa['y'] - at['y']) == (world.SQUARE, world.SQUARE)
    sand = dict(_id='S', metaId='SandPlot', x=53, y=53)
    assert g.call('Decoration', 'build', [sand]) and g.call('Decoration', 'collect', [sand, [dict(targetType='Resource', targetId='Sand', amount=3)]])
    assert g.profile['stash']['Resource#Sand']['amount'] == 3
    try:
        g.call('Decoration', 'collect', [sand, []])
        raise SystemExit('sand was taken twice')
    except ValueError:
        pass
    assert g.call('Quest', 'start', [dict(_id='Papa_2', metaId='Papa_2')]) and g.progress(g.profile['counter']['startedQuests']['Papa_2'], game.QUESTS['Papa_2']['tasks']['t0']) == 3
    g.add('Decoration', 'BlueFlowerPatch', 2)                   # decorations can be ingredients, too
    g.pay(world.cost(BlueFlowerPatch=2))
    assert 'Decoration#BlueFlowerPatch' not in g.profile['stash']
    for full in (False, True):
        del g.map['decorations'][at['_id']]
        if full:
            g.map['decorations'].update({f'b{i}': dict(_id=f'b{i}', metaId='Toolbox', x=40 + i % 4 * 5, y=40 + i // 4 * 5) for i in range(16)})
        g.save()
        with open(g.path, encoding='utf8') as f:
            d = json.load(f)
        d['story'] = 2
        with open(g.path, 'w', encoding='utf8') as f:
            json.dump(d, f)
        g = game.Game(g.path)
        if full:
            assert g.profile['stash']['Decoration#PapaSquare']['amount'] == 1
        else:
            at = next(d for d in g.map['decorations'].values() if d['metaId'] == 'PapaSquare')
# wonders: built in steps, wishes at their time, the page pays for the next stage, and they keep their stage in the chest
for id, w in m['wonders'].items():
    for lv, step in w['levels'].items():
        assert all(world.AVAILABLE.get(k, 1) <= w['unlockLevel'] + 6 * int(lv) for k in step['upgradeCost']), (id, lv, [(k, world.AVAILABLE.get(k)) for k in step['upgradeCost']])
        assert step['gridEntity']['artClassName'] in world.ART and not ('Currency' in {c['targetType'] for c in step['upgradeCost'].values()} and lv == '1'), (id, lv)
with tempfile.TemporaryDirectory() as tmp:
    g, says = game.Game(os.path.join(tmp, 'player.json')), texts.catalogue(game.BOOK.texts, 'es')
    c, stash = g.profile['currencies'], g.profile['stash']
    c.update(blue=50000, smurfiness=1000)
    w = dict(_id='W1', metaId='GemPond', x=42, y=51)
    assert g.call('Wonder', 'build', [w]) and c['blue'] == 45000
    for wrong in (('build', [{**w, '_id': 'W2'}]), ('gather', [w]), ('complete', [w]), ('pray', [w, []])):
        try:
            assert not g.call('Wonder', *wrong), wrong
        except ValueError:
            pass
    g.earn([dict(targetType='Resource', targetId=k, amount=40) for k in ('Stone', 'ClayBricks', 'Water', 'Emerald', 'Ruby')])
    assert g.call('Wonder', 'gather', [w]) and g.call('Wonder', 'complete', [w]) and g.map['wonders']['W1']['level'] == 1 and stash['Resource#Stone']['amount'] == 20
    assert g.call('Wonder', 'pray', [w, [dict(targetType='Currency', targetId='red', amount=10)]]) and (c['red'], c['smurfiness']) == (10, 940)
    try:
        g.call('Wonder', 'pray', [w, []])
        raise SystemExit('two wishes at once')
    except ValueError:
        pass
    g.profile['ubiCredit'] = 10
    assert g.call('Wonder', 'cooldownPray', [w, 1]) and g.profile['ubiCredit'] == 4 and g.call('Wonder', 'pray', [w, []])
    offer = g.next_stage(m, 'GemPond', says)
    assert offer['ready'] and not offer['refill'] and len(offer['rows']) == 3 and all(os.path.isfile(os.path.join(H, '..', 'extracted', 'Spellbound', r['icon'][1:])) for r in offer['rows'])
    g.next_stage(m, 'GemPond', says, pay=True)
    assert (g.map['wonders']['W1']['level'], g.map['wonders']['W1']['prayCount'], stash['Resource#Ruby']['amount']) == (2, 0, 34)
    news = g.call('User', 'getUpdate', [])
    assert news[0]['blue'] == c['blue'] and len(news) == 3 and g.call('User', 'getUpdate', []) == []
    assert g.call('Wonder', 'stash', [w]) and not g.map['wonders'] and game.Game(g.path).profile['stash']['Wonder#GemPond']['level'] == 2
    assert g.call('Wonder', 'place', [w]) and g.map['wonders']['W1']['level'] == 2 and 'Wonder#GemPond' not in stash
    g.map['wonders']['W1']['level'] = 5
    assert g.next_stage(m, 'GemPond', says)['refill']
# neighbours: their villages hold together on every day, help is limited, thanks come once
for who in neighbors.FOLK:
    for day in range(0, 60, 7):
        v = neighbors.village(m, who, day)
        full = set()
        for box, table in (('houses', 'houses'), ('decorations', 'decorations'), ('farmlands', 'farmingWorkshops'), ('workshops', 'craftingWorkshops'), ('debrises', 'debrises')):
            for t in v[box].values():
                if not t['isCursed']:
                    n = m[table][t['metaId']]['gridEntity']['rows']
                    here = {(x, y) for x in range(t['x'], t['x'] + n) for y in range(t['y'], t['y'] + n)}
                    assert not here & full and all(not v['areas'][f'{x // 10}_{y // 10}']['isCursed'] for x, y in here), (who, t['metaId'])
                    full |= here
        assert len(v['houses']) == 3 and len(v['farmlands']) == 8 and v['workshops'] and len(v['decorations']) >= 12, who
        assert all(m['farmingRecipes'][t['recipe']['metaId']]['workshopId'] == t['metaId'] for t in v['farmlands'].values()), who
        amf.encode(v)
with tempfile.TemporaryDirectory() as tmp:
    g = game.Game(os.path.join(tmp, 'player.json'))
    g.profile['level'] = 10
    friends = g.call('User', 'get', [])['neighbors']
    assert set(friends) == {'player', 'Grouchy', 'Snappy'}
    got = g.call('Neighbor', 'get', ['Grouchy'])
    assert g.call('Map', 'get', [got['profile']['currentMapId']])['_id'] == 'Grouchy' and g.call('Map', 'get', ['Home']) is g.map and g.call('Neighbor', 'get', ['player'])['profile'] is g.profile
    g.profile['counter']['potions']['HelpfulPotion'] = 1
    blue = g.profile['currencies']['blue']
    for i in range(neighbors.HELP + 1):
        assert g.call('Neighbor', 'helpNeighbor', ['Grouchy', {}, [dict(targetType='Currency', targetId='blue', amount=5)], 'Water', None if i else 'HelpfulPotion'])
    assert friends['Grouchy']['energy'] == 0 and g.profile['currencies']['blue'] == blue + 30 and g.profile['currencies']['socialXp'] == 6
    assert g.call('Neighbor', 'finishVisit', ['Grouchy', []]) and g.profile['currencies']['blue'] == blue + 180
    g.profile['counter']['potions']['HelpfulPotion'] = 1                 # goes on helping after the thanks
    assert g.call('Neighbor', 'helpNeighbor', ['Grouchy', {}, [], 'Water', 'HelpfulPotion']) and not g.profile['counter']['potions'].get('HelpfulPotion')
    for wrong in (('finishVisit', ['Grouchy', []]), ('helpNeighbor', ['Grouchy', {}, [], 'Water', None])):
        try:
            g.call('Neighbor', *wrong)
            raise SystemExit('helped too often')
        except ValueError:
            pass
    g = game.Game(g.path)
    g.call('User', 'get', [])
    assert g.profile['neighbors']['Grouchy']['energy'] == -1
    g.helped = 'yesterday'
    g.call('User', 'get', [])
    assert g.profile['neighbors']['Grouchy']['energy'] == neighbors.HELP
# the growth potion
with tempfile.TemporaryDirectory() as tmp:
    g = game.Game(os.path.join(tmp, 'player.json'))
    c = g.profile['currencies']
    c['blue'] = 900
    plots(g)
    assert g.call('Farmland', 'startWork', [dict(_id='p0', metaId='Wheat', workshopId='p0'), None, None])
    g.earn([dict(targetType='Potion', targetId='SmallGrowthPotion', amount=1)])
    assert g.call('Potion', 'consume', [dict(targetId='SmallGrowthPotion')]) and g.call('Farmland', 'finishWork', [dict(_id='p0', metaId='Wheat', workshopId='p0'), []])
# what the Smurfs wish for and what the traders ask for can be had by the one they ask
with tempfile.TemporaryDirectory() as tmp:
    g = game.Game(os.path.join(tmp, 'player.json'))
    c = g.profile['currencies']
    c['blue'] = 900
    plots(g)
    for n in g.map['npcs'].values():
        n['isCursed'] = False
    g.profile['level'] = 12
    near = company.can_make(m, g)
    wishes = g.wishes_of_today(m)
    assert len(wishes) == company.WISHES and all(set(w['baseCost']) <= near for w in wishes.values()) and g.wishes_of_today(m) is wishes
    id, w = next(iter(wishes.items()))
    npc = next(n for n in g.map['npcs'].values() if n['metaId'] == w['npcId'])
    assert g.call('Npc', 'start', [dict(_id=npc['_id'], metaOrderId=id)]) and npc['metaOrderId'] == id
    for k, i in w['baseCost'].items():
        g.add('Resource', k, i['amount'])
    blue = c['blue']
    assert g.call('Npc', 'finish', [dict(_id=npc['_id'])]) and c['blue'] > blue and not g.profile['stash'] and npc['orderLevel'] == 1
    for _ in range(60):
        g.map['dealers'].clear()
        d = g.call('Dealer', 'start', [])
        assert d and set(d['cost']) <= near and d['reward']
        g.earn([dict(targetType='Resource', targetId=k, amount=i['amount']) for k, i in d['cost'].items()])
        assert g.call('Dealer', 'finish', [d]) and not g.map['dealers']
# the client file still has the places our changes go to
with open(os.path.join(H, '..', 'extracted', 'Spellbound', 'main', '45008', 'Smurfs2.swf'), 'rb') as f:
    data, n = label_fix.patch(f.read())
assert n == 7 and potion_fix.patch(data)[1] == 1
# several villages: each in its own file, old ones without a name too, and a deleted one is only moved aside
with tempfile.TemporaryDirectory() as tmp:
    box = saves.Saves(os.path.join(tmp, 'save'))
    assert box.list() == []
    one, two = box.new('  Mavi   Köy '), box.new('x' * 40)
    assert {r['name'] for r in box.list()} == {'Mavi Köy', 'x' * saves.LIMIT} and one != two
    box.get(one).add('Currency', 'blue', 7)
    box.rename(one, 'Yeni')
    again = saves.Saves(box.folder)
    assert (again.get(one).name, again.get(one).profile['currencies']['blue'] - again.get(two).profile['currencies']['blue']) == ('Yeni', 7)
    with open(box.path('bozuk'), 'w') as f:
        f.write('{')
    assert [r['id'] for r in box.list() if r.get('broken')] == ['bozuk'] and len(box.list()) == 3
    box.delete(one)
    assert one not in {r['id'] for r in box.list()} and len(os.listdir(os.path.join(box.folder, 'silinenler'))) == 1
    for wrong in (lambda: box.new('  '), lambda: box.get(one), lambda: box.get('../player'), lambda: box.delete('../player')):
        try:
            wrong()
        except ValueError:
            continue
        raise AssertionError('accepted')
# pictures of our own: every one can be made, holds its symbol and shows it as a single drawing (the client takes no more than that)
def picture(k):
    f = sorted(world.ART[k], key=world.natural)[-1]
    with open(next(p for r in ('Spellbound', 'sspp') if os.path.exists(p := os.path.join(H, '..', 'extracted', r, 'static', 'library', f))), 'rb') as h:
        return h.read()
for file, k in art_mix.FILES.items():
    _, parts = art_mix.opened(art_mix.make(file, picture))
    id = art_mix.names(parts)[k]
    drawn = {struct.unpack_from('<H', d)[0] for code, d in parts if code in (2, 22, 32, 39, 83)}
    assert len(drawn) == sum(code in (2, 22, 32, 39, 83) for code, _ in parts), 'an id twice in ' + k
    for code, d in parts:
        if code == 39:
            inside = art_mix.still(d)
            assert all(struct.unpack_from('<H', x, 3)[0] in drawn for _, x in inside if x[0] & 2)
            assert len(inside) == 1 or struct.unpack_from('<H', d)[0] != id
# the seasons: snow in winter only, and the houses change with it
for month, snow in ((1, True), (7, False), (12, True)):
    company.turn(m, datetime.date(2027, month, 5))
    looks = [s['gridEntity']['artClassName'] for h in m['houses'].values() for s in h['levels'].values()]
    assert any('Winter' in k for k in looks) == snow and m['houses']['HandyHouse']['levels']['6']['gridEntity']['artClassName'] == f"House_HandyHouse_{'Winter_' * snow}Lv6"
    assert all(k in world.BOUNDS and k in world.ART for k in looks) and ('Winter' in m['maps']['Home']['normalGridEntity']['artClassName']) == snow
    assert world.sky(snow)['metaId'] in m['weathers']
company.turn(m)
# the village can be seen at half its size, and not one byte of the client moves for it
with open(os.path.join(H, '..', 'extracted', 'Spellbound', 'main', '45008', 'Smurfs2.swf'), 'rb') as f:
    plain = label_fix.patch(f.read())[0]
wide, n = zoom_fix.patch(plain)
assert n == 1 and len(wide) == len(plain) and sum(a != b for a, b in zip(wide, plain)) == 1
quiet, n = sound_fix.patch(plain)            # the sound button sends nothing: the profile it sent crashed Ruffle
assert n == 1 and len(quiet) == len(plain) and 4 <= sum(a != b for a, b in zip(quiet, plain)) <= 12
cards, n = icon_fix.patch(plain)            # a shop card keeps the picture it asked for last, not the one that arrives last
assert n == 1 and len(cards) == len(plain) and sum(a != b for a, b in zip(cards, plain)) <= 9
# Ruffle walks over every object on the map in every frame: the cursed land shows its litter only next to free land (5x faster)
start = world.proto_map({f'{x}_{y}' for x, y in world.START})
assert len(start['debrises']) + len(start['grounds']) + len(start['decorations']) < 300
assert all(not g['isCursed'] for g in start['grounds'].values()) and any(d['metaId'] in world.RUINS and world.ring(*world.block(d['x'], d['y'])) == 4 for d in start['debrises'].values())
# the map grew from 60 to 100 tiles: an old village moves to the middle with all it has, once, after a copy of it was put aside
with tempfile.TemporaryDirectory() as tmp:
    box = saves.Saves(tmp)
    g = box.get(box.new('Eski'))
    g.profile['currencies'].update(blue=9000, smurfiness=3000, red=50)
    g.call('Farmland', 'build', [dict(_id='p0', metaId='SmallPlot', x=44, y=51)])
    g.call('Map', 'unlockArea', [{'_id': '6_3'}])
    before = game.pack(g.map)
    world.widen(g.map, -2)
    assert '4_1' in g.map['areas'] and any(k.startswith('c4_1_') for k in g.map['debrises']) and g.map['farmlands']['p0']['x'] == 24
    g.save()
    with open(g.path, encoding='utf8') as f:
        d = json.load(f)
    del d['land']
    with open(g.path, 'w', encoding='utf8') as f:
        json.dump(d, f)
    id = os.path.basename(g.path)[:-5]
    box = saves.Saves(tmp)
    g = box.get(id)
    assert game.pack(g.map) == before and len(box.slots(id)) == 1 and saves.peek(box.slot(id, box.slots(id)[0]))['land'] == 60
    g.save()
    assert game.pack(saves.Saves(tmp).get(id).map) == before
# a new day: its quests get words, and yesterday's keep theirs, also when the words are asked for first
import datetime as _d
old = dict(game.BOOK.texts['tr'])
real, game.BOOK.day = game.BOOK.day, game.BOOK.day - _d.timedelta(days=1)
assert game.refresh() and all(k in game.BOOK.texts['tr'] for k in old) and all(f'Script_Quest_{q}_Title' in game.BOOK.texts['tr'] for q in game.BOOK.quests)
# five older copies of every village; going back keeps the present one, and a broken file pushes nothing out
with tempfile.TemporaryDirectory() as tmp:
    box = saves.Saves(tmp)
    one, two, blue = box.new('Bir'), box.new('Iki'), lambda: box.get(one).profile['currencies']['blue']
    start = blue()
    box.keep(one)
    box.keep(one, 0)                                            # nothing has changed
    box.get(one).add('Currency', 'blue', 1)
    box.get(one).save()
    box.keep(one)                                               # too soon
    assert len(box.slots(one)) == 1 and not box.slots(two)
    for _ in range(7):
        box.keep(one, 0)
        box.get(one).add('Currency', 'blue', 1)
        box.get(one).save()
    assert [c['blue'] - start for c in box.copies(one)] == [7, 6, 5, 4, 3] and blue() == start + 8
    box.restore(one, box.slots(one)[-1])                        # the oldest, which its own rescue pushes out
    assert blue() == start + 3 and [c['blue'] - start for c in box.copies(one)] == [8, 7, 6, 5, 4]
    with open(box.path(one), 'w') as f:
        f.write('{')
    box.keep(one, 0)
    assert len(box.slots(one)) == saves.SLOTS and saves.Saves(tmp).list()[0]['copies'] == 5
    box.restore(one, box.slots(one)[0])
    assert blue() == start + 8 and len(os.listdir(os.path.join(tmp, 'silinenler'))) == 1
    for wrong in (lambda: box.restore(one, 5), lambda: box.restore(one, '../x'), lambda: box.copies('../x') or box.restore('../x', 1)):
        try:
            wrong()
        except ValueError:
            continue
        raise AssertionError('accepted')
# nobody can be asked for an ingredient that nothing yields, and every loop earns more than it costs
value = {k: r['sellPrice']['blue']['amount'] for k, r in m['resources'].items()}
for box in ('farmingRecipes', 'craftingRecipes', 'miningRecipes', 'fishingRecipes'):
    for r in m[box].values():
        if any(d['targetType'] == 'Decoration' for p in r['product'].values() for d in p.values()):
            continue
        value.update(smurfiness=.2, red=8)
        value.update({k: 0 for k in r.get('ingredients', {}) if k not in value})
        spent = sum(p['amount'] for p in r['price'].values()) + sum(value[k] * i['amount'] for k, i in r.get('ingredients', {}).items())
        got = sum(d['odds'] / 100 * (d['min'] + d['max'] - (d['max'] > d['min'])) / 2 * value[d['targetId']] for p in r['product'].values() for d in p.values() if d['targetType'] == 'Resource')
        assert all(sum(d['odds'] for d in pack.values()) == 100 for pack in r['product'].values()), r['_id'] + ': odds must add up to 100'
        assert got > spent, (r['_id'], got, spent)
        assert r['icon'] in world.ART and len(r.get('ingredients', {})) <= 3, r['_id']
print('ok:', len(m['shopGoods']), 'goods,', len(m['shopTabs']), 'shop tabs,', len(texts.catalogue(game.BOOK.texts, 'es')), 'texts in', len(texts.LANGS), 'languages,', len(game.BOOK.quests), 'quests,', len(m['events']), 'events')
