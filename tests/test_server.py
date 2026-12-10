"""Unit tests for the Smurf & Co: Spellbound local Flask/AMF3 server."""

import os
import shutil
import struct
import tempfile
import unittest

import pyamf
from pyamf import remoting

import app as srv
import game_data


class ServerTests(unittest.TestCase):
    def setUp(self):
        self._orig_saves = srv.SAVES_DIR
        self.tmp_dir = tempfile.mkdtemp(prefix='smurfs_test_')
        srv.SAVES_DIR = self.tmp_dir
        self.client = srv.app.test_client()

    def tearDown(self):
        srv.SAVES_DIR = self._orig_saves
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_sanitize_uid_blocks_path_traversal(self):
        self.assertEqual(srv._sanitize_uid('../etc/passwd'), 'etcpasswd')
        self.assertEqual(srv._sanitize_uid('///'), 'guest')
        self.assertEqual(srv._sanitize_uid('player_01-ok'), 'player_01-ok')

    def test_null_asset_and_favicon_return_204(self):
        self.assertEqual(self.client.get('/assets//library/null').status_code, 204)
        self.assertEqual(self.client.get('/assets/null').status_code, 204)
        self.assertEqual(self.client.get('/favicon.ico').status_code, 204)

    def test_l10n_mo_binary_header_and_keys(self):
        res = self.client.get('/common/L10n/en_US/smurf.mo')
        self.assertEqual(res.status_code, 200)
        magic, rev, count = struct.unpack('<III', res.data[:12])
        self.assertEqual(magic, 0x950412DE)
        self.assertEqual(rev, 0)
        self.assertGreaterEqual(count, 500)

    def test_get_amf_meta_and_proto_map(self):
        for url in ('/common/getAmf.php?type=Meta&v=v1', '/common/getAmf.php?type=Map&id=default_proto'):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200)
            decoded = next(pyamf.decode(res.data, encoding=pyamf.AMF3))
            self.assertIsInstance(decoded, dict)

    def test_gateway_avatar_and_entity_persistence(self):
        self.client.get('/game?user=unit_player')
        env = remoting.Envelope(amfVersion=pyamf.AMF3)
        env['/1'] = remoting.Request(target='Smurf.Service.Game.User/chooseAvatar', body=[1, 'Avatar_Sassette_Original'])
        env['/2'] = remoting.Request(target='Smurf.Service.Game.Decoration/buy', body=[2, 'deco_oak', 51, 52])
        res = self.client.post('/common/gateway.php', data=remoting.encode(env).getvalue(), content_type='application/x-amf')
        self.assertEqual(res.status_code, 200)

        saved = srv.load_player('unit_player')
        self.assertEqual(saved['profile']['avatar']['metaId'], 'Avatar_Sassette_Original')
        self.assertTrue(any(d['metaId'] == 'deco_oak' and d['x'] == 51 for d in saved['map']['decorations'].values()))

    def test_schema_migration_backfills_old_save(self):
        legacy = {
            'profile': game_data.mk_game_profile('legacy'),
            'map': {'areas': {'area_0': {}}, 'decorations': {}, 'houses': {}, 'debrises': {}, 'npcs': {}},
        }
        changed = game_data.ensure_player_schema(legacy)
        self.assertTrue(changed)
        self.assertEqual(legacy['schemaVersion'], game_data.MAP_SCHEMA_VERSION)
        self.assertEqual(len(legacy['map']['areas']), 100)
        self.assertTrue(legacy['map']['weather'])

    def test_fonts_swf_serves_patched_otto_metrics_in_memory(self):
        import zlib
        res = self.client.get('/assets/locale/en_US/css/fonts.swf')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data[:3], b'CWS')
        body = zlib.decompress(res.data[8:])
        otf = body[body.find(b'OTTO'):]
        num_tables = struct.unpack('>H', otf[4:6])[0]
        for i in range(num_tables):
            rec = 12 + i * 16
            if otf[rec:rec + 4] == b'hhea':
                toff = struct.unpack('>I', otf[rec + 8:rec + 12])[0]
                asc, desc, gap = struct.unpack('>hhh', otf[toff + 4:toff + 10])
                self.assertEqual((asc, desc, gap), (620, -180, 0))
                break
        else:
            self.fail('hhea table not found in patched fonts.swf')

    def test_shop_subtabs_dealer_and_league_create(self):
        meta = game_data.mk_metadata()
        subtabs = {k for k, v in meta['shopTabs'].items() if v.get('parentId')}
        self.assertTrue(subtabs)
        for g in meta['shopGoods'].values():
            for tid, order in g['tabs'].items():
                self.assertIn(tid, subtabs)
                self.assertIsInstance(order, int)

        dealer = srv.handle('Smurf.Service.Game.Dealer', 'start', 'unit_player', [])
        self.assertIn('cost', dealer)
        self.assertIn('reward', dealer)

        srv._LEAGUES.clear()
        league = srv.handle('Smurf.Service.Game.League', 'create', 'unit_player', ['Smurf Squad'])
        self.assertEqual(league['name'], 'Smurf Squad')
        listed = srv.handle('Smurf.Service.Game.League', 'getLeaguesByScore', 'unit_player', [])
        self.assertEqual(listed['total'], 1)

    def test_economy_build_flip_sell_gather_and_featured_goods(self):
        meta = game_data.mk_metadata()
        self.assertGreaterEqual(len(meta['featuredGoods']), 2)

        srv.load_player('econ_user')
        created = srv.handle('Smurf.Service.Game.Decoration', 'build', 'econ_user', ['deco_dogwood', 40, 40])
        after_buy = srv.load_player('econ_user')
        self.assertEqual(after_buy['profile']['currencies']['blue'], 4900)

        srv.handle('Smurf.Service.Game.Decoration', 'flip', 'econ_user', [created['_id']])
        self.assertTrue(srv.load_player('econ_user')['map']['decorations'][created['_id']]['isFlipped'])

        srv.handle('Smurf.Service.Game.Decoration', 'sell', 'econ_user', [created['_id']])
        after_sell = srv.load_player('econ_user')
        self.assertNotIn(created['_id'], after_sell['map']['decorations'])
        self.assertEqual(after_sell['profile']['currencies']['blue'], 4950)

        srv.handle('Smurf.Service.Game.House', 'gather', 'econ_user', ['house_1'])
        self.assertEqual(srv.load_player('econ_user')['profile']['currencies']['blue'], 4960)

        srv.handle('Smurf.Service.Game.Debris', 'cutDebris', 'econ_user', ['deb_1'])
        self.assertNotIn('deb_1', srv.load_player('econ_user')['map']['debrises'])

    def test_neighbor_visit_map_routing_and_coming_home_l10n(self):
        import l10n_data
        self.assertEqual(l10n_data.L10N_STRINGS['UI_Popup_Visiting_ComingHome_Title'], 'Returning Home')
        self.assertEqual(l10n_data.L10N_STRINGS['UI_Popup_Visiting_League_Title'], 'Visiting League')

        nb = srv.handle('Smurf.Service.Game.Neighbor', 'get', 'unit_player', ['papa'])
        self.assertEqual(nb['info']['firstName'], 'Papa Smurf')
        self.assertEqual(nb['profile']['avatar']['metaId'], 'Avatar_Smurf_Original')

        papa_map = srv.handle('Smurf.Service.Game.Map', 'get', 'unit_player', ['papa_map'])
        self.assertEqual(papa_map['_id'], 'papa_map')

    def test_portable_data_dir_resolution_and_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, saves_dir, log_dir = srv._resolve_data_dirs(exec_dir=tmp, env={})
            self.assertEqual(data_dir, os.path.join(tmp, 'data'))
            self.assertEqual(saves_dir, os.path.join(tmp, 'data', 'saves'))
            self.assertEqual(log_dir, os.path.join(tmp, 'data', 'logs'))
            self.assertTrue(os.path.isdir(saves_dir))

            legacy_saves = os.path.join(tmp, 'saves')
            os.makedirs(legacy_saves, exist_ok=True)
            _, resolved_legacy_saves, _ = srv._resolve_data_dirs(exec_dir=tmp, env={})
            self.assertEqual(resolved_legacy_saves, legacy_saves)

            custom_data = os.path.join(tmp, 'custom_data')
            custom_logs = os.path.join(tmp, 'custom_logs')
            d2, s2, l2 = srv._resolve_data_dirs(
                exec_dir=tmp,
                env={'SMURFS_DATA_DIR': custom_data, 'SMURFS_LOG_DIR': custom_logs},
            )
            self.assertEqual(d2, custom_data)
            self.assertEqual(s2, os.path.join(custom_data, 'saves'))
            self.assertEqual(l2, custom_logs)

            ro_exec = os.path.join(tmp, 'nonexistent_parent', 'app')
            d3, s3, _ = srv._resolve_data_dirs(exec_dir=ro_exec, env={})
            self.assertNotEqual(d3, os.path.join(ro_exec, 'data'))
            self.assertTrue(os.path.isdir(s3))

    def test_login_api_validation_and_cookie(self):
        sanitized = self.client.post('/api/login', json={'user': '../bad!'})
        self.assertEqual(sanitized.status_code, 200)
        self.assertEqual(sanitized.get_json(), {'ok': True, 'user': 'bad'})

        ok = self.client.post('/api/login', json={'user': 'player_01'})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json(), {'ok': True, 'user': 'player_01'})
        self.assertIn('smurfs_user=player_01', ok.headers.get('Set-Cookie', ''))

    def test_crossdomain_and_asset_fallbacks(self):
        cd = self.client.get('/crossdomain.xml')
        self.assertEqual(cd.status_code, 200)
        self.assertIn(b'allow-access-from', cd.data)

        xml_res = self.client.get('/assets/missing_config.xml')
        self.assertEqual(xml_res.status_code, 200)
        self.assertIn(b'<root></root>', xml_res.data)

        json_res = self.client.get('/assets/missing_data.json')
        self.assertEqual(json_res.status_code, 200)
        self.assertEqual(json_res.data, b'{}')

        mo_res = self.client.get('/assets/missing_lang.mo')
        self.assertEqual(mo_res.status_code, 200)
        self.assertEqual(struct.unpack('<I', mo_res.data[:4])[0], 0x950412DE)

        missing = self.client.get('/assets/definitely_missing_file_xyz.bin')
        self.assertEqual(missing.status_code, 404)

    def test_gateway_amf3_binary_roundtrip_and_errors(self):
        opt = self.client.options('/common/gateway.php')
        self.assertEqual(opt.status_code, 200)
        self.assertEqual(opt.headers.get('Access-Control-Allow-Origin'), '*')

        bad = self.client.post('/common/gateway.php', data=b'not-amf')
        self.assertEqual(bad.status_code, 400)

        req_env = remoting.Envelope(amfVersion=pyamf.AMF3)
        req_env['/1'] = remoting.Request(
            target='Smurf.Service.Game.User/get',
            body=[None],
        )
        self.client.set_cookie('smurfs_user', 'amf_user')
        res = self.client.post(
            '/common/gateway.php',
            data=remoting.encode(req_env).getvalue(),
            content_type='application/x-amf',
        )
        self.assertEqual(res.status_code, 200)
        resp_env = remoting.decode(res.data)
        body = resp_env['/1'].body
        self.assertEqual(body['_id'], 'amf_user')
        self.assertIn('currencies', body)

    def test_house_move_upgrade_stash_and_map_unlock_area(self):
        self.assertEqual(srv.handle('Panda.Basis.Service', 'refresh', 'house_user', []), 'tok_house_user')

        srv.load_player('house_user')
        self.assertTrue(srv.handle('Smurf.Service.Game.Map', 'unlockArea', 'house_user', ['area_0_0']))
        self.assertFalse(srv.load_player('house_user')['map']['areas']['area_0_0']['isCursed'])

        built = srv.handle('Smurf.Service.Game.House', 'build', 'house_user', ['house_mushroom', 30, 35])
        hid = built['_id']
        srv.handle('Smurf.Service.Game.House', 'move', 'house_user', [hid, 44, 48])
        moved = srv.load_player('house_user')['map']['houses'][hid]
        self.assertEqual((moved['x'], moved['y']), (44, 48))

        srv.handle('Smurf.Service.Game.House', 'upgrade', 'house_user', [hid])
        upgraded = srv.load_player('house_user')['map']['houses'][hid]
        self.assertEqual(upgraded['level'], 2)

        before_blue = srv.load_player('house_user')['profile']['currencies']['blue']
        srv.handle('Smurf.Service.Game.House', 'gather', 'house_user', [hid])
        after_gather = srv.load_player('house_user')['profile']['currencies']['blue']
        self.assertEqual(after_gather, before_blue + 20)

        srv.handle('Smurf.Service.Game.House', 'stash', 'house_user', [hid])
        stashed_player = srv.load_player('house_user')
        self.assertNotIn(hid, stashed_player['map']['houses'])
        self.assertEqual(stashed_player['profile']['currencies']['blue'], after_gather)

    def test_initial_village_template_instantiation_and_fallback(self):
        import json as _json
        data = game_data.build_new_player_from_template('new_hero')
        serialized = _json.dumps(data)
        for token in ('__UID__', '__MAP_ID__', '__NOW__', '__WEATHER_END__'):
            self.assertNotIn(token, serialized)

        self.assertEqual(data['profile']['_id'], 'new_hero')
        self.assertEqual(data['profile']['currentMapId'], 'new_hero_map')
        self.assertIn('new_hero', data['profile']['neighbors'])
        self.assertEqual(data['map']['_id'], 'new_hero_map')
        self.assertTrue(data['map'].get('daytimeStartDate'))
        self.assertIn('deco_papa_square_1', data['map']['decorations'])
        self.assertEqual(len(data['map']['areas']), 100)

        # Ensure starter objects do not share coordinates or overlap the 4x4 Papa Square
        sq = data['map']['decorations']['deco_papa_square_1']
        sx, sy = sq['x'], sq['y']
        seen_coords = set()
        for bucket in ('decorations', 'houses', 'debrises'):
            for eid, item in data['map'][bucket].items():
                coord = (item['x'], item['y'])
                self.assertNotIn(coord, seen_coords, f'Duplicate starter coord {coord} on {eid}')
                seen_coords.add(coord)
                if eid != 'deco_papa_square_1':
                    inside_square = sx <= item['x'] < sx + 4 and sy <= item['y'] < sy + 4
                    self.assertFalse(inside_square, f'{eid} at {coord} overlaps deco_papa_square_1 ({sx},{sy})')

        with tempfile.TemporaryDirectory() as empty_dir:
            fallback = game_data.build_new_player_from_template('fallback_hero', base_dir=empty_dir)
        self.assertEqual(fallback['profile']['_id'], 'fallback_hero')
        self.assertEqual(fallback['map']['_id'], 'fallback_hero_map')
        self.assertEqual(len(fallback['map']['areas']), 100)

    def test_sspp_and_spellbound_prefix_resolution(self):
        with tempfile.TemporaryDirectory() as tmp_sb, tempfile.TemporaryDirectory() as tmp_sp:
            os.makedirs(os.path.join(tmp_sp, 'static', 'image'), exist_ok=True)
            sample_rel = os.path.join('static', 'image', 'only_sspp.png')
            with open(os.path.join(tmp_sp, sample_rel), 'wb') as f:
                f.write(b'\x89PNG\r\n\x1a\nTEST')

            orig_roots = srv.ROOTS
            srv.ROOTS = [tmp_sb, tmp_sp]
            try:
                r1 = self.client.get('/sspp/static/image/only_sspp.png')
                self.assertEqual(r1.status_code, 200)
                self.assertTrue(r1.data.startswith(b'\x89PNG'))

                r2 = self.client.get('/Spellbound/static/image/only_sspp.png')
                self.assertEqual(r2.status_code, 200)

                r3 = self.client.get('/assets/image/only_sspp.png')
                self.assertEqual(r3.status_code, 200)
            finally:
                srv.ROOTS = orig_roots


if __name__ == '__main__':
    unittest.main()
