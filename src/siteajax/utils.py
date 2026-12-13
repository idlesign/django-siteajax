from json import dumps, loads
from typing import Any, Dict, NamedTuple, Union
from urllib.parse import unquote

from django.core.serializers.json import DjangoJSONEncoder
from django.http import HttpRequest, HttpResponse
from django.http.response import HttpResponseRedirectBase
from django.utils.html import escape


class Source(NamedTuple):
    """Describes an element sourcing (triggering) a request."""

    id: str
    """The id of the triggered element if exists."""

    name: str
    """The name of the triggered element if exists."""


class Ajax:
    """Describes additional data sent with Ajax request.

    .. note:: The object is lazily initialized to allow faster
        middleware processing.

        Without initialization you won't be able to access it's attributes.
        For initialization it's enough to check it in boolean context, e.g.::

            bool(Ajax(request))

            # or

            if request.ajax:
                ...

    """
    __slots__ = ['_request', 'is_used', 'restore_history', 'source', 'target', 'url', 'user_input']

    def __init__(self, request: HttpRequest):
        self._request = request

    def _boot(self):
        headers = self._request.headers

        self.is_used: bool = headers.get('Hx-Request', '') == 'true'
        """Indicates whether Ajax request is issued."""

        self.restore_history: bool = headers.get('HX-History-Restore-Request', '') == 'true'
        """Indicates the client side request to get the entire page 
        (as opposed to a page fragment request), when the client was 
        unable to restore a browser history state from the cache.
        
        """

        self.url: str = headers.get('Hx-Current-Url', '')
        """The current URL of the browser."""

        self.source: Source = Source(
            id=headers.get('HX-Trigger', ''),
            name=headers.get('HX-Trigger-Name', ''),
        )
        """Describes an element sourcing (triggering) a request."""

        self.target: str = headers.get('HX-Target', '')
        """The id of the target element if it exists."""

        self.user_input: str = headers.get('HX-Prompt', '')
        """The user input to a prompt (hx-prompt)."""

    def __bool__(self):
        self._boot()
        return self.is_used

    @property
    def for_fragment(self) -> bool:
        """Indicates the request is for a page fragment,
        as opposed to navigation or a history restoration.
        """
        return bool(self) and not self.restore_history

    @property
    def event(self) -> dict:
        """Returns a dictionary describing a triggering event.

        Requires `event-header` extension:
            https://htmx.org/extensions/event-header/

        """
        headers = self._request.headers

        data = headers.get('Triggering-Event', '')
        if not data:
            return {}

        data = unquote(data)

        return loads(data)


class AjaxResponse(HttpResponse):
    """Represents a response object capable of driving a client side."""

    __slots__ = [
        '_headers',
        '_location',
        '_triggers',
        '_wrapped',
        'history_item',
        'js_redirect',
        'redirect',
        'refresh',
        'reselect',
        'reswap',
        'retarget',
        'url',
    ]

    _trigger_stages = {
        'receive': 'HX-Trigger',
        'settle': 'HX-Trigger-After-Settle',
        'swap': 'HX-Trigger-After-Swap',
    }

    def __init__(self, response: HttpResponse, *, js_redirect: bool = True, **kwargs):
        """

        :param response: Base response object.

        :param js_redirect: Whether to convert a redirect response object
            into an instruction for a client js library.

            * True - redirect is handled by a client side js library. Js library
                will get a result from this response.

            * False - redirect is handled by a browser. Js library will get
                the result from an URL browser has redirected it to.

        """
        super().__init__(**kwargs)

        self._wrapped = response
        self.js_redirect: bool = js_redirect

        self._triggers: Dict[str, Dict[str, Any]] = {
            'receive': {},
            'settle': {},
            'swap': {},
        }

        self._location: Union[str, Dict[str, Any]] = ''

        self.history_item: str = ''
        """Allows to push a new url into the browser history stack.
        Sets both HX-Push (htmx 1.x) and HX-Push-Url (htmx 2.x) headers."""

        self.url: str = ''
        """Replaces the current url in the browser location bar
        without a new history entry (HX-Replace-Url)."""

        self.redirect: str = ''
        """Instructs a client-side redirect to a new location."""

        self.refresh: bool = False
        """Instructs a client side to make full refresh of the page."""

        self.retarget: str = ''
        """CSS selector of an element to swap the response into,
        overriding the client side hx-target."""

        self.reswap: str = ''
        """Swap style to use for the response, overriding the client side hx-swap."""

        self.reselect: str = ''
        """CSS selector to pick a response fragment to swap,
        overriding the client side hx-select. Requires htmx 2.0+."""

    @property
    def wrapped_response(self) -> HttpResponse:
        """Returns an base response modified to allow client driving."""

        response = self._wrapped
        headers = getattr(response, 'headers', None)

        if headers is None:  # pragma: nocover
            # pre Django 3.2
            headers = response

        if val := self.history_item:
            headers['HX-Push'] = val
            headers['HX-Push-Url'] = val

        if val := self.url:
            headers['HX-Replace-Url'] = val

        if val := self._location:
            headers['HX-Location'] = val if isinstance(val, str) else dumps(val, cls=DjangoJSONEncoder)

        redirect = self.redirect

        if self.js_redirect and isinstance(response, HttpResponseRedirectBase) and response.has_header('Location'):
            redirect = redirect or response.url
            del headers['location']  # Do not trigger browser redirect

        if val := redirect:
            headers['HX-Redirect'] = val

        if self.refresh:
            headers['HX-Refresh'] = 'true'

        if val := self.retarget:
            headers['HX-Retarget'] = val

        if val := self.reswap:
            headers['HX-Reswap'] = val

        if val := self.reselect:
            headers['HX-Reselect'] = val

        # Now encode event triggers data.
        trigger_stages = self._trigger_stages

        for stage, events in self._triggers.items():

            if not events:
                continue

            header_key = trigger_stages.get(stage)

            if header_key:
                headers[header_key] = dumps(events, cls=DjangoJSONEncoder)

        return response

    def trigger_event(self, *, name: str, kwargs: Dict[str, Any] = None, step: str = 'receive'):
        """Can be used to trigger client side actions on the target element within a response.

        .. code-block::
            // Python
            response.trigger_event(name='myEvent', kwargs={'one': {'two': 3}})

            // JS
            document.body.addEventListener('myEvent', function(event){
                console.log(event.detail.one.two);
            })

        :param name: Event name to trigger.

        :param kwargs: Keyword arguments to pass to an event.
            Those will be available from event.detail object.

        :param step: When to trigger this event.

            https://htmx.org/docs/#request-operations

            * receive - trigger events as soon as the response is received. Default.
            * settle - trigger events after the settling step.
            * swap - trigger events after the swap step.

        """
        self._triggers[step][name] = kwargs or {}

    def swap_element(self, target: str, content: Union[str, HttpResponse], *, style: str = ''):
        """Appends an out-of-band swap fragment to the response body.

        htmx inserts such fragments into page elements matching the target,
        in addition to the regular swap into the request target element.
        This allows a single response to update several page areas,
        e.g. a list and an items counter in the header.

        :param target: CSS selector of the element to update
            (e.g. '#cart-count', '.sidebar .count').

        :param content: HTML fragment. Response objects
            (e.g. returned by render()) are also accepted.

        :param style: Swap style, as accepted by hx-swap.
            Empty (the default) falls back to 'innerHTML',
            which keeps the target element itself intact.

        """
        response = self._wrapped

        if isinstance(content, HttpResponse):
            content = content.content

        else:
            content = content.encode(response.charset)

        attribute = escape(f'{style or "innerHTML"}:{target}')

        # htmx processes only top-level response elements, so append to the body.
        response.content += f'<div hx-swap-oob="{attribute}">'.encode() + content + b'</div>'

    def set_location(
        self, path: str, *, target: str = '', swap: str = '', select: str = '',
        values: Dict[str, Any] = None, headers: Dict[str, Any] = None, push: str = '', replace: str = '',
    ):
        """Instructs the client to navigate to the given path without a full page reload.

        htmx issues an AJAX request to the path and swaps the response
        (into body by default), managing the browser history itself.
        Processed by htmx on 2xx responses only.

        :param path: URL to load.

        :param target: CSS selector of an element to swap the response into.

        :param swap: Swap style, as accepted by hx-swap.

        :param select: CSS selector to pick a response fragment to swap.

        :param values: Values to submit with the request.

        :param headers: Additional headers to submit with the request.

        :param push: 'false' to suppress the history entry,
            or a url to push instead of path.

        :param replace: Url to replace the current history entry with.

        """
        options = {
            'target': target,
            'swap': swap,
            'select': select,
            'values': values,
            'headers': headers,
            'push': push,
            'replace': replace,
        }

        if options := {key: val for key, val in options.items() if val}:
            self._location = {'path': path, **options}

        else:
            self._location = path
