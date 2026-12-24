import json
import stat
import time

import pytest

from app import create_app

WALLET = 'DTestWalletAddress123'
FAKE_MINER = '''#!/bin/sh
echo "args: $@"
echo "thread 0: 4104 hashes, 1.10 khash/s"
echo "accepted: 1/1 (100.00%), 2.50 khash/s (yay!!!)"
{ending}
'''


def wait_for(check):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.02)
    pytest.fail('timed out')


@pytest.fixture
def make_app(tmp_path, monkeypatch):
    monkeypatch.setenv('ADMIN_PASSWORD', 'correct horse')
    apps = []

    def make(ending='exec sleep 30'):
        miner = tmp_path / 'miner'
        miner.write_text(FAKE_MINER.format(ending=ending))
        miner.chmod(0o755)
        app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'test',
            'SESSION_COOKIE_SECURE': False,
            'USERS_FILE': str(tmp_path / 'config' / 'users.json'),
            'MINER_PATH': str(miner),
        })
        apps.append(app)
        return app

    yield make
    for app in apps:
        app.extensions['miner'].stop_mining()


def sign_in(app, password='correct horse'):
    client = app.test_client()
    client.post('/login', data={'username': 'admin', 'password': password})
    return client


def mining(client):
    return client.get('/api/status').json['mining']


@pytest.mark.parametrize('method,path', [
    ('get', '/dashboard'), ('get', '/password'), ('get', '/api/status'),
    ('post', '/api/start'), ('post', '/api/stop'),
])
def test_pages_need_a_login(make_app, method, path):
    response = getattr(make_app().test_client(), method)(path)
    assert response.status_code == 302 and '/login' in response.location


def test_wrong_password_is_rejected(make_app):
    app = make_app()
    assert sign_in(app, 'admin').get('/dashboard').status_code == 302
    assert sign_in(app).get('/dashboard').status_code == 200


def test_session_for_unknown_user_is_rejected(make_app):
    client = make_app().test_client()
    with client.session_transaction() as session:
        session['_user_id'] = 'intruder'
    assert client.get('/dashboard').status_code == 302


def test_users_file_is_private_and_hashed(make_app):
    path = make_app().config['USERS_FILE']
    import os
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert 'correct horse' not in json.load(open(path))['admin']


def test_mining_starts_reports_and_stops(make_app):
    client = sign_in(make_app())
    assert client.post('/api/start', json={'wallet_address': WALLET, 'threads': 1}).status_code == 200
    wait_for(lambda: mining(client)['shares_found'] == 1)
    status = mining(client)
    assert status['is_mining'] and status['hashrate_khs'] == 2.5 and status['threads'] == 1
    assert client.post('/api/start', json={'wallet_address': WALLET}).status_code == 400
    assert client.post('/api/stop').status_code == 200
    status = mining(client)
    assert not status['is_mining'] and status['error'] == ''


def test_miner_crash_is_reported(make_app):
    client = sign_in(make_app(ending='echo "bad pool"; exit 3'))
    client.post('/api/start', json={'wallet_address': WALLET, 'threads': 1})
    wait_for(lambda: mining(client)['error'])
    status = mining(client)
    assert not status['is_mining']
    assert 'code 3' in status['error'] and 'bad pool' in status['error']


@pytest.mark.parametrize('body', [
    {}, [], {'wallet_address': '--config=/etc/passwd'},
    {'wallet_address': WALLET, 'pool_url': 'http://example.com'},
    {'wallet_address': WALLET, 'threads': 0}, {'wallet_address': WALLET, 'threads': 9999},
    {'wallet_address': WALLET, 'threads': 'many'},
])
def test_bad_settings_are_rejected(make_app, body):
    client = sign_in(make_app())
    assert client.post('/api/start', json=body).status_code == 400
    assert not mining(client)['is_mining']


def test_missing_miner_is_explained(make_app):
    app = make_app()
    app.extensions['miner'].miner_path = '/nope/cpuminer'
    response = sign_in(app).post('/api/start', json={'wallet_address': WALLET, 'threads': 1})
    assert response.status_code == 400 and 'not found' in response.json['message']


def test_password_can_be_changed(make_app):
    app = make_app()
    client = sign_in(app)
    client.post('/password', data={'current_password': 'wrong', 'new_password': 'a new password'})
    client.post('/password', data={'current_password': 'correct horse', 'new_password': 'short'})
    assert sign_in(app).get('/dashboard').status_code == 200
    client.post('/password', data={'current_password': 'correct horse', 'new_password': 'a new password'})
    assert sign_in(app).get('/dashboard').status_code == 302
    assert sign_in(app, 'a new password').get('/dashboard').status_code == 200
