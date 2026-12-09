"""Local transport adapter: calls the real public receiver handlers, never storage."""
import json
import os
from pathlib import Path
import sys
from unittest.mock import Mock, patch

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'backend'))
qa = root / '.local' / 'source-target-qa'
qa.mkdir(parents=True, exist_ok=True)
os.environ.update(DATA_DIR=os.environ.get('QA_DATABASE_DIR', str(qa / 'db')), SEED_DIR=str(qa / 'empty'), MEDIA_GATEWAY_URL='http://invalid', MEDIA_GATEWAY_TOKEN='qa-not-a-secret', TRAILER_FEED_OWNER_PASSWORD='qa', TRAILER_FEED_REVIEW_INGEST_KEY='qa-ingest-only')
(qa / 'empty').mkdir(exist_ok=True)
import app
app.initialize()
routes = {'connections': app.connect_review_project, 'batches': app.reserve_external_batch, 'versions': app.register_external_version, 'metadata-refreshes': app.refresh_review_metadata, 'unsyncs': app.unsync_review_version, 'reactivations': app.reactivate_external_version, 'status': app.external_version_status}
request = json.loads(sys.stdin.read())
with patch.object(app.httpx, 'Client', side_effect=AssertionError('No media or storage fetch authorized in adapter QA')):
    if request['path'] == 'catalog':
        response = app.index(Mock(headers={}))
        runs = json.loads(response.description)['runs']
        result = {'index': {'runs': runs}, 'documents': {}}
        for run in runs:
            result['documents'][run['run_id']] = {}
            for kind in ('run', 'artifacts', 'answers', 'prompts', 'decisions'):
                value = app.get_document(Mock(headers={}, path_params={'run_id': run['run_id'], 'file': kind + '.json'}))
                result['documents'][run['run_id']][kind] = json.loads(value.description) if value.status_code == 200 else []
        print(json.dumps({'status': 200, 'body': result}))
    else:
        response = routes[request['path']](Mock(body=request['body'], headers=request['headers'], path_params={}))
        print(json.dumps({'status': response.status_code, 'body': json.loads(response.description)}))
