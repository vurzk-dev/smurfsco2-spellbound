"""Quests and events, built from data/gorevler.txt and data/etkinlikler.txt.
Daily quests, seasonal quests and weekly events carry their date in the id, so each day has its own tables."""
import datetime as dt, math, time
import stars, texts, world
from amf import Obj as T
from world import by_id, cost, drop

DAILY, WEEK = 'Gunluk_', 'Hafta_'
NAMES = {lg: {(p, k): v for p, k, v in texts.sections('isimler.txt', lg)} for lg in texts.LANGS}
MOOD = {'Farmer': ('Regular_01', 'Happy'), 'Papa': ('Think', 'Happy'), 'Tracker': ('Happy', 'Happy'), 'Archeologist': ('Happy', 'Happy')}
RESCUE = 'Kurtar_'                     # the quest that turns a Smurf from stone back to life, followed by his id
BEGIN = ('Baslangic_', 'Evsiz_')       # the chains of the very beginning
DONE, PAID = 'done', 'paid'             # what the client puts in place of a task's number
# verb -> counted action, recipe table, item type of the recipe, name section
COUNTED = {'hasat': ('HarvestAction', 'farmingRecipes', 'Farming_Recipe', 'Resource'),
           'üret': ('FinishCraftAction', 'craftingRecipes', 'Crafting_Recipe', 'Resource'),
           'kaz': ('FinishMiningAction', 'miningRecipes', 'Mining_Recipe', 'Tool'),
           'tut': ('FinishFishingAction', 'fishingRecipes', 'Fishing_Recipe', 'Bait')}
PLAIN = {'yen': ('DefeatMonsterAction', 'Creature_Squirrel_Cursed_Icon', 5), 'iyileştir': ('CureMonsterAction', 'UI_Tab_Creature', 10),
         'keşfet': ('FinishWorkOnSafariAction', 'TreasureHunt_TopTipIcon', 10),
         'ziyaret': ('FinishVisitNeighborAction', 'UI_NPCQuestIcon_GrouchySmurf', 5), 'dilek': ('PrayWonderAction', 'Wonder_GemPond_Lv1_Icon', 8),
         'topla': ('CollectHouseAction', 'UI_SubTab_SmurfHouses', 1),
         'temizle': ('ClearDebrisAction', 'Debris_Weed1_Full', 1),
         'arazi': ('UnlockMapAreaAction', 'Resource_SmurfinessBig', 10)}
# What a task says: {n} how many, {what} the name, {item} the name inside a sentence, {s} and {v} Spanish plurals
SAY = {'tr': {'hasat': '{n} tarla {what} hasat et', 'üret': '{n} {what} üret', 'kaz': '{what} ile {n} kez kaz', 'tut': '{what} ile {n} kez balık tut',
              'topla': 'Evlerden {n} kez gelir topla', 'temizle': '{n} çalı çırpı temizle', 'arazi': '{n} lanetli araziyi kurtar',
              'kur': 'Köyde {n} tane {what} olsun', 'kur1': 'Kur: {what}', 'yükselt': '{what}: {n}. seviye',
              'teslim': '{n} {what} teslim et', 'biriktir': 'Sandıkta {n} {what} olsun', 'seviye': '{n}. seviyeye ulaş', 'zincir': '{what}: {n} görev',
              'taş': '{what}', 'konuş': '{what} ile konuş', 'yen': '{n} lanetli hayvanı yen', 'iyileştir': '{n} hayvanı iyileştir', 'keşfet': '{n} kez hazine avına çık', 'ziyaret': '{n} komşunun işini bitir', 'dilek': 'Harikada {n} dilek tut',
              'evcilleştir': '{n} {what} evcilleştir', 'bul': '{n} {what} bul'},
       'es': {'hasat': 'Cosecha {item} x{n}', 'üret': 'Prepara {item} x{n}', 'kaz': 'Excava {n} {v} con {item}', 'tut': 'Pesca {n} {v} con {item}',
              'topla': 'Recoge {n} {v} en las casas', 'temizle': 'Limpia {n} resto{s} de maleza', 'arazi': 'Libera {n} terreno{s} maldito{s}',
              'kur': 'Ten {n}: {what}', 'kur1': 'Construye: {what}', 'yükselt': '{what}: nivel {n}',
              'teslim': 'Entrega {item} x{n}', 'biriktir': 'Reúne {item} x{n}', 'seviye': 'Alcanza el nivel {n}', 'zincir': '{what}: {n} misi{ones}',
              'taş': '{what}', 'konuş': 'Habla con {what}', 'yen': 'Vence a {n} animal{es} maldito{s}', 'iyileştir': 'Cura a {n} animal{es}', 'keşfet': 'Sal {n} {v} a buscar tesoros', 'ziyaret': 'Ayuda del todo a {n} vecino{s}', 'dilek': 'Pide {n} deseo{s} a una maravilla',
              'evcilleştir': 'Domestica: {item} x{n}', 'bul': 'Busca {item} x{n}'}}
# META table -> container on the map, item type in the shop, name section
PLACES = {'houses': ('houses', 'House', 'House'), 'farmingWorkshops': ('farmlands', 'Farming_Workshop', 'Farmland'),
          'craftingWorkshops': ('workshops', 'Crafting_Workshop', 'Workshop'), 'miningWorkshops': ('mines', 'Mining_Workshop', 'Mine'),
          'fishingWorkshops': ('ponds', 'Fishing_Workshop', 'Pond'), 'decorations': ('decorations', 'Decoration', 'Decoration'),
          'wonders': ('wonders', 'Wonder', 'Wonder'), 'barns': ('barns', 'Barn', 'Barn'), 'camps': ('camps', 'Camp', 'Camp')}
SHARD = 'yıldız'                        # in a prize: the shard a rescued Smurf leaves for the stars that save Papa (stars.py)
MONEY = {'mavi': 'blue', 'kırmızı': 'red', 'şirinlik': 'smurfiness', 'xp': 'xp'}


def midnight(day):
    """Start of a local day as the UTC stamp the client reads."""
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.mktime(day.timetuple())))


def portrait(npc, happy):
    art = f'UI_NPC_{"" if npc == "Papa" else "Quest_"}{npc}{MOOD.get(npc, ("Regular", "Happy"))[happy]}'
    if art not in world.ART:
        raise ValueError(f'no portrait for {npc}')
    return art


def face(npc):
    return 'UI_QuestIcon_Papa' if npc == 'Papa' else f'UI_NPCQuestIcon_{npc}' + ('' if npc == 'Smurfette' else 'Smurf')


class Book:
    """Everything that is on offer on one day."""

    def __init__(self, m, day=None):
        self.m, self.quests, self.chains, self.events = m, {}, {}, {}
        self.texts = {lg: {} for lg in texts.LANGS}
        self.talks = {}                  # what is said in the village itself, when a quest sends the player to somebody
        self.lines = {lg: {head[0]: rows for head, rows in world.table(f'{lg}/konusmalar.txt')} for lg in texts.LANGS}
        self.told = {}                   # ('es', 'Gun', '2') -> rows of texts; ('es', 'Mevsim', 'Bahar', 'simge') -> the text of the event's icon
        for lg in texts.LANGS[1:]:
            for head, rows in world.table(f'{lg}/gorevler.txt') + world.table(f'{lg}/etkinlikler.txt') + world.table(f'{lg}/kurtarma.txt'):
                self.told[(lg, *head[:2])] = rows
                self.told[(lg, *head[:2], 'simge')] = [head[2:]]
        self.day = day = day or dt.date.today()
        for id, r in m['craftingRecipes'].items():                # most are named after what they yield; the rest needs a name of its own
            what, pack = next(iter(r['product'].items()))              # a prize for the collections may follow
            n, kind = pack[what]['min'], pack[what]['targetType']
            if id != what or kind != 'Resource' or n > 1:
                self.put((f'Asset_Craft_{id}_Title', f'Asset_Craft_{id}_Description'), {lg: NAMES[lg][kind, what] + (f' x{n}' if n > 1 else '') for lg in texts.LANGS})
        rescues = world.table('kurtarma.txt')
        last = {}
        for head, rows in world.table('gorevler.txt'):
            id, npc, level, after, color = head
            ids = self.chain(id, (id,), [[npc, *r] for r in rows], int(level), None if after == '-' else last[after], color, 1 if id == 'Papa' or id + '_' in BEGIN else 2)
            last[id] = ids[-1]
        # the client holds back every quest above priority 1 while five are open; rescues never have to wait for that
        for (_, npc, level, after), rows in rescues:
            if after == 'yıldız':                                  # Papa: no quest, the Magic Stars save him
                told = {lg: t[0] for lg, t in self.tell(('Kurtar', npc), 0, rows[0]).items()}
                self.put((f'Script_NPC_{npc}_Cursed_Description',), told)
                continue
            before = [] if after == '-' else [after]
            title, *rest, prize = rows[0]
            self.quest(RESCUE + npc, ('Kurtar', npc), 0, 'Papa', title, *rest, f'{prize}, {SHARD} 1', level=int(level), after=before, color='blue', priority=1, rescues=npc)
            self.chains[RESCUE + npc] = T('Smurf.Vo.Meta.Util.Quest.Chain', _id=RESCUE + npc, quests={RESCUE + npc: 0}, icon=face(npc), rewardIcon=face(npc))
            titles = {lg: self.texts[lg][f'Script_Quest_{RESCUE + npc}_Title'] for lg in texts.LANGS}
            self.put((f'Script_QuestChain_{RESCUE + npc}_Title', f'Script_QuestChain_{RESCUE + npc}_Description'), titles)
            self.put((f'Script_NPC_{npc}_Cursed_Description',), {lg: SAY[lg]['taş'].format(what=t) for lg, t in titles.items()})
        for id in {q for head, _ in rescues for q in [head[3]] if q not in ('-', 'yıldız')} - set(self.quests):
            raise ValueError(f'kurtarma.txt: {id} diye bir görev yok')
        weeks, daily = [], []
        for head, rows in world.table('etkinlikler.txt'):
            if head[0] == 'Hafta':
                weeks = rows
            elif head[0] == 'Gun':
                daily.append((head[1], rows))
            else:
                self.season(day, rows, *head[1:])
        for i, (level, rows) in enumerate(daily):
            id = f'{DAILY}{day:%Y%m%d}_{i + 1}'
            n = day.toordinal() % len(rows)
            self.quest(id, ('Gun', level), n, *rows[n], level=int(level), after=None, color='yellow', priority=1, until=day + dt.timedelta(1))
        monday = day - dt.timedelta(day.weekday())
        n = monday.toordinal() // 7 % len(weeks)
        title, work, scale, icon, tab = weeks[n]
        self.events['SmurfSpin'] = T('Smurf.Vo.Meta.Event', _id='SmurfSpin', template=None, slot=9, rank=9, startDate=midnight(day - dt.timedelta(400)), expireDate=midnight(day + dt.timedelta(400)),
                                     isActive=True, icon='spin_icon', goodsId=None, autoPopup=False, type='SmurfSpin', scales={}, preEffects={}, postEffects={}, terms={}, enableOnce=False, saleMask={},
                                     countdown=False, visitReward=None)
        self.event(f'{WEEK}{monday:%Y%m%d}', self.tell(('Hafta',), n, [title]), icon, tab, monday, monday + dt.timedelta(7), 0, {work: float(scale)})

    # --- texts ---
    def tell(self, where, i, own):
        """{language: texts}: our own, and the i-th row of the same section in the other languages (our own again while one is missing)."""
        out = {texts.LANGS[0]: own}
        for lg in texts.LANGS[1:]:
            rows = self.told.get((lg, *where), [])
            out[lg] = rows[i] if i < len(rows) and len(rows[i]) == len(own) else own
        return out

    def say(self, verb, n, *name):
        """{language: sentence}; name is a section and an id of isimler.txt"""
        out = {}
        for lg in texts.LANGS:
            what = NAMES[lg].get(name) or NAMES[texts.LANGS[0]][name] if name else ''
            one = n == 1
            out[lg] = SAY[lg][verb].format(n=n, what=what, item=what[:1].lower() + what[1:], s='' if one else 's', es='' if one else 'es', v='vez' if one else 'veces', ones='ón' if one else 'ones')
        return out

    def put(self, keys, by_lang):
        for lg, text in by_lang.items():
            self.texts[lg].update(dict.fromkeys(keys, text))

    # --- quests ---
    def chain(self, id, where, rows, level, after, color, priority, until=None):
        ids = []
        for i, row in enumerate(rows):
            qid = f'{id}_{i + 1}'
            self.quest(qid, where, i, *row, level=level, after=ids[-1] if ids else after, color=color, priority=priority, until=until)
            ids.append(qid)
        npc = rows[-1][0]
        self.chains[id] = T('Smurf.Vo.Meta.Util.Quest.Chain', _id=id, quests={q: i for i, q in enumerate(ids)}, icon=face(npc), rewardIcon=face(npc))
        self.put((f'Script_QuestChain_{id}_Title', f'Script_QuestChain_{id}_Description'), self.say('zincir', len(ids), 'NPC', npc))
        return ids

    def quest(self, id, where, row, npc, title, say, done, todo, prize, level, after, color, priority, until=None, rescues=None):
        """rescues: the Smurf who comes back to life when this is done"""
        try:
            tasks = by_id(*(self.task(f't{i}', f'Script_Task_{id}_{i}', *t.split()) for i, t in enumerate(todo.split(','))))
            reward = self.reward(prize)
        except (KeyError, ValueError, TypeError) as e:
            raise ValueError(f'görev "{title}": {e}') from e
        rule = lambda id, type, args: T('Smurf.Vo.Meta.Util.Quest.Assertion', _id=id, type=type, args=str(args), operator=None, targetValue=None)
        after = after if isinstance(after, list) else [after] if after else []
        after = after + [RESCUE + n for n in sorted(self.crew(npc, todo)) if RESCUE + n not in after]
        x, y = world.block(*world.STOOD[rescues]) if rescues else min(world.START)
        land = [] if (x, y) in world.START else [rule('arazi_ok', 'isAreaUnlocked', f'{x},{y}')]        # first the curse has to leave the land he stands on
        terms = by_id(rule('lv_ok', 'isPlayerReachedLevel', level), *land, *(rule(f'q{i}_ok', 'isQuestFinished', q) for i, q in enumerate(after)))
        wakes = by_id(T('Smurf.Vo.Meta.Util.Quest.Effect', _id='uyan', type='unlockSmurf', args=rescues)) if rescues else {}
        self.quests[id] = T('Smurf.Vo.Meta.Quest', _id=id, isActive=True, preEffects={}, postEffects=wakes, tasks=tasks, drop=reward, icon=face(rescues or npc),
                            condition=T('Smurf.Vo.Meta.Util.Quest.Condition', _id=id, terms=terms, expression='&&'.join(terms)),
                            iconCanvas='quest_iconbg_' + color, iconForeground=None, expireDate=until and midnight(until), priority=priority,
                            avatarIcon=portrait(npc, 0), finishIcon=portrait(npc, 1))
        for lg, told in self.tell(where, row, [title, say, done]).items():
            self.texts[lg].update(zip((f'Script_Quest_{id}_Title', f'Script_Quest_{id}_Description', f'Script_Quest_{id}_Complete'), told))

    def crew(self, npc, todo):
        """Who must not be stone for a quest: the one who speaks (Papa speaks from inside the stone) and those who make what it asks for."""
        who = {npc} - {'Papa'}
        for words in (t.split() for t in todo.split(',')):
            who |= {words[1]} if words[0] == 'konuş' else {'Hefty'} if words[0] in ('yen', 'evcilleştir') else set()
            who |= {'Wild'} if words[0] in ('iyileştir', 'evcilleştir') else set()
            for jobs, places in (('farmingRecipes', 'farmingWorkshops'), ('craftingRecipes', 'craftingWorkshops'),
                                 ('miningRecipes', 'miningWorkshops'), ('fishingRecipes', 'fishingWorkshops')):
                if words[0] in (*COUNTED, 'teslim') and words[1] in self.m[jobs]:
                    who.add(self.m[places][self.m[jobs][words[1]]['workshopId']]['npcId'])
        return who - {None}

    def place(self, id):
        return next((t for t in PLACES if id in self.m[t]), None) or self.unknown(id)

    def unknown(self, id):
        raise ValueError(f'"{id}" bilinmiyor')

    def talk(self, id, npc):
        """One conversation: the Smurf gets a question mark, and says his lines one after another when the player clicks on him."""
        own = self.lines[texts.LANGS[0]].get(id)
        if not own:
            raise ValueError(f'konusmalar.txt: [{id}] yok')
        steps = {str(i): T('Smurf.Vo.Meta.Util.Tutorial.Step', _id=str(i), type='showDialogue', args=f'{npc},speak', soundClassName=None) for i in range(len(own))}
        self.talks[id] = T('Smurf.Vo.Meta.Tutorial', _id=id, steps=steps, preEffects={}, postEffects={})
        for lg in texts.LANGS:
            rows = self.lines[lg].get(id, own)
            for i, (line,) in enumerate(rows if len(rows) == len(own) else own):
                self.texts[lg].update(dict.fromkeys((f'Script_Tutorial_{id}_Step_{i}_Title', f'Script_Tutorial_{id}_Step_{i}_Description'), line))

    def task(self, id, key, verb, *a):
        if verb == 'konuş':
            a = (*a, 1)
        n, m, hint, op = int(a[-1]), self.m, ('empty', ''), '>='
        what = a[0] if len(a) > 1 else None
        if verb in COUNTED:
            action, table, kind, names = COUNTED[verb]
            r = m[table].get(what) or self.unknown(what)
            rule, icon = ('getCounter', f'{action},{what}'), r['icon']
            gems, hint = n * math.ceil((r['workDuration'] + r['waitDuration']) / 1800), ('openWorkshopByRecipe', f'{kind},{what}')
            name = names, what
            if verb == 'hasat':
                hint = ('popupShopAndGoto', f'{kind}#{what}')
        elif verb in PLAIN:
            action, icon, gems = PLAIN[verb]
            rule, gems, name = ('getCounter', action), gems * n, ()
            if verb in ('yen', 'iyileştir'):
                hint = 'popupShopAndGoto', 'Potion#GiantSnailBait'         # the first bait; animals also come on their own
        elif verb == 'kur':
            table = self.place(what)
            box, kind, names = PLACES[table]
            t = m[table][what]
            rule, icon, name = ('getBuildingAmount', f'{box},{what}'), t['icon'], (names, what)
            price = sum(c['amount'] for c in t['price'].values())
            verb = 'kur1' if n == 1 else verb
            gems, hint = n * math.ceil(price / 150), ('popupShopAndGoto', f'{kind}#{what}')
        elif verb == 'yükselt':
            wonder = what in m['wonders']
            h = m['wonders' if wonder else 'houses'].get(what) or self.unknown(what)
            rule, icon, name, gems = ('hasWonderAtLevel' if wonder else 'hasHouseAtLevel', f'{what},{n}'), h['icon'], ('Wonder' if wonder else 'House', what), 10 * n
            hint = hint if wonder else ('popupUpgradeHouse', what)
            op = None
        elif verb in ('teslim', 'biriktir'):
            r = m['resources'].get(what) or self.unknown(what)
            rule, icon, name, gems = ('collectAndRemove' if verb == 'teslim' else 'getStashedItemAmount', f'Resource,{what}'), r['icon'], ('Resource', what), math.ceil(n * r['ubiCredit'])
            if what in m['craftingRecipes']:
                hint = 'openWorkshopByRecipe', f'Crafting_Recipe,{what}'
        elif verb == 'konuş':
            talk = key.removeprefix('Script_Task_')
            self.talk(talk, what)
            rule, icon, name, gems, op = ('talkTo', f'{what},{talk}'), face(what), ('NPC', what), 3, None
        elif verb == 'evcilleştir':
            p = m['pets'].get(what) or self.unknown(what)
            rule, icon, name, gems = ('getPetAmount', what), p['icon'], ('Pet', what), 15 * n
            hint = next((('popupShopAndGoto', f'Potion#{k}') for k, d in m['potions'].items() if d['buff']['arg0'] == what), hint)
        elif verb == 'bul':
            p = m['collectables'].get(what) or self.unknown(what)
            rule, icon, name, gems = ('getCollectableAmount', what), p['icon'], ('Collectable', what), 5 * n
            hint = next((('popupShopAndGoto', f'{kind}#{r}') if box == 'farmingRecipes' else ('openWorkshopByRecipe', f'{kind},{r}')      # where it turns up
                         for _, box, kind, _ in COUNTED.values() for r in m[box] if what in m[box][r]['product']), hint)
        elif verb == 'seviye':
            rule, icon, name, gems, op = ('isPlayerReachedLevel', str(n)), 'Resource_XPIconBig', (), 10 * n, None
        else:
            self.unknown(verb)
        self.put((key, key + '_Title', key + '_Description'), self.say(verb, n, *name))
        return T('Smurf.Vo.Meta.Util.Quest.Task', _id=id, type=rule[0], args=rule[1], operator=op, targetValue=str(n) if op else None, icon=icon,
                 skipPrice=gems, hint=T('Smurf.Vo.Meta.Util.Quest.Hint', _id=id, type=hint[0], args=hint[1]), l10nKey=key)

    def reward(self, prize):
        out = {}
        for id, n in (p.split() for p in prize.split(',')):
            kind, id = (('Currency', MONEY[id]) if id in MONEY else ('credit', 'credit') if id == 'elmas' else ('Shard', stars.THANKS) if id == SHARD else
                        ('Resource', id) if id in self.m['resources'] else ('Decoration', id) if id in self.m['decorations'] else self.unknown(id))
            out[id] = {id: T('Smurf.Vo.Meta.Item.Drop', _id=id, targetType=kind, targetId=id, min=int(n), max=int(n), odds=100)}
        return out

    # --- events ---
    def event(self, id, title, icon, tab, start, end, rank, scales):
        if icon not in world.ART or tab not in self.m['shopTabs']:
            raise ValueError(f'etkinlik "{title[texts.LANGS[0]][0]}": simge ya da sekme bilinmiyor')
        self.events[id] = T('Smurf.Vo.Meta.Event', _id=id, template=tab, slot=rank, rank=rank, startDate=midnight(start), expireDate=midnight(end), isActive=True,
                            icon=icon, goodsId=None, autoPopup=False, type='shop', scales=scales, preEffects={}, postEffects={}, terms={},
                            enableOnce=False, saleMask={}, countdown=True, visitReward=None)
        self.put((f'UI_Event_{id}_Title', f'UI_Event_{id}_Description'), {lg: t[0] for lg, t in title.items()})

    def season(self, day, rows, id, first, last, level, title, icon, tab):
        for year in (day.year - 1, day.year):
            start = dt.date(year, *map(int, first.split('-')))
            end = dt.date(year + (last < first), *map(int, last.split('-'))) + dt.timedelta(1)
            if start <= day < end:
                self.chain(f'{id}_{year}', ('Mevsim', id), rows, int(level), None, 'pink', 1, end)
                self.event(f'{id}_{year}', self.tell(('Mevsim', id, 'simge'), 0, [title]), icon, tab, start, end, 1, {})


def scales(event):
    """How much faster work started during a weekly event goes; the client names the event it applied."""
    try:
        days = (dt.date.today() - dt.datetime.strptime(event[len(WEEK):], '%Y%m%d').date()).days
    except (TypeError, ValueError):
        return {}
    weeks = next(rows for head, rows in world.table('etkinlikler.txt') if head[0] == 'Hafta')
    title, work, scale, *_ = weeks[(dt.date.today().toordinal() - days) // 7 % len(weeks)]
    return {work: float(scale)} if 0 <= days < 8 else {}       # a village left open over Monday keeps last week's event until it is reloaded


def in_stone(quests):
    """The same quests while Papa Smurf is stone: he has his statue's face."""
    swap = {portrait('Papa', 0): 'UI_NPC_Quest_PapaCursed', portrait('Papa', 1): 'UI_NPC_Quest_PapaCursed', face('Papa'): 'UI_NPCQuestIcon_CursedPapaSmurf'}
    out = {}
    for id, q in quests.items():
        out[id] = T(q.alias, **q)
        out[id].update({k: swap[q[k]] for k in ('icon', 'avatarIcon', 'finishIcon', 'rewardIcon') if q.get(k) in swap and (id, k) != (RESCUE + 'Papa', 'finishIcon')})
    return out


def target(task):
    return int(task['targetValue']) if task['targetValue'] else 0


def gems(task, value):
    """UserTaskVO.updateSkipPrice"""
    n = target(task)
    return math.ceil((n - value) / n * task['skipPrice']) if n else task['skipPrice']
