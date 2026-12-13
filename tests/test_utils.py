import pytest
from django.http import HttpResponse

from siteajax.utils import AjaxResponse


@pytest.mark.parametrize(['target', 'style', 'expected'], [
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

