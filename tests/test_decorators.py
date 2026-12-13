import pytest
from django.http import HttpResponse

from siteajax.decorators import ajax_dispatch


def named_handler(name: str):

    def handler(request):
        return HttpResponse(name)

    return handler


@pytest.fixture
def ajax_request(request_get, request_post):

    def make(method: str = 'GET', **headers):
        factory = request_get if method == 'GET' else request_post

        return factory(**{'HTTP_HX-Request': 'true', **headers})

    return make


def test_route_conditions(ajax_request):

    @ajax_dispatch({
        'news-list': named_handler('source'),
        'method:POST trigger:email': named_handler('trigger'),
        'method:POST target:#list': named_handler('target'),
        'method:POST': named_handler('post'),
    })
    def view(request):
        return HttpResponse('plain')

    assert view(ajax_request(HTTP_HX_Trigger='news-list')).content == b'source'
    assert view(ajax_request('POST', HTTP_HX_Trigger_Name='email')).content == b'trigger'
    assert view(ajax_request('POST', HTTP_HX_Target='#list')).content == b'target'
    assert view(ajax_request('POST')).content == b'post'
    assert view(ajax_request()).content == b'plain'

    # Declaration order resolves overlapping routes.
    assert view(ajax_request('POST', HTTP_HX_Trigger_Name='email', HTTP_HX_Target='#list')).content == b'trigger'


def test_route_wildcards(ajax_request):

    @ajax_dispatch({
        'exact': named_handler('exact'),
        'exact*': named_handler('wild'),
        'widget-*': named_handler('widget'),
        'method:POST target:#row-*': named_handler('row'),
    })
    def view(request):
        return HttpResponse('plain')

    assert view(ajax_request(HTTP_HX_Trigger='exact')).content == b'exact'
    assert view(ajax_request(HTTP_HX_Trigger='exactly')).content == b'wild'
    assert view(ajax_request(HTTP_HX_Trigger='widget-42')).content == b'widget'
    assert view(ajax_request('POST', HTTP_HX_Target='#row-7')).content == b'row'
    assert view(ajax_request(HTTP_HX_Trigger='other')).content == b'plain'


def test_ajax_only(ajax_request, request_get):

    @ajax_dispatch({'news-list': named_handler('source')}, ajax_only=True)
    def guarded(request):
        return HttpResponse('plain')

    assert guarded(request_get()).status_code == 400
    assert guarded(ajax_request()).content == b'plain'
    assert guarded(ajax_request(HTTP_HX_Trigger='news-list')).content == b'source'

    @ajax_dispatch({})
    def opened(request):
        return HttpResponse('plain')

    assert opened(request_get()).content == b'plain'


def test_route_errors():

    with pytest.raises(ValueError, match='Unknown route condition'):
        ajax_dispatch({'traget:#x': named_handler('x')})

    with pytest.raises(ValueError, match='must not be empty'):
        ajax_dispatch({'': named_handler('x')})

    with pytest.raises(ValueError, match='Duplicate route condition'):
        ajax_dispatch({'method:GET method:POST': named_handler('x')})
