from collections.abc import Callable
from functools import wraps
from typing import Any

from django.http import HttpResponse, HttpResponseBadRequest

from .utils import Ajax


def ajax_dispatch(views_map: dict[str, Callable], *, ajax_only: bool = False) -> Callable:
    """Decorator. Allows ajax request dispatch based on route conditions.

    Useful in cases when various ajax calls have a single entry point view.

    A route key is a space-separated set of conditions, all of which must match:

    * bare token - id of the source element (HX-Trigger);
    * trigger: - name of the source element (HX-Trigger-Name);
    * target: - id of the target element (HX-Target);
    * method: - HTTP method.

    A value with a star (*) matches by prefix.

    .. code-block::
        // JS. Define an element with `id`.
        <button id="replaceit" hx-get="/">Push me</button>

        // Python. Define handling views and an entry point view decorated.

        def do_replace(request):
            return HttpResponse('Thank you')

        @ajax_dispatch({
            'replaceit': do_replace,  # Map element id to a handler
            'prefixed-some-*': do_replace,  # Map several ids with the same prefix
            'method:POST target:#list': do_refresh,  # POST aimed at #list
        }, ajax_only=True)  # Non-ajax requests are rejected with 400
        def index(request):
            return HttpResponse('not ajax')

    :param views_map: Map route keys to handling functions.

    :param ajax_only: Whether to reject non-ajax requests with 400
        instead of passing them to the decorated view. Default False.

    """
    # Condition readers double as the set of valid route condition kinds.
    readers = {
        'source': lambda request, ajax: ajax.source.id,
        'trigger': lambda request, ajax: ajax.source.name,
        'target': lambda request, ajax: ajax.target,
        'method': lambda request, ajax: request.method,
    }

    # Routes are compiled once here; request processing only does hash lookups.
    # Single-condition tables are keyed by a plain value to skip tuple building.
    # dict insertion order preserves route declaration order.
    exact: dict[tuple[str, ...], dict[Any, Callable]] = {}
    wildcards: list[tuple[tuple[tuple[str, str], ...], Callable]] = []

    for key, handler in views_map.items():
        conditions = {}

        for token in key.split():
            kind, sep, value = token.partition(':')

            if not sep:
                kind, value = 'source', kind

            elif kind not in readers:
                raise ValueError(f'Unknown route condition: {kind}')

            if kind in conditions:
                raise ValueError(f'Duplicate route condition: {kind}')

            conditions[kind] = value

        if not conditions:
            raise ValueError('Route key must not be empty')

        if any('*' in value for value in conditions.values()):
            wildcards.append((
                tuple((kind, value.partition('*')[0]) for kind, value in conditions.items()),
                handler,
            ))

        else:
            kinds = tuple(sorted(conditions))
            values = conditions[kinds[0]] if len(kinds) == 1 else tuple(conditions[kind] for kind in kinds)
            exact.setdefault(kinds, {})[values] = handler

    # Fast path for plain source-id maps: one direct lookup, no route loop.
    ids = exact[('source',)] if len(exact) == 1 and ('source',) in exact else None

    def ajax_view_(func: Callable) -> Callable:

        @wraps(func)
        def view_wrapper(*fargs, **fkwargs) -> HttpResponse:

            request = fargs[0]

            if not hasattr(request, 'POST'):
                # Possibly a class-based view where 0-attr is `self`.
                request = fargs[1]

            if hasattr(request, 'ajax'):
                # Attribute is already set by middleware.
                ajax: Ajax = request.ajax

            else:
                # Initialize on fly.
                ajax = Ajax(request)
                request.ajax = ajax

            if ajax:
                handling_view = None

                if ids is not None:
                    handling_view = ids.get(ajax.source.id)

                else:

                    for kinds, table in exact.items():

                        if len(kinds) == 1:

                            if handling_view := table.get(readers[kinds[0]](request, ajax)):
                                break

                        else:
                            lookup = tuple(readers[kind](request, ajax) for kind in kinds)

                            if handling_view := table.get(lookup):
                                break

                if not handling_view:

                    for conditions, handler in wildcards:

                        for kind, prefix in conditions:

                            if not readers[kind](request, ajax).startswith(prefix):
                                break

                        else:
                            handling_view = handler
                            break

                if handling_view:
                    response = handling_view(*fargs, **fkwargs)
                    # Try to unwrap an AjaxResponse if any.
                    return getattr(response, 'wrapped_response', response)

            elif ajax_only:
                return HttpResponseBadRequest()

            return func(*fargs, **fkwargs)

        return view_wrapper

    return ajax_view_
