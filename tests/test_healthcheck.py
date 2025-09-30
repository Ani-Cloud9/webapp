def test_healthz_positive(client, clean_db):
    response = client.get('/healthz')
    assert response.status_code == 200
    assert response.data == b''
    assert response.headers.get('Cache-Control') == 'no-cache'

def test_healthz_negative(client,clean_db):
    response=client.post('/healthz')
    assert response.status_code==405

def test_healthz_paramcheck(client, clean_db):
    response=client.get('/healthz?param=value')
    assert response.status_code==400

def test_response_time_reasonable(client, clean_db):
    import time
    start = time.time()
    response = client.get('/healthz')
    elapsed = time.time() - start
    assert response.status_code == 200
    assert elapsed < 1.0  # Under 1 second

