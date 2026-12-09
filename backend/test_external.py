import json
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

TEMP = tempfile.TemporaryDirectory()
os.environ.setdefault('DATA_DIR', TEMP.name)
os.environ.setdefault('SEED_DIR', TEMP.name)
os.environ.setdefault('MEDIA_GATEWAY_URL', 'http://invalid')
os.environ.setdefault('MEDIA_GATEWAY_TOKEN', 'test')
os.environ.setdefault('TRAILER_FEED_OWNER_PASSWORD', 'test')
import app


class ExternalVersionTests(unittest.TestCase):
    def setUp(self):
        app.initialize()
        self.key = patch.dict(os.environ, {'TRAILER_FEED_REVIEW_INGEST_KEY': 'test-ingest-only'})
        self.key.start()
        self.addCleanup(self.key.stop)
        self.run_id = 'external-' + os.urandom(8).hex()
        with app.connect() as db:
            db.execute('INSERT INTO documents VALUES (?,?,?)', (self.run_id, 'run', json.dumps({'run_id': self.run_id, 'title': 'External verification', 'status': 'draft'})))
            db.execute('INSERT INTO documents VALUES (?,?,?)', (self.run_id, 'artifacts', '[]'))
        self.payload = {'run_id': self.run_id, 'batch_id': 'single-' + self.run_id, 'source_asset_id': 'asset-' + self.run_id, 'source_version_id': 'version-1', 'source_asset_code': 'VID_20261005_00007', 'source_created_at': '2026-10-01T10:00:00+00:00', 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/version-1/original', 'metadata': {'model': 'Sora 2', 'prompt': 'Selected original take'}}

    def ingest(self, payload=None, token='test-ingest-only'):
        return app.register_external_version(Mock(body=json.dumps(payload or self.payload), headers={'authorization': 'Bearer ' + token}, path_params={}))

    def reserve(self, versions, batch_id='batch-1'):
        payload = {'run_id': self.run_id, 'batch_id': batch_id, 'versions': versions}
        return app.reserve_external_batch(Mock(body=json.dumps(payload), headers={'authorization': 'Bearer test-ingest-only'}, path_params={}))

    def connect(self, payload):
        return app.connect_review_project(Mock(body=json.dumps(payload), headers={'authorization': 'Bearer test-ingest-only'}, path_params={}))

    def public_artifacts(self):
        return json.loads(app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'artifacts.json'})).description)

    def refresh(self, **overrides):
        payload = {**self.payload, 'intent': 'refresh-source', 'operation_id': 'source-refresh-' + self.run_id, **overrides}
        return app.refresh_review_metadata(Mock(body=json.dumps(payload), headers={'authorization': 'Bearer test-ingest-only'}))

    def test_registration_persists_exact_version_rating_and_revision_without_copying_media(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        with patch.object(app.httpx, 'Client') as storage:
            response = self.ingest({**self.payload, 'rating': 5, 'source_revision': 7})
            self.assertEqual(response.status_code, 201)
            storage.assert_not_called()
        app.initialize()
        artifact = self.public_artifacts()[0]
        self.assertEqual((artifact['rating'], artifact['source_revision']), (5, 7))
        self.assertEqual(artifact['media_url'], self.payload['media_url'])
        self.assertNotIn('object_key', artifact)
        retry = self.ingest({**self.payload, 'rating': 1, 'source_revision': 2})
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(self.public_artifacts(), [artifact])

    def test_invalid_rating_or_revision_cannot_consume_registration(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        for field, values in [('rating', [-1, 6, True, 1.5, '5', None]), ('source_revision', [-1, True, 1.5, '2', None])]:
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertEqual(self.ingest({**self.payload, field: value}).status_code, 400)
        self.assertEqual(self.public_artifacts(), [])
        self.assertEqual(self.ingest().status_code, 201)
        self.assertEqual(self.public_artifacts()[0]['rating'], 0)

    def test_canonical_refresh_replaces_source_fields_and_clears_without_replacing_media_or_target_cover(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        grid = {'source_version_id': 'old-grid', 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/old-grid/original'}
        self.assertEqual(self.ingest({**self.payload, 'grid': grid, 'references': [grid], 'rating': 5, 'source_revision': 3,
            'poster_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/version-1/poster',
            'metadata': {**self.payload['metadata'], 'notes': 'Old notes', 'sourceLabel': 'Old label', 'releaseDate': '2026-12-01', 'releasePlatforms': ['Cinema'], 'customFields': [{'id': 'seed', 'label': 'Seed', 'kind': 'number', 'value': 42}]}}).status_code, 201)
        # An existing destination-only field and title-card cover remain destination-owned.
        with app.connect() as db:
            values = app.document(db, self.run_id, 'artifacts')
            next(item for item in values if item['artifact_type'] == 'video_result')['creative_metadata']['privateTargetNote'] = 'Keep'
            db.execute("UPDATE documents SET value=? WHERE run_id=? AND kind='artifacts'", (json.dumps(values), self.run_id))
            run = app.document(db, self.run_id, 'run')
            run['project_thumbnail_url'] = 'https://example.test/custom-title-card.jpg'
            db.execute("UPDATE documents SET value=? WHERE run_id=? AND kind='run'", (json.dumps(run), self.run_id))
        with patch.object(app.httpx, 'Client') as storage:
            updated = self.refresh(rating=0, source_revision=4, poster_url=None, grid=None, references=[], metadata={'sourceLabel': 'New label', 'prompt': 'New prompt'})
            self.assertEqual(updated.status_code, 200)
            storage.assert_not_called()
        artifact, = self.public_artifacts()
        self.assertEqual((artifact['rating'], artifact['source_revision'], artifact['title']), (0, 4, 'New label'))
        self.assertEqual((artifact['video_model'], artifact['version_prompt'], artifact['notes']), ('', 'New prompt', ''))
        self.assertEqual(artifact['creative_metadata']['releaseDate'], '')
        self.assertEqual(artifact['creative_metadata']['releasePlatforms'], [])
        self.assertEqual(artifact['creative_metadata']['customFields'], [])
        self.assertEqual(artifact['creative_metadata']['privateTargetNote'], 'Keep')
        self.assertFalse(artifact.get('thumbnail_url'))
        self.assertFalse(artifact.get('shot_grid_url'))
        self.assertEqual(artifact['reference_image_ids'], [])
        self.assertEqual(artifact['media_url'], self.payload['media_url'])
        run = json.loads(app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'run.json'})).description)
        self.assertEqual(run['project_thumbnail_url'], 'https://example.test/custom-title-card.jpg')
        app.initialize()
        self.assertEqual(self.public_artifacts(), [artifact])

    def test_canonical_refresh_uses_source_revision_not_arrival_order_and_retries_are_durable(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        self.assertEqual(self.ingest({**self.payload, 'rating': 1, 'source_revision': 7}).status_code, 201)
        latest = {'rating': 5, 'source_revision': 9, 'metadata': {'prompt': 'Newest source edit'}}
        first = self.refresh(**latest)
        self.assertEqual(first.status_code, 200)
        current = self.public_artifacts()
        for revision in (8, 9):
            stale = self.refresh(operation_id=f'stale-{revision}-' + self.run_id, rating=2, source_revision=revision)
            self.assertEqual(stale.status_code, 200)
            self.assertFalse(json.loads(stale.description)['changed'])
            self.assertEqual(self.public_artifacts(), current)
        app.initialize()
        self.assertEqual(json.loads(self.refresh(**latest).description), json.loads(first.description))
        self.assertEqual(self.refresh(**{**latest, 'rating': 3}).status_code, 409)
        self.assertEqual(self.public_artifacts(), current)

    def test_empty_source_label_keeps_a_display_title_without_changing_the_project(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        first = self.ingest({**self.payload, 'metadata': {'sourceLabel': 'Previous source label'}})
        self.assertEqual(first.status_code, 201)
        project_request = Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'run.json'})
        project_before = json.loads(app.get_document(project_request).description)
        self.assertEqual(self.refresh(rating=4, source_revision=1, metadata={'sourceLabel': ''}).status_code, 200)
        artifact, = self.public_artifacts()
        self.assertEqual(artifact['title'], 'Review version 1')
        self.assertEqual(artifact['creative_metadata']['sourceLabel'], '')
        self.assertEqual(artifact['rating'], 4)
        self.assertEqual(json.loads(app.get_document(project_request).description), project_before)

    def test_canonical_images_replace_without_copy_and_tombstoned_images_cannot_return(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        self.assertEqual(self.ingest().status_code, 201)
        def image(name):
            return {'source_version_id': name, 'media_url': f'https://review.v1su4.dev/api/destination-media/image-grant/{name}/original'}
        old, new, deleted = image('old-grid'), image('new-grid'), image('deleted-image')
        self.assertEqual(self.refresh(source_revision=0, grid=old).status_code, 200)
        request = Mock(body=json.dumps({'source_asset_id': 'deleted-image-asset', 'source_version_id': deleted['source_version_id'], 'consent_generation': 1}), headers={'authorization': 'Bearer test-ingest-only'})
        self.assertEqual(app.delete_review_source_version(request).status_code, 200)
        with patch.object(app.httpx, 'Client') as storage:
            self.assertEqual(self.refresh(operation_id='replace-images-' + self.run_id, source_revision=1, grid=new, references=[deleted, new]).status_code, 200)
            storage.assert_not_called()
        artifacts = self.public_artifacts()
        video = next(item for item in artifacts if item['artifact_type'] == 'video_result')
        self.assertEqual(video['shot_grid_url'], new['media_url'])
        self.assertEqual(len(video['reference_image_ids']), 1)
        self.assertEqual({item.get('source_version_id') for item in artifacts}, {'version-1', 'new-grid'})
        self.assertTrue(all('object_key' not in item for item in artifacts))

    def test_refresh_is_scoped_to_live_consent_and_restore_keeps_identity_number_with_a_fresh_revision(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        original = json.loads(self.ingest({'rating': 5, 'source_revision': 20, **self.payload}).description)['artifact']
        before = self.public_artifacts()
        for field, value in [('rating', True), ('source_revision', -1), ('poster_url', 'https://evil.test/poster')]:
            self.assertEqual(self.refresh(**{field: value}).status_code, 400)
        self.assertEqual(self.public_artifacts(), before)
        request = Mock(body=json.dumps({**self.payload, 'consent_generation': 1}), headers={'authorization': 'Bearer test-ingest-only'})
        self.assertEqual(app.unsync_review_version(request).status_code, 200)
        self.assertEqual(self.refresh(source_revision=21, rating=1).status_code, 409)
        self.assertEqual(self.public_artifacts(), [])
        again = {**self.payload, 'intent': 'sync-again', 'batch_id': 'restore-' + self.run_id, 'expected_generation': 1, 'consent_generation': 2}
        self.assertEqual(app.reactivate_external_version(Mock(body=json.dumps(again), headers={'authorization': 'Bearer test-ingest-only'})).status_code, 201)
        restored = json.loads(self.ingest({**again, 'rating': 2, 'source_revision': 0}).description)['artifact']
        self.assertEqual((restored['artifact_id'], restored['version_number']), (original['artifact_id'], original['version_number']))
        self.assertEqual(self.refresh(source_revision=999).status_code, 409)
        self.assertEqual(self.refresh(consent_generation=2, source_revision=1, rating=4).status_code, 200)
        self.assertEqual(len(self.public_artifacts()), 1)
        self.assertEqual(self.public_artifacts()[0]['rating'], 4)

    def test_folder_connection_persists_ids_across_renames_and_requires_explicit_name_collision_choice(self):
        identity = {'source_project_id': 'review-project-' + self.run_id, 'source_folder_id': 'folder-1'}
        title = 'Connected project ' + self.run_id
        first = self.connect({**identity, 'mode': 'create', 'title': title})
        self.assertEqual(first.status_code, 201)
        run_id = json.loads(first.description)['run_id']
        with app.connect() as db:
            run = app.document(db, run_id, 'run')
            self.assertIn('created', run)
            self.assertEqual(run['question'], '')
            run['title'] = 'Renamed target ' + self.run_id
            db.execute("UPDATE documents SET value=? WHERE run_id=? AND kind='run'", (json.dumps(run), run_id))
        app.initialize()
        repeated = self.connect({**identity, 'mode': 'create', 'title': 'Renamed source folder'})
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(json.loads(repeated.description)['run_id'], run_id)
        other = {**identity, 'source_folder_id': 'folder-2'}
        collision = self.connect({**other, 'mode': 'create', 'title': 'Renamed target ' + self.run_id})
        self.assertEqual(collision.status_code, 409)
        self.assertEqual(json.loads(collision.description)['existing_run_id'], run_id)
        selected = self.connect({**other, 'mode': 'connect', 'run_id': run_id})
        self.assertEqual(selected.status_code, 201)
        self.assertEqual(json.loads(selected.description)['run_id'], run_id)
        self.assertEqual(self.connect({**identity, 'mode': 'connect', 'run_id': self.run_id}).status_code, 409)

    def test_deleted_connection_replacement_requires_exact_intent_and_replays_without_recreating_old_target(self):
        for mode in ('create', 'connect'):
            identity = {'source_project_id': 'replace-' + mode + self.run_id, 'source_folder_id': 'folder-1'}
            first = self.connect({**identity, 'mode': 'create', 'title': 'Old ' + mode + self.run_id})
            old = json.loads(first.description)['run_id']
            replacement = {**identity, 'mode': mode, 'expected_run_id': old, 'replacement_id': 'replacement-' + mode + self.run_id}
            replacement.update({'title': 'New ' + mode + self.run_id} if mode == 'create' else {'run_id': self.run_id})
            self.assertEqual(self.connect(replacement).status_code, 409)
            with app.connect() as db:
                db.execute('DELETE FROM documents WHERE run_id=?', (old,))
                db.execute('INSERT INTO deleted_runs VALUES (?,?)', (old, '2026-10-07T04:30:00+00:00'))
            self.assertEqual(self.connect({**identity, 'mode': 'create', 'title': 'Old ' + mode + self.run_id}).status_code, 409)
            fresh = self.connect(replacement)
            self.assertEqual(fresh.status_code, 201)
            current = json.loads(fresh.description)['run_id']
            self.assertNotEqual(current, old)
            self.assertEqual(self.connect(replacement).status_code, 200)
            self.assertEqual(json.loads(self.connect(replacement).description)['run_id'], current)
            changed = {**replacement, **({'title': 'Changed intent ' + self.run_id} if mode == 'create' else {'run_id': old})}
            self.assertEqual(self.connect(changed).status_code, 409)
            with app.connect() as db:
                self.assertIsNone(app.document(db, old, 'run'))
                row = db.execute('SELECT * FROM external_connection_replacements WHERE replacement_id=?', (replacement['replacement_id'],)).fetchone()
                self.assertEqual((row['old_run_id'], row['new_run_id']), (old, current))

    def test_reservation_keeps_oldest_first_when_later_delivery_succeeds_before_retry(self):
        oldest = {key: self.payload[key] for key in ('source_asset_id', 'source_version_id', 'source_created_at')}
        newer = {**oldest, 'source_version_id': 'version-2', 'source_created_at': '2026-10-02T10:00:00+00:00'}
        newest = {**oldest, 'source_version_id': 'version-3', 'source_created_at': '2026-10-03T10:00:00+00:00'}
        reservation = self.reserve([newest, oldest, newer])
        self.assertEqual(reservation.status_code, 201)
        allocated = json.loads(reservation.description)['versions']
        self.assertEqual([(item['source_version_id'], item['version_number']) for item in allocated], [('version-1', 1), ('version-2', 2), ('version-3', 3)])
        second = {**self.payload, **newer, 'batch_id': 'batch-1', 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/version-2/original'}
        self.assertEqual(json.loads(self.ingest(second).description)['artifact']['version_number'], 2)
        app.initialize()
        self.assertEqual(self.reserve([newer, newest, oldest]).status_code, 200)
        first = self.ingest({**self.payload, 'batch_id': 'batch-1'})
        self.assertEqual(json.loads(first.description)['artifact']['version_number'], 1)
        third = {**self.payload, **newest, 'batch_id': 'batch-1', 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/version-3/original'}
        self.assertEqual(json.loads(self.ingest(third).description)['artifact']['version_number'], 3)

    def test_batch_identity_rejects_changed_selection_without_allocating_any_new_versions(self):
        original = self.payload
        self.assertEqual(self.reserve([original], self.payload['batch_id']).status_code, 201)
        changed = {**original, 'source_version_id': 'version-2'}
        self.assertEqual(self.reserve([original, changed], self.payload['batch_id']).status_code, 409)
        fresh = self.reserve([changed], 'new-' + self.run_id)
        self.assertEqual(json.loads(fresh.description)['versions'][0]['version_number'], 2)
        outside_batch = {**changed, 'batch_id': self.payload['batch_id'], 'media_url': 'https://review.v1su4.dev/api/destination-media/grant/version-2/original'}
        self.assertEqual(self.ingest(outside_batch).status_code, 409)

    def test_local_upload_cannot_take_an_external_batch_reserved_number(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        login = app.login(Mock(body=json.dumps({'username': 'gordo', 'password': 'test'}), headers={'origin': 'https://trailer-feed.vercel.app'}))
        token = json.loads(login.description)['token']
        # Simulate only the external gateway failing after allocation; the actual upload route owns numbering.
        import httpx
        with patch.object(app.httpx, 'Client', side_effect=httpx.ConnectError('Gateway offline')):
            response = app.upload(Mock(body=b'local-video', headers={'authorization': 'Bearer ' + token, 'x-run-id': self.run_id, 'x-filename': 'local.mp4'}))
        self.assertEqual(response.status_code, 502)
        with app.connect() as db:
            upload = db.execute('SELECT version FROM uploads WHERE run_id=?', (self.run_id,)).fetchone()
        self.assertEqual(upload['version'], 2)

    def test_concurrent_deliveries_of_the_same_reserved_version_create_one_artifact(self):
        from concurrent.futures import ThreadPoolExecutor
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(lambda _: self.ingest(), range(4)))
        self.assertEqual(sorted(response.status_code for response in responses), [200, 200, 200, 201])
        self.assertEqual(len({json.loads(response.description)['artifact']['artifact_id'] for response in responses}), 1)

    def test_grid_and_references_remain_external_and_retry_does_not_overwrite_them(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        grid = {'source_version_id': 'grid-1', 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/grid-1/original'}
        image = {'source_version_id': 'image-1', 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/image-1/original'}
        fields = [{'id': 'seed', 'label': 'Seed', 'kind': 'number', 'value': 42}, {'id': 'unused', 'label': 'Unused', 'kind': 'number', 'value': None}, {'id': 'approved', 'label': 'Approved', 'kind': 'boolean', 'value': None}]
        payload = {**self.payload, 'grid': grid, 'references': [image], 'poster_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/version-1/poster', 'metadata': {**self.payload['metadata'], 'sourceLabel': 'Selected V7', 'notes': 'Camera test', 'customFields': fields}}
        first = self.ingest(payload)
        artifact = json.loads(first.description)['artifact']
        self.assertEqual(artifact['shot_grid_url'], grid['media_url'])
        self.assertEqual(artifact['thumbnail_url'], payload['poster_url'])
        self.assertEqual(artifact['title'], 'Selected V7')
        self.assertEqual(artifact['notes'], 'Camera test')
        self.assertEqual(artifact['creative_metadata']['customFields'], fields)
        public = app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'artifacts.json'}))
        values = json.loads(public.description)
        references = [item for item in values if item['artifact_type'] in ('shot_grid', 'image_result')]
        self.assertEqual([item['media_url'] for item in references], [grid['media_url'], image['media_url']])
        self.assertTrue(all(item['ownership'] == 'external' and 'object_key' not in item for item in references))
        self.assertEqual(self.ingest({**payload, 'grid': None, 'references': []}).status_code, 200)
        public = app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'artifacts.json'}))
        self.assertEqual(json.loads(public.description), values)

    def test_invalid_creative_date_does_not_consume_a_reserved_delivery(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        invalid = {**self.payload, 'metadata': {**self.payload['metadata'], 'releaseDate': '2026-02-30'}}
        self.assertEqual(self.ingest(invalid).status_code, 400)
        self.assertEqual(self.ingest().status_code, 201)

    def test_target_removal_persists_suppression_and_old_retries_cannot_restore_the_version(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        artifact = json.loads(self.ingest().description)['artifact']
        login = app.login(Mock(body=json.dumps({'username': 'gordo', 'password': 'test'}), headers={'origin': 'https://trailer-feed.vercel.app'}))
        token = json.loads(login.description)['token']
        request = Mock(body=json.dumps({'run_id': self.run_id, 'confirm_artifact_id': artifact['artifact_id']}), headers={'authorization': 'Bearer ' + token}, path_params={'id': artifact['artifact_id']})
        with patch.object(app.httpx, 'Client') as storage:
            self.assertEqual(app.remove_external_version(request).status_code, 200)
            storage.assert_not_called()
        app.initialize()
        status = app.external_version_status(Mock(body=json.dumps({'versions': [self.payload]}), headers={'authorization': 'Bearer test-ingest-only'}))
        self.assertEqual(json.loads(status.description)['versions'][0]['state'], 'target_suppressed')
        self.assertEqual(self.ingest().status_code, 409)
        self.assertEqual(self.reserve([self.payload], 'generic-retry-' + self.run_id).status_code, 409)
        public = app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'artifacts.json'}))
        self.assertEqual(json.loads(public.description), [])
        newer = {**self.payload, 'source_version_id': 'version-2'}
        self.assertEqual(json.loads(self.reserve([newer], 'new-' + self.run_id).description)['versions'][0]['version_number'], 2)

    def test_project_removal_suppresses_registered_and_reserved_source_versions(self):
        pending = {**self.payload, 'source_version_id': 'pending-version'}
        self.assertEqual(self.reserve([self.payload, pending], self.payload['batch_id']).status_code, 201)
        self.assertEqual(self.ingest().status_code, 201)
        login = app.login(Mock(body=json.dumps({'username': 'gordo', 'password': 'test'}), headers={'origin': 'https://trailer-feed.vercel.app'}))
        token = json.loads(login.description)['token']
        response = Mock(status_code=200)
        response.json.return_value = {'failed': 0}
        client = Mock()
        client.post.return_value = response
        with patch.object(app.httpx, 'Client') as gateway:
            gateway.return_value.__enter__.return_value = client
            removed = app.delete_run(Mock(body=json.dumps({'confirm_run_id': self.run_id}), headers={'authorization': 'Bearer ' + token}, path_params={'run_id': self.run_id}))
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(client.post.call_args.args[0], app.GATEWAY + '/trailer-feed/delete-run-objects')
        self.assertEqual(client.post.call_args.kwargs['json']['prefixes'], ['version-assets/' + self.run_id + '/'])
        status = app.external_version_status(Mock(body=json.dumps({'versions': [self.payload, pending]}), headers={'authorization': 'Bearer test-ingest-only'}))
        self.assertEqual([item['state'] for item in json.loads(status.description)['versions']], ['target_suppressed', 'target_suppressed'])
        self.assertEqual(self.ingest().status_code, 409)

    def test_source_deletion_removes_only_the_exact_external_version_and_is_terminal_after_restart(self):
        other = {**self.payload, 'source_version_id': 'version-2', 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/version-2/original'}
        self.assertEqual(self.reserve([self.payload, other], self.payload['batch_id']).status_code, 201)
        with_grid = {**self.payload, 'grid': {'source_version_id': 'reference-grid', 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/reference-grid/original'}}
        self.assertEqual(self.ingest(with_grid).status_code, 201)
        other_artifact = json.loads(self.ingest(other).description)['artifact']
        request = Mock(body=json.dumps({'source_asset_id': self.payload['source_asset_id'], 'source_version_id': 'version-1', 'consent_generation': 1}), headers={'authorization': 'Bearer test-ingest-only'})
        with patch.object(app.httpx, 'Client') as storage:
            self.assertEqual(app.delete_review_source_version(request).status_code, 200)
            self.assertEqual(app.delete_review_source_version(request).status_code, 200)
            storage.assert_not_called()
        app.initialize()
        public = app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'artifacts.json'}))
        self.assertEqual([item['artifact_id'] for item in json.loads(public.description)], [other_artifact['artifact_id']])
        status = app.external_version_status(Mock(body=json.dumps({'versions': [self.payload]}), headers={'authorization': 'Bearer test-ingest-only'}))
        self.assertEqual(json.loads(status.description)['versions'][0]['state'], 'source_deleted')
        self.assertEqual(self.ingest().status_code, 409)
        self.assertEqual(self.reserve([self.payload], 'deleted-retry-' + self.run_id).status_code, 409)
        again = {**self.payload, 'batch_id': 'deleted-again-' + self.run_id, 'intent': 'sync-again', 'expected_generation': 1}
        self.assertEqual(app.reactivate_external_version(Mock(body=json.dumps(again), headers={'authorization': 'Bearer test-ingest-only'})).status_code, 409)

    def test_source_deletion_before_reservation_prevents_a_delayed_batch_from_recreating_it(self):
        request = Mock(body=json.dumps({'source_asset_id': self.payload['source_asset_id'], 'source_version_id': 'version-1', 'consent_generation': 1}), headers={'authorization': 'Bearer test-ingest-only'})
        self.assertEqual(app.delete_review_source_version(request).status_code, 200)
        app.initialize()
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 409)
        status = app.external_version_status(Mock(body=json.dumps({'versions': [self.payload]}), headers={'authorization': 'Bearer test-ingest-only'}))
        self.assertEqual(json.loads(status.description)['versions'][0]['state'], 'source_deleted')

    def test_deleted_source_reference_is_removed_deliberately_without_removing_video_or_target_edits(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        grid = {'source_version_id':'deleted-grid', 'media_url':'https://review.v1su4.dev/api/destination-media/selected-grant/deleted-grid/original'}
        payload = {**self.payload, 'grid':grid}
        artifact = json.loads(self.ingest(payload).description)['artifact']
        with app.connect() as db:
            values = app.document(db,self.run_id,'artifacts')
            next(item for item in values if item['artifact_id'] == artifact['artifact_id'])['notes'] = 'Target notes stay'
            db.execute('UPDATE documents SET value=? WHERE run_id=? AND kind=?',(json.dumps(values),self.run_id,'artifacts'))
        deletion = Mock(body=json.dumps({'source_asset_id':'reference-asset', 'source_version_id':'deleted-grid', 'consent_generation':1}),headers={'authorization':'Bearer test-ingest-only'})
        self.assertEqual(app.delete_review_source_version(deletion).status_code,200)
        public = app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'}))
        values = json.loads(public.description)
        self.assertEqual(len(values),1)
        self.assertEqual(values[0]['artifact_id'],artifact['artifact_id'])
        self.assertEqual(values[0]['notes'],'Target notes stay')
        self.assertNotIn('shot_grid_url',values[0])
        # A delayed source payload cannot restore the deleted image attachment.
        self.assertEqual(self.ingest(payload).status_code,200)
        public = app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'}))
        self.assertEqual(len(json.loads(public.description)),1)

    def test_deleted_reference_tombstone_fences_delayed_initial_video_delivery(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code,201)
        deletion = Mock(body=json.dumps({'source_asset_id':'reference-' + self.run_id, 'source_version_id':'grid-' + self.run_id, 'consent_generation':1}),headers={'authorization':'Bearer test-ingest-only'})
        self.assertEqual(app.delete_review_source_version(deletion).status_code,200)
        grid = {'source_version_id':'grid-' + self.run_id, 'media_url':f'https://review.v1su4.dev/api/destination-media/selected-grant/grid-{self.run_id}/original'}
        self.assertEqual(self.ingest({**self.payload,'grid':grid}).status_code,201)
        public = app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'}))
        values = json.loads(public.description)
        self.assertEqual(len(values),1)
        self.assertNotIn('shot_grid_url',values[0])

    def test_explicit_metadata_refresh_fills_empty_fields_and_preserves_target_values_and_order(self):
        self.assertEqual(self.reserve([self.payload],self.payload['batch_id']).status_code,201)
        original = {**self.payload,'metadata':{'model':'Target model','prompt':'','notes':'Keep notes','customFields':[{'id':'flag','label':'Flag','kind':'boolean','value':False},{'id':'zero','label':'Zero','kind':'number','value':0}]}}
        artifact = json.loads(self.ingest(original).description)['artifact']
        grid = {'source_version_id':'refresh-grid-' + self.run_id,'media_url':f'https://review.v1su4.dev/api/destination-media/refresh-image-grant/refresh-grid-{self.run_id}/original'}
        candidate = {**self.payload,'operation_id':'refresh-' + self.run_id,'intent':'refresh-empty','grid':grid,'metadata':{'model':'Source model','prompt':'Filled prompt','notes':'New notes','customFields':[{'id':'flag','label':'Flag','kind':'boolean','value':True},{'id':'zero','label':'Zero','kind':'number','value':9},{'id':'look','label':'Look','kind':'text','value':'Moonlight'}]}}
        request = Mock(body=json.dumps(candidate),headers={'authorization':'Bearer test-ingest-only'})
        self.assertEqual(app.refresh_review_metadata(request).status_code,200)
        public = app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'}))
        values = json.loads(public.description)
        current = next(item for item in values if item['artifact_id']==artifact['artifact_id'])
        self.assertEqual(current['video_model'],'Target model')
        self.assertEqual(current['version_prompt'],'Filled prompt')
        self.assertEqual(current['notes'],'Keep notes')
        self.assertEqual([field['value'] for field in current['creative_metadata']['customFields']],[False,0,'Moonlight'])
        self.assertEqual(current['version_number'],1)
        self.assertEqual(current['created_at'],artifact['created_at'])
        self.assertEqual(current['shot_grid_url'],grid['media_url'])
        app.initialize()
        self.assertEqual(app.refresh_review_metadata(request).status_code,200)
        public = app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'}))
        self.assertEqual(json.loads(public.description),values)
        login = app.login(Mock(body=json.dumps({'username':'gordo','password':'test'}),headers={'origin':'https://trailer-feed.vercel.app'}))
        token = json.loads(login.description)['token']
        edit = Mock(body=json.dumps({'run_id':self.run_id,'prompt':'','video_model':'Target model','revision':current['context_revision'],'grid':{'artifact_id':current['shot_grid_artifact_id']}}),headers={'authorization':'Bearer ' + token},path_params={'id':artifact['artifact_id']})
        self.assertEqual(app.version_details(edit).status_code,200)
        self.assertEqual(app.refresh_review_metadata(request).status_code,200)
        public = app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'}))
        self.assertEqual(next(item for item in json.loads(public.description) if item['artifact_id']==artifact['artifact_id'])['version_prompt'],'')

    def test_partner_unsync_suppresses_and_replays_without_owner_or_source_deletion(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        artifact = json.loads(self.ingest().description)['artifact']
        payload = {'source_asset_id': self.payload['source_asset_id'], 'source_version_id': self.payload['source_version_id'], 'consent_generation': 1}
        request = Mock(body=json.dumps(payload), headers={'authorization': 'Bearer test-ingest-only'})
        result = app.unsync_review_version(request)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(json.loads(result.description)['state'], 'target_suppressed')
        self.assertEqual(app.unsync_review_version(request).status_code, 200)
        self.assertEqual(self.ingest().status_code, 409)
        self.assertEqual(json.loads(app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'artifacts.json'})).description), [])
        again = {**self.payload, 'batch_id': 'after-unsync-' + self.run_id, 'intent': 'sync-again', 'expected_generation': 1, 'consent_generation': 2}
        self.assertEqual(app.reactivate_external_version(Mock(body=json.dumps(again), headers={'authorization': 'Bearer test-ingest-only'})).status_code, 201)
        self.assertEqual(app.unsync_review_version(request).status_code, 409)

    def test_metadata_refresh_preserves_populated_images_and_never_reactivates_suppression(self):
        self.assertEqual(self.reserve([self.payload],self.payload['batch_id']).status_code,201)
        grid = {'source_version_id':'keep-grid-' + self.run_id,'media_url':f'https://review.v1su4.dev/api/destination-media/selected-grant/keep-grid-{self.run_id}/original'}
        image = {'source_version_id':'keep-image-' + self.run_id,'media_url':f'https://review.v1su4.dev/api/destination-media/selected-grant/keep-image-{self.run_id}/original'}
        artifact = json.loads(self.ingest({**self.payload,'grid':grid,'references':[image]}).description)['artifact']
        before = json.loads(app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'})).description)
        incoming = {**self.payload,'intent':'refresh-empty','operation_id':'protected-refresh-' + self.run_id,'grid':{'source_version_id':'new-grid-' + self.run_id,'media_url':f'https://review.v1su4.dev/api/destination-media/selected-grant/new-grid-{self.run_id}/original'},'references':[{'source_version_id':'new-image-' + self.run_id,'media_url':f'https://review.v1su4.dev/api/destination-media/selected-grant/new-image-{self.run_id}/original'}]}
        request = Mock(body=json.dumps(incoming),headers={'authorization':'Bearer test-ingest-only'})
        self.assertEqual(app.refresh_review_metadata(request).status_code,200)
        after = json.loads(app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'})).description)
        self.assertEqual(after,before)
        login = app.login(Mock(body=json.dumps({'username':'gordo','password':'test'}),headers={'origin':'https://trailer-feed.vercel.app'}))
        token = json.loads(login.description)['token']
        removal = Mock(body=json.dumps({'run_id':self.run_id,'confirm_artifact_id':artifact['artifact_id'],'expected_generation':1}),headers={'authorization':'Bearer ' + token},path_params={'id':artifact['artifact_id']})
        self.assertEqual(app.remove_external_version(removal).status_code,200)
        self.assertEqual(app.refresh_review_metadata(request).status_code,409)
        public = app.get_document(Mock(headers={},path_params={'run_id':self.run_id,'file':'artifacts.json'}))
        self.assertEqual(json.loads(public.description),[])

    def test_explicit_exact_version_reactivation_advances_consent_and_rejects_old_delivery_or_removal(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        artifact = json.loads(self.ingest().description)['artifact']
        login = app.login(Mock(body=json.dumps({'username': 'gordo', 'password': 'test'}), headers={'origin': 'https://trailer-feed.vercel.app'}))
        token = json.loads(login.description)['token']
        removal = Mock(body=json.dumps({'run_id': self.run_id, 'confirm_artifact_id': artifact['artifact_id'], 'expected_generation': 1}), headers={'authorization': 'Bearer ' + token}, path_params={'id': artifact['artifact_id']})
        self.assertEqual(app.remove_external_version(removal).status_code, 200)
        consent = {**self.payload, 'batch_id': 'again-' + self.run_id, 'intent': 'sync-again', 'expected_generation': 1, 'consent_generation': 3}
        request = Mock(body=json.dumps(consent), headers={'authorization': 'Bearer test-ingest-only'})
        reactivated = app.reactivate_external_version(request)
        self.assertEqual(reactivated.status_code, 201)
        self.assertEqual(json.loads(reactivated.description)['consent_generation'], 3)
        self.assertEqual(app.reactivate_external_version(request).status_code, 200)
        self.assertEqual(self.ingest().status_code, 409)
        self.assertEqual(app.remove_external_version(removal).status_code, 409)
        fresh = {**self.payload, 'batch_id': consent['batch_id'], 'consent_generation': 3, 'media_url': 'https://review.v1su4.dev/api/destination-media/fresh-grant/version-1/original'}
        current = self.ingest(fresh)
        self.assertEqual(current.status_code, 201)
        self.assertEqual(json.loads(current.description)['artifact']['version_number'], 1)
        self.assertEqual(json.loads(current.description)['artifact']['consent_generation'], 3)
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 409)
        self.assertEqual(app.remove_external_version(removal).status_code, 409)

    def test_reactivation_in_another_target_never_reuses_the_old_project_version_number(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        artifact = json.loads(self.ingest().description)['artifact']
        login = app.login(Mock(body=json.dumps({'username': 'gordo', 'password': 'test'}), headers={'origin': 'https://trailer-feed.vercel.app'}))
        token = json.loads(login.description)['token']
        removal = Mock(body=json.dumps({'run_id': self.run_id, 'confirm_artifact_id': artifact['artifact_id']}), headers={'authorization': 'Bearer ' + token}, path_params={'id': artifact['artifact_id']})
        self.assertEqual(app.remove_external_version(removal).status_code, 200)
        target = self.connect({'source_project_id': 'other-' + self.run_id, 'mode': 'create', 'title': 'Other target ' + self.run_id})
        new_run_id = json.loads(target.description)['run_id']
        consent = {**self.payload, 'run_id': new_run_id, 'batch_id': 'moved-' + self.run_id, 'intent': 'sync-again', 'expected_generation': 1}
        self.assertEqual(app.reactivate_external_version(Mock(body=json.dumps(consent), headers={'authorization': 'Bearer test-ingest-only'})).status_code, 201)
        newer = {**self.payload, 'source_version_id': 'version-2'}
        allocated = self.reserve([newer], 'next-' + self.run_id)
        self.assertEqual(json.loads(allocated.description)['versions'][0]['version_number'], 2)

    def test_exact_source_retry_survives_restart_and_keeps_target_edits(self):
        self.assertEqual(self.reserve([self.payload], self.payload['batch_id']).status_code, 201)
        first = self.ingest()
        self.assertEqual(first.status_code, 201)
        artifact = json.loads(first.description)['artifact']
        self.assertEqual(artifact['source_asset_code'], 'VID_20261005_00007')
        self.assertEqual(artifact['version_number'], 1)
        self.assertEqual(artifact['media_url'], self.payload['media_url'])
        self.assertEqual(artifact['ownership'], 'external')
        self.assertEqual(artifact['created_at'], '2026-10-01T10:00:00+00:00')
        self.assertEqual(artifact['run_id'], self.run_id)
        self.assertNotIn('object_key', artifact)
        project = app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'run.json'}))
        self.assertEqual(json.loads(project.description)['status'], 'ready_for_review')
        with app.connect() as db:
            values = app.document(db, self.run_id, 'artifacts')
            values[0]['version_prompt'] = 'Target-only edit'
            db.execute("UPDATE documents SET value=? WHERE run_id=? AND kind='artifacts'", (json.dumps(values), self.run_id))
        app.initialize()
        retried = self.ingest()
        self.assertEqual(retried.status_code, 200)
        self.assertEqual(json.loads(retried.description)['artifact']['artifact_id'], artifact['artifact_id'])
        public = app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'artifacts.json'}))
        values = json.loads(public.description)
        self.assertEqual(len(values), 1)
        self.assertEqual(values[0]['version_prompt'], 'Target-only edit')
        self.assertNotIn('test-ingest-only', public.description)

    def test_ingestion_rejects_owner_sessions_foreign_origins_and_arbitrary_urls(self):
        login = app.login(Mock(body=json.dumps({'username': 'gordo', 'password': 'test'}), headers={'origin': 'https://trailer-feed.vercel.app'}, ip_addr='127.0.0.1'))
        owner_token = json.loads(login.description)['token']
        self.assertEqual(self.ingest(token=owner_token).status_code, 401)
        for url in ['https://evil.example/video.mp4', 'https://review.v1su4.dev/api/owner-media/private', 'https://review.v1su4.dev/api/destination-media/grant/other-version/original', 'https://review.v1su4.dev/api/destination-media/grant/version-1/original?token=private']:
            self.assertEqual(self.ingest({**self.payload, 'media_url': url}).status_code, 400)
        foreign = Mock(body=json.dumps(self.payload), headers={'authorization': 'Bearer test-ingest-only', 'origin': 'https://evil.example'}, path_params={})
        self.assertEqual(app.register_external_version(foreign).status_code, 401)
        public = app.get_document(Mock(headers={}, path_params={'run_id': self.run_id, 'file': 'artifacts.json'}))
        self.assertEqual(json.loads(public.description), [])

    def test_ingest_is_current_sets_hero(self):
        batch_id = 'batch-is-current-' + self.run_id
        identity = {key: self.payload[key] for key in ('source_asset_id', 'source_version_id', 'source_created_at')}
        self.assertEqual(self.reserve([identity], batch_id).status_code, 201)
        second = {**identity, 'source_version_id': 'version-pick', 'source_created_at': '2026-10-02T10:00:00+00:00'}
        self.assertEqual(self.reserve([second], batch_id + '-b').status_code, 201)
        self.assertEqual(self.ingest({**self.payload, **identity, 'batch_id': batch_id}).status_code, 201)
        picked = {**self.payload, **second, 'batch_id': batch_id + '-b', 'is_current': True, 'media_url': 'https://review.v1su4.dev/api/destination-media/pick-grant/version-pick/original'}
        self.assertEqual(self.ingest(picked).status_code, 201)
        index = app.index(Mock(headers={}))
        row = next(item for item in json.loads(index.description)['runs'] if item.get('run_id') == self.run_id)
        with app.connect() as db:
            artifacts = app.document(db, self.run_id, 'artifacts')
            hero = next(item for item in artifacts if item.get('source_version_id') == 'version-pick')
        self.assertEqual(row['preview']['artifact_id'], hero['artifact_id'])

    def test_hero_current_after_registration(self):
        batch_id = 'batch-hero-current-' + self.run_id
        identity = {key: self.payload[key] for key in ('source_asset_id', 'source_version_id', 'source_created_at')}
        self.assertEqual(self.reserve([identity], batch_id).status_code, 201)
        self.assertEqual(self.ingest({**self.payload, **identity, 'batch_id': batch_id}).status_code, 201)
        response = app.review_hero_current(Mock(body=json.dumps({'run_id': self.run_id, **identity, 'consent_generation': 1}), headers={'authorization': 'Bearer test-ingest-only'}))
        self.assertEqual(response.status_code, 200)
        body = json.loads(response.description)
        with app.connect() as db:
            run = app.document(db, self.run_id, 'run')
        self.assertEqual(body['featured_artifact_id'], run.get('featured_artifact_id'))

    def test_index_preview_uses_featured_take(self):
        oldest = {key: self.payload[key] for key in ('source_asset_id', 'source_version_id', 'source_created_at')}
        newer = {**oldest, 'source_version_id': 'version-2', 'source_created_at': '2026-10-02T10:00:00+00:00'}
        batch_id = 'batch-hero-' + self.run_id
        self.assertEqual(self.reserve([oldest, newer], batch_id).status_code, 201)
        self.assertEqual(self.ingest({**self.payload, **oldest, 'batch_id': batch_id}).status_code, 201)
        second = {**self.payload, **newer, 'batch_id': batch_id, 'media_url': 'https://review.v1su4.dev/api/destination-media/selected-grant/version-2/original'}
        self.assertEqual(self.ingest(second).status_code, 201)
        with app.connect() as db:
            artifacts = app.document(db, self.run_id, 'artifacts')
            hero = next(item for item in artifacts if item.get('source_version_id') == 'version-1')
            app.apply_hero_take(db, self.run_id, hero['artifact_id'])
        index = app.index(Mock(headers={}))
        runs = json.loads(index.description)['runs']
        row = next((item for item in runs if item.get('run_id') == self.run_id), None)
        self.assertIsNotNone(row)
        self.assertEqual(row['preview']['artifact_id'], hero['artifact_id'])


if __name__ == '__main__':
    unittest.main()
