"""Animals, collections, potions, treasure hunts and the wheel: the parts of the game data that stand on top of world.py."""
import re
import world
from amf import Obj as T
from world import by_id, cost, drop, grid, icon, parts, table, tile

TIRED = 8 * 3600                         # a beaten animal waits this long for its cure
HOURS = (5, 30, 120, 240, 480, 1320)     # how many minutes a treasure hunt takes
DAYTIME = {'Muscari': 'Night', 'MagicCandyTree': 'Night', 'Daffodils': 'Day', 'Mango': 'Day'}        # crops that can only be sown by day or by night


def loot(text):
    """'Slime 2-3 100, red 1-2 50' -> a drop table. The client cuts min + random * (max - min) down, so max lies one above."""
    out = {}
    for what, span, odds in (x.split() for x in text.split(',')):
        lo, hi = map(int, span.split('-'))
        out[what] = (lo, hi + (hi > lo), int(odds))
    return drop(**out)


def prize(text):
    """'blue 1000, credit 2' -> a drop of exactly that"""
    return drop(**{k: (n, n, 100) for k, n in parts(text).items()})


def fill(m):
    creatures(m)
    collections(m)
    wheel(m)
    expeditions(m)
    potions(m)
    for id, when in DAYTIME.items():
        m['farmingRecipes'][id]['timeLimit'] = when


def creatures(m):
    wild, shop, barns = (rows for _, rows in table('creatures.txt'))
    body = lambda alias, id, art, **kw: tile('Creature.' + alias, id, art, 1, collisionCode=0, speed=3, gridEntity=grid(art, 1), **kw)

    def pet(id, lv, price, gives, minutes, room, tame):
        m['pets'][id] = body('Pet', id, f'Creature_{id}_Normal', stockLimit=1, canTame=tame, collectCost=cost(energy=1), collectDrop=loot(gives), neighborTameDrop={}, neighborReplayDrop={},
                             collectInterval=60 * int(minutes), strollInterval=8, requiredSupply=int(room), ubiCredit=0, isPremium=False, price=price, unlockLevel=int(lv), unlockType='level',
                             sellPrice=cost(blue=20 * int(lv)), stashTabId=STABLE)

    visitors = {}
    for id, lv, hp, cure, thanks, gives, minutes, room, *seasons in wild:
        lv, hp = int(lv), int(hp)
        rule = lambda n, type, args: T('Smurf.Vo.Meta.Util.Creature.Condition', _id=n, type=type, args=str(args))
        m['monsters'][id] = body('Monster', id, f'Creature_{id}_Cursed', hp=hp, amountLimit=2, cureCost=cost(**parts(cure)), cureDrop={**loot(thanks), **drop(xp=(3 * lv, 3 * lv, 100))},
                                 fightCost=cost(energy=1), fightDrop=drop(blue=(5 * lv, 9 * lv, 100), xp=(3, 5, 100)), waitCureDuration=TIRED, status='beatable', scareRange=3,
                                 spawnConditions=by_id(rule('lv', 'isPlayerReachedLevel', lv), rule('guclu', 'isSmurfUnlocked', 'Hefty'),
                                                       *(rule(a, 'monsterSpawnActions', a) for a in ('cutDebris', 'collectSmurfiness', 'finishWorkshop'))),
                                 canSell=False, stashTabId=None)
        pet(id, lv, {}, gives, minutes, room, True)
        if seasons:
            visitors[id] = seasons[0].split()
    for id, lv, price, gives, minutes, room in shop:
        pet(id, lv, cost(**parts(price)), gives, minutes, room, False)
    for id, lv, price, room, limit, n in barns:
        price = parts(price)
        m['barns'][id] = tile('Tile.Barn', id, 'Barn_' + id, int(n), price=cost(**price), unlockLevel=int(lv), unlockType='level', smurfiness=0, continuousBuild=False, supply=int(room), limit=int(limit),
                              sellPrice=cost(blue=price.get('blue', 8 * price.get('red', 0)) // 4), stashTabId='StashBuildings_SpecialBuilding')
    m.visitors = visitors


STABLE = 'Creatures_All'                 # the client knows the shelf of the animals by this name


def collections(m):
    """Every harvest, dig, catch or craft named as a source now and then yields a prize. Runs after settle(): prizes are not materials."""
    wanted, recipes = {}, [m[k + 'Recipes'] for k in ('farming', 'mining', 'fishing', 'crafting')]
    for rank, ((_, theme, kind, points, trophies), rows) in enumerate(table('collections.txt')):
        total = 0
        for i, (id, score, reward, pieces) in enumerate(rows):
            total += int(score)
            items = {}
            for j, piece in enumerate(pieces.split(',')):
                what, _, sources = piece.partition('<')
                (what, n), = parts(what).items()
                if 'Collectable_' + what not in world.ART:
                    raise ValueError(f'collections.txt: {what} diye bir çizim yok')
                items[what] = T('Smurf.Vo.Meta.Util.Collection.Item', _id=what, amount=n, rank=j)
                m['collectables'][what] = T('Smurf.Vo.Meta.Collection.Collectable', _id=what, icon='Collectable_' + what, isActive=True, effectClassName=None, price={}, canSell=False, sellPrice={})
                stars = re.fullmatch(r'\s*atölye(\d)-(\d)\s*', sources)
                for s in [k for k, r in m['craftingRecipes'].items() if int(stars[1]) <= r['unlockHouseLevel'] <= int(stars[2])] if stars else sources.split():
                    wanted.setdefault(s, []).append(what)
            m['collections'][id] = T('Smurf.Vo.Meta.Collection.Collection', _id=id, isActive=True, points=int(score), reward=prize(reward), items=items)
        steps = [int(p) for p in points.split(',')]
        if total < steps[-1]:
            raise ValueError(f'collections.txt: {theme} en çok {total} puan verir, altın kupa {steps[-1]} istiyor')
        levels = {str(i): T('Smurf.Vo.Meta.Util.Collection.Level', _id=str(i), points=p, rewards=prize(t + ' 1')) for i, (p, t) in enumerate(zip(steps, trophies.split(',')), 1)}
        m['collectionThemes'][theme] = T('Smurf.Vo.Meta.Collection.Theme', _id=theme, isActive=True, rank=rank, type=kind, seasonLimit='', collections={r[0]: i for i, r in enumerate(rows)}, level=levels)
    for id, prizes in wanted.items():
        r = next((box[id] for box in recipes if id in box), None)
        if r is None:
            raise ValueError(f'collections.txt: {id} diye bir tarif yok')
        mins = (r['workDuration'] + r['waitDuration']) / 60
        chance = min(40, 8 + 2 * mins ** .5)
        for what in prizes:                # added last: the first product is the one a recipe window shows
            r['product'].update(drop(**{what: (1, 1, max(6, round(chance / len(prizes) ** .7)))}))


def wheel(m):
    for i, ((_, gems), rows) in enumerate(table('wheel.txt')):
        package = {}
        for n, (what, amount, odds) in enumerate(rows):          # a roller stops at the picture with exactly the amount won, so there is no from-to here
            package[f'{n}'] = T('Smurf.Vo.Meta.Item.Drop', _id=f'{n}', targetType=world.kind_of(what), targetId=what, min=int(amount), max=int(amount), odds=int(odds))
        if sum(d['odds'] for d in package.values()) != 100:
            raise ValueError(f'wheel.txt: {i + 1}. halkanın ağırlıkları 100 etmiyor')
        m['lotteries'][str(i)] = T('Smurf.Vo.Meta.Lottery', _id=str(i), ubiCredit=int(gems), drop={'0': package})


def expeditions(m):
    for (_, camp, npc, lv, price, n, shift), rows in table('explore.txt'):
        art, n = 'TreasureHunt_' + camp, int(n)
        look = grid(art, n)
        for k, d in zip(('registrationX', 'registrationY'), shift.split()):
            look[k] += int(d)
        id = camp + 'Camp'
        m['camps'][id] = world.workplace('Exploration', id, art, npc, n, int(lv), cost(blue=int(price)), 'StashBuildings_SpecialBuilding', isPremium=False, ubiCredit=0, jobTitles={},
                                         gridEntity=look, foundation=grid('TreasureHunt_Station', n), explorerIcon=f'UI_NPC_Quest_{npc}Happy' if f'UI_NPC_Quest_{npc}Happy' in world.ART else 'UI_NPC_PapaHappy')
        for region, level, spot, *finds in rows:
            x, y = map(int, spot.split())
            for rank, (mins, find) in enumerate(zip(HOURS, finds, strict=True)):
                zone = f'{region}_{mins}'
                m['zones'][zone] = world.job('Exploration', zone, id, 'TreasureHunt_' + region, mins, cost(blue=10 * round(2 + 1.2 * mins ** .5)),
                                             {**loot(find), **drop(xp=(round(4 + .8 * mins ** .5),) * 2 + (100,))}, x=x, y=y, rank=rank, unlockLevel=int(level), startDate=None, expireDate=None)
                m['zones'][zone].update(workDuration=0, waitDuration=60 * mins)          # the window shows the waiting only


def potions(m):
    (_, rows), = table('potions.txt')
    for rank, (id, lv, price, kind, value, times) in enumerate(rows):
        abroad = kind == 'increaseMaxNeighborEnergy'           # drunk while visiting, from the bar there
        if kind == 'spawnCreatures' and value not in m['monsters']:
            raise ValueError(f'potions.txt: {value} diye bir yaratık yok')
        m['potions'][id] = T('Smurf.Vo.Meta.Potion', _id=id, isActive=True, icon='Potion_' + id, stashTabId='StashConsumables_Potions', rank=rank, inNeighbor=abroad, lineUp=abroad, unlockType='level',
                             unlockLevel=int(lv), ubiCredit=0, isPremium=False, stashFrame=None, canSell=True, sellPrice=cost(blue=20), price=cost(**parts(price)),
                             buff=T('Smurf.Vo.Meta.Util.Potion.Buff', _id=id, type=kind, arg0=value, arg1='', times=int(times), cursor=None, icon='Potion_' + id))


def shelves(m, sell):
    """What the shop sells of all this, and the tabs it stands on."""
    for k, p in m['pets'].items():
        if p['price']:
            sell('Pet', p, 'Buildings_Creature')
    for b in m['barns'].values():
        sell('Barn', b, 'Buildings_Creature')
    for c in m['camps'].values():
        sell('Camp', c, 'Buildings_SpecialBuilding')
    for w in m['wonders'].values():
        sell('Wonder', w, 'Buildings_SpecialBuilding')
    for p in m['potions'].values():
        sell('Potion', p, 'Potions')
