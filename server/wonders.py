"""Wonders: big buildings that grow in stages and grant a wish every few hours (data/harikalar.txt).
The client sold the stages for real money through the page around it. Here that page asks us, and things from the chest pay (see menu.js)."""
import time
import extras, texts, world
from amf import Obj as T
from world import cost, grid, parts, table, tile

PLACED, GATHERED, _, FINISHED = range(4)
DAY = 86400
EARLY = 5                               # seconds of clock difference forgiven


def fill(m):
    for (id, lv, price, n, minutes, wishes, again), rows in table('harikalar.txt'):
        n, levels, art = int(n), {}, 'Wonder_' + id
        for i, (need, fee, gives) in enumerate(rows, 1):
            levels[str(i)] = T('Smurf.Vo.Meta.Util.Wonder.Level', _id=str(i), gridEntity=grid(f'{art}_Lv{i}', n), speedUpUbiCredit=1, prayMax=int(wishes), prayInterval=60 * int(minutes),
                               prayDrop=extras.loot(gives), prayCost=cost(**parts(fee)), upgradeCost=cost(**parts(need)), upgradeDrop={}, neighborInspectDrop={}, neighborReplayDrop={},
                               upgradeUsdCredit=1)                # not asked for: without a price in dollars the button stays away
        price = cost(**parts(price))
        m['wonders'][id] = w = tile('Tile.Wonder', id, f'{art}_Base', n, icon=f'{art}_Lv1_Icon', price=price, unlockLevel=int(lv), unlockType='level', smurfiness=0, canSell=False, sellPrice={},
                                    stashTabId='StashBuildings_SpecialBuilding', continuousBuild=False, levels=levels, stepAmount=0, stepCost={}, jobTitles={}, backgroundArtClass='ShareImage_Background_UpgradeBuildingAndHouse')      # scenery; the window draws the wonder's blue outline over it
        w.again = cost(**parts(again))


class Wonders:
    """The same for the rules; mixed into game.Game."""

    def wonder_action(self, m, method, a):
        box, sent = self.map['wonders'], a[0]
        if method in ('build', 'place'):
            meta, key = m['wonders'][sent['metaId']], f"Wonder#{sent['metaId']}"
            if any(w['metaId'] == meta['_id'] for w in box.values()) or method == 'build' and key in self.profile['stash']:
                raise ValueError('there is one already')
            old = self.profile['stash'].get(key, {})
            self.pay(meta['price']) if method == 'build' else self.add('Wonder', meta['_id'], -1)
            box[sent['_id']] = T('Smurf.Vo.User.Tile.Wonder', _id=sent['_id'], metaId=meta['_id'], type='Wonder', x=sent['x'], y=sent['y'], isFlipped=bool(sent.get('isFlipped')), isCursed=False, hired={},
                                 currentStep=0, buildStatus=old.get('buildStatus', PLACED), level=old.get('level', 0), prayCount=old.get('prayCount', 0), lastPrayDate=old.get('lastPrayDate', world.now(-DAY)))
            return True
        w = box[sent['_id']]
        meta = m['wonders'][w['metaId']]
        step = meta['levels'].get(str(w['level']))
        if method in ('move', 'flip'):
            w.update(x=sent['x'], y=sent['y'], isFlipped=bool(sent.get('isFlipped')))
        elif method == 'gather' and w['buildStatus'] == PLACED:
            self.pay(meta['levels']['1']['upgradeCost'])
            w['buildStatus'] = GATHERED
        elif method == 'complete' and w['buildStatus'] == GATHERED:
            w.update(buildStatus=FINISHED, level=1, prayCount=0, lastPrayDate=world.now(-DAY))
        elif method == 'stash' and w['buildStatus'] == FINISHED:
            del box[w['_id']]
            key = f"Wonder#{meta['_id']}"
            self.profile['stash'][key] = T('Smurf.Vo.User.WonderItem', _id=key, targetType='Wonder', targetId=meta['_id'], amount=1, hired={}, **{k: w[k] for k in ('level', 'buildStatus', 'lastPrayDate', 'prayCount')})
        elif method == 'pray' and step:
            if w['prayCount'] >= step['prayMax'] or self.wish_wait(w, step) > EARLY:
                raise ValueError('no wish to make now')
            self.pay(step['prayCost'])
            self.earn(a[1])
            w.update(prayCount=w['prayCount'] + 1, lastPrayDate=world.now())
            self.count('PrayWonderAction')
        elif method == 'cooldownPray' and step:
            self.add('credit', 'credit', -max(1, -int(-self.wish_wait(w, step) * step['speedUpUbiCredit'] // 3600)))
            w['lastPrayDate'] = world.now(-DAY)
        else:
            return False
        return True

    def wish_wait(self, w, step):
        return world.then(w['lastPrayDate']) + step['prayInterval'] - time.time()

    def next_stage(self, m, id, says, pay=False):
        """For the window of the page: what the next stage of this wonder takes, or new wishes once it is complete. pay: take it.
        The client then grows the wonder by itself; what was paid reaches it with the next getUpdate."""
        meta, w = m['wonders'][id], next(w for w in self.map['wonders'].values() if w['metaId'] == id)
        step = meta['levels'].get(str(w['level'] + 1)) if w['buildStatus'] == FINISHED else None
        if w['buildStatus'] != FINISHED:
            raise ValueError(f'{id} is not built yet')
        need = step['upgradeCost'] if step else meta.again
        c, stash = self.profile['currencies'], self.profile['stash']
        rows = []
        for r in need.values():
            money = r['targetType'] == 'Currency'
            has = c[r['targetId']] if money else stash.get(f"{r['targetType']}#{r['targetId']}", {}).get('amount', 0)
            art = {'blue': 'Resource_BlueFavorBig', 'smurfiness': 'Resource_SmurfinessBig'}[r['targetId']] if money else f"Resource_{r['targetId']}"
            rows.append(dict(name=says[f"Asset_{'Currency' if money else 'Resource'}_{r['targetId']}_Title"], icon=f'/static/artclass/{art}.png', need=r['amount'], have=has))
        if pay:
            self.pay(need)
            w.update(level=w['level'] + bool(step), prayCount=0, lastPrayDate=world.now(-DAY))
            self.news = [T(c.alias, **c)] + [T('Smurf.Vo.User.Item', _id=k, targetType=r['targetType'], targetId=r['targetId'], amount=stash.get(k, {}).get('amount', 0))
                                             for r in need.values() if r['targetType'] != 'Currency' for k in [f"{r['targetType']}#{r['targetId']}"]]
            self.save()
        return dict(title=says[f'Asset_Wonder_{id}_Title'], level=w['level'], refill=step is None, rows=rows, ready=all(r['have'] >= r['need'] for r in rows))
