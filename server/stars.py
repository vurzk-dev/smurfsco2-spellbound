"""Magic Stars: the client's own way to save Papa Smurf. Each star is made of coloured shards; once all are whole, the window behind the star button frees him.
Which shards make which star is ours. The white one comes only with a rescued Smurf and as many are needed as there are Smurfs, so Papa stays the last."""
import quests, world
from amf import Obj as T
from world import ART, by_id

STARS = {'StarOfLove': ('Red', 'Pink', 'Lilac', 'Purple', 'Fawn'), 'StarOfWisdom': ('Blue', 'Azure', 'Cyan', 'Gray', 'White'), 'StarOfArtisan': ('Green', 'Yellow', 'Orange', 'Brown')}
THANKS = 'WhiteMagicShard'               # what every rescued Smurf leaves behind
FOUND = [c + 'MagicShard' for colours in STARS.values() for c in colours if c + 'MagicShard' != THANKS]
LUCK = 4                                 # percent for each colour whenever a house is emptied
PRIZE = dict(blue=10000, red=200, xp=1000)


def fill(m):
    m['stars'] = by_id(*(T('Smurf.Vo.Meta.Papa.Star', _id=s, icon='Resource_' + s, rank=i, shards={c + 'MagicShard': k for k, c in enumerate(colours)}) for i, (s, colours) in enumerate(STARS.items())))
    m['shards'] = by_id(*(T('Smurf.Vo.Meta.Papa.Shard', _id=s, icon='Resource_' + s) for s in [*FOUND, THANKS]))
    if lost := {v['icon'] for box in ('stars', 'shards') for v in m[box].values()} - set(ART):
        raise ValueError(f'no art for {lost}')
    m['config'].update(shardGoals=len(world.NPCS) - 1, savePapaLevel=world.wake_level()['Papa'])
    item = lambda id, kind, n, odds: T('Smurf.Vo.Meta.Item.Drop', _id=id, targetType=kind, targetId=id, min=n, max=n, odds=odds)
    for c in m['houseCollects'].values():
        c['collectDrop']['shard'] = by_id(*(item(s, 'Shard', 1, LUCK) for s in FOUND), item('empty', 'empty', 0, 100 - LUCK * len(FOUND)))


class Stars:
    """The part of a village that is about the stars."""

    def count_shards(self):
        """Villages from before the stars have saved Smurfs without getting a shard for it."""
        done, box = self.profile['counter']['finishedQuests'], self.profile['shards']
        saved = sum(quests.RESCUE + n in done for n in world.NPCS if n != 'Papa')
        if saved > box.get(THANKS, 0):
            box[THANKS] = saved
        self.profile['isPapaUnlocked'] = not self.stone('Papa')            # the star button is there as long as he is stone

    def save_papa(self, m):
        if not self.stone('Papa'):
            raise ValueError('Papa Smurf is alive already')
        short = [s for s in m['shards'] if self.profile['shards'].get(s, 0) < m['config']['shardGoals']]
        if short or self.profile['level'] < m['config']['savePapaLevel']:
            raise ValueError('the stars are not whole yet: ' + ', '.join(short))
        self.wake(quests.RESCUE + 'Papa')
        self.profile['isPapaUnlocked'] = True
        self.profile['counter']['finishedQuests'][quests.RESCUE + 'Papa'] = world.now()
        for id, n in PRIZE.items():
            self.add('Currency', id, n)
        c = self.profile['currencies']
        self.news = [T(c.alias, **c)]
        return True
