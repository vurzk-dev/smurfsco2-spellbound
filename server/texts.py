"""Build the gettext catalogue the client downloads from data/<language>/*.txt (plain 'key=text' files)."""
import os, struct

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
LANGS = ('tr', 'es')                    # whatever a language lacks is shown in the first one
HEADS = {'House': ['Asset_House_'], 'NPC': ['Script_NPC_'], 'Avatar': ['Script_Avatar_'], 'Decoration': ['Asset_Decoration_'],
         'Resource': ['Asset_Resource_', 'Asset_Crop_', 'Asset_Craft_'],      # a crop or recipe is named after what it yields
         'Farmland': ['Asset_Farmland_'], 'Workshop': ['Asset_Workshop_'], 'Mine': ['Asset_Mine_'], 'Pond': ['Asset_Pond_'],
         'Tool': ['Asset_Ore_'], 'Bait': ['Asset_Fish_'], 'Monster': ['Asset_Monster_'], 'Pet': ['Asset_Pet_'],
         'Barn': ['Asset_Barn_'], 'Collectable': ['Asset_Collectable_'], 'Collection': ['Asset_Collection_'], 'Theme': ['Asset_Theme_'], 'Zone': ['Asset_Zone_'], 'Camp': ['Asset_Camp_'],
         'Potion': ['Asset_Potion_'], 'Category': ['Asset_Category_'], 'Dealer': ['Asset_Dealer_'], 'Wonder': ['Asset_Wonder_'], 'Star': ['Asset_Star_'], 'Shard': ['Asset_Shard_']}

LENGTHS = ('_5', '_30', '_120', '_240', '_480', '_1320')        # every region is a treasure hunt of each length


def sections(name, lang=LANGS[0]):
    prefix = ''
    with open(os.path.join(DIR, lang, name), encoding='utf8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('['):
                prefix = line[1:-1]
            elif line and not line.startswith('#'):
                key, text = line.split('=', 1)
                yield prefix, key, text


def language(locale):
    return locale[:2] if locale[:2] in LANGS else LANGS[0]


def catalogue(extra, lang=LANGS[0]):
    """extra: {language: {key: text}}, the texts of today's quests"""
    t = {}
    for lg in dict.fromkeys((LANGS[0], lang)):
        for p, k, v in sections('names.txt', lg):
            for head in HEADS[p]:
                for tail in LENGTHS if p == 'Zone' else ('',):
                    t[head + k + tail + '_Title'] = t[head + k + tail + '_Description'] = v
        t.update((p + k, v) for p, k, v in sections('interface.txt', lg))      # a longer description may stand here
        t.update(extra[lg])
    return t


def mo(extra, lang):
    t = {'': 'Content-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=1; plural=0;\n', **catalogue(extra, lang)}
    items = sorted((k.encode(), v.encode()) for k, v in t.items())
    n, pos, heads, blob = len(items), 28 + 16 * len(items), ([], []), b''
    for col in (0, 1):
        for it in items:
            heads[col].append(struct.pack('<2I', len(it[col]), pos + len(blob)))
            blob += it[col] + b'\0'
    return struct.pack('<7I', 0x950412DE, 0, n, 28, 28 + 8 * n, 0, 28 + 16 * n) + b''.join(heads[0] + heads[1]) + blob
