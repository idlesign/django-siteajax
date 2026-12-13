

def test_template(request_client):
    client = request_client()

    response = client.get('/sample_view_1/').content.decode()
    assert "'htmx:configRequest'" in response
    assert '<script src="https://unpkg.com/htmx.org@2.0.11/' in response
    assert 'integrity="sha384-' in response
