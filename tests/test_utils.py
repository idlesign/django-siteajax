from json import loads

import pytest
from django.http import HttpResponse, HttpResponseRedirect

from siteajax.utils import AjaxResponse


@pytest.mark.parametrize(('target', 'style', 'expected'), [
    pytest.param('#cart-count', 'innerHTML', 'innerHTML:#cart-count', id='id_selector'),
    pytest.param('.sidebar .count', 'outerHTML', 'outerHTML:.sidebar .count', id='css_selector'),
    pytest.param('#counter', 'beforeend', 'beforeend:#counter', id='style'),
    pytest.param('#counter', '', 'innerHTML:#counter', id='empty_style'),
])
def test_swap_element_markup(target, style, expected):
    response = AjaxResponse(HttpResponse('main'))

    response.swap_element(target, '<b>42</b>', style=style)

    assert response.wrapped_response.content == f'main<div hx-swap-oob="{expected}"><b>42</b></div>'.encode()


def test_swap_element_fragments():
    response = AjaxResponse(HttpResponse('main'))

    response.swap_element('#counter', HttpResponse('<b>7</b>'))
    response.swap_element('#counter2', '8')

    assert response.wrapped_response.content == (
        b'main<div hx-swap-oob="innerHTML:#counter"><b>7</b></div>'
        b'<div hx-swap-oob="innerHTML:#counter2">8</div>'
    )


def test_swap_element_escaping():
    response = AjaxResponse(HttpResponse('main'))

    response.swap_element('a"b<c>', 'x')

    assert b'hx-swap-oob="innerHTML:a&quot;b&lt;c&gt;"' in response.wrapped_response.content


def test_retarget_reswap_reselect():
    response = AjaxResponse(HttpResponse('main'))
    headers = response.wrapped_response.headers

    assert 'HX-Retarget' not in headers
    assert 'HX-Reswap' not in headers
    assert 'HX-Reselect' not in headers

    response.retarget = '#form-container'
    response.reswap = 'outerHTML'
    response.reselect = '#content'

    headers = response.wrapped_response.headers

    assert headers['HX-Retarget'] == '#form-container'
    assert headers['HX-Reswap'] == 'outerHTML'
    assert headers['HX-Reselect'] == '#content'


def test_refresh_and_redirect():
    response = AjaxResponse(HttpResponse('main'))
    response.refresh = True

    headers = response.wrapped_response.headers

    assert headers['HX-Refresh'] == 'true'
    assert 'HX-Redirect' not in headers

    response = AjaxResponse(HttpResponse('main'))
    response.redirect = '/here/'

    headers = response.wrapped_response.headers

    assert headers['HX-Redirect'] == '/here/'
    assert 'HX-Refresh' not in headers


def test_js_redirect():
    response = AjaxResponse(HttpResponseRedirect('/somewhere/'))

    wrapped = response.wrapped_response

    assert wrapped.headers['HX-Redirect'] == '/somewhere/'
    assert 'Location' not in wrapped.headers
    assert response.redirect == ''

    # Unwrapping is idempotent.
    assert response.wrapped_response.headers['HX-Redirect'] == '/somewhere/'

    # Explicit attribute wins over the wrapped response url.
    response = AjaxResponse(HttpResponseRedirect('/somewhere/'))
    response.redirect = '/here/'

    assert response.wrapped_response.headers['HX-Redirect'] == '/here/'

    response = AjaxResponse(HttpResponseRedirect('/somewhere/'), js_redirect=False)

    wrapped = response.wrapped_response

    assert wrapped.headers['Location'] == '/somewhere/'
    assert 'HX-Redirect' not in wrapped.headers


def test_set_location():
    response = AjaxResponse(HttpResponse('main'))

    response.set_location('/news/')

    assert response.wrapped_response.headers['HX-Location'] == '/news/'

    response.set_location('/news/', target='#main', swap='innerHTML', push='false', values={'page': 2})

    assert loads(response.wrapped_response.headers['HX-Location']) == {
        'path': '/news/',
        'target': '#main',
        'swap': 'innerHTML',
        'push': 'false',
        'values': {'page': 2},
    }


def test_history_urls():
    response = AjaxResponse(HttpResponse('main'))
    headers = response.wrapped_response.headers

    assert 'HX-Push' not in headers
    assert 'HX-Push-Url' not in headers
    assert 'HX-Replace-Url' not in headers
    assert 'HX-Location' not in headers

    response.history_item = '/history/'
    response.url = '/replaced/'

    headers = response.wrapped_response.headers

    assert headers['HX-Push'] == '/history/'
    assert headers['HX-Push-Url'] == '/history/'
    assert headers['HX-Replace-Url'] == '/replaced/'

