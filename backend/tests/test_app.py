def test_health(client): assert client.get('/health').status_code==200
def test_seedless_login_rejected(client): assert client.post('/api/auth/login',json={'email':'x@example.com','password':'notpassword'}).status_code==401
def test_public_registration_and_me(client):
    r=client.post('/api/auth/register',json={'email':'new@example.com','full_name':'New Analyst','password':'securepass123','role':'analyst'})
    assert r.status_code==200
    token=r.json()['access_token']
    assert client.get('/api/auth/me',headers={'Authorization':f'Bearer {token}'}).json()['role']=='analyst'
def test_dashboard_requires_auth(client): assert client.get('/api/dashboard/summary').status_code==401

def register(client,email,role='analyst'):
    return client.post('/api/auth/register',json={'email':email,'full_name':'Test User','password':'securepass123','role':role})

def auth(token): return {'Authorization':f'Bearer {token}'}

def test_analyst_cannot_run_validation(client):
    token=register(client,'analyst2@example.com').json()['access_token']
    assert client.post('/api/quality/validate',headers=auth(token)).status_code==403

def test_analyst_cannot_submit_business_transaction(client):
    token=register(client,'analyst3@example.com').json()['access_token']
    response=client.post('/api/transactions',headers=auth(token),json={'commodity':'Rice','quantity':2,'unit':'kg','unit_price':50,'transaction_date':'2026-12-04'})
    assert response.status_code==403

def test_shop_transaction_is_scoped_to_own_business(client):
    first=register(client,'shop1@example.com','shop').json()['access_token']
    second=register(client,'shop2@example.com','shop').json()['access_token']
    created=client.post('/api/transactions',headers=auth(first),json={'commodity':'Coconut','quantity':5,'unit':'kg','unit_price':40,'transaction_date':'2026-12-04'})
    assert created.status_code==200
    assert len(client.get('/api/transactions',headers=auth(first)).json())==1
    assert client.get('/api/transactions',headers=auth(second)).json()==[]

def test_registration_does_not_allow_privileged_role(client):
    response=client.post('/api/auth/register',json={'email':'badrole@example.com','full_name':'Bad Role','password':'securepass123','role':'admin'})
    assert response.status_code==400
