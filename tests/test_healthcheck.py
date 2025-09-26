def test_healthz_positive(client,clean_db):
    response=client.get('/healthz')

    assert response.status_code==200
    assert response.data==b''

def test_healthz_negative(client,clean_db):
    response=client.post('/healthz')
    assert response.status_code==405

def test_healthz_paramcheck(client, clean_db):
    response=client.get('/healthz?param=value')
    assert response.status_code==400