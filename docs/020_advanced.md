# Advanced


### Additional info from the client

`request.ajax` object is `siteajax.toolbox.Ajax`. It given you an access
to additional information received from the client:

* `ajax.is_used` - a flag indicating whether the request is Ajax or not
* `ajax.restore_history` - indicates the client side is requesting the entire page
  (as opposed to a page fragment request), when the client was unable to restore a browser history state
  from the cache.
* `ajax.url` - URL from the browser
* `ajax.target` - the id of the target element if it exists
* `ajax.user_input` - user input given to a prompt (hx-prompt)
* `ajax.source` - info about an element sourcing (triggered) the request (`id` and `name` if any)


!!! note
    The object is lazily initialized to allow faster
    middleware processing.

    Without initialization you won't be able to access it's attributes.

    For the initialization it's enough to check it in boolean context, e.g.:

        bool(Ajax(request))

        # or

        if request.ajax:
            ...



### Driving the client

Wrap your response into `siteajax.toolbox.AjaxResponse` to be able to instruct
your client to do thing:

```python
from django.shortcuts import render
from siteajax.toolbox import Ajax, AjaxResponse


def index_page(request):

    response = render(request, 'some.html')

    # Wrap it
    response = AjaxResponse(response)

    # Let's trigger `fireThis` event after `swap` step
    response.trigger_event(name='fireThis', kwargs={'count': len(news)}, step='swap')

    # Add an item to browser history
    response.history_item = '/otherurl/'

    # Redirect with JS
    response.redirect = '/here/'

    # Refresh current page
    response.refresh = True

    return response
```
### Out-of-band updates

`AjaxResponse.swap_element()` appends fragments to the response that htmx inserts
into page elements other than the request target. A single response can update
several page areas, e.g. a list and a counter in the header:

```python
response = AjaxResponse(render(request, 'items_list.html', {'items': items}))
response.swap_element('#cart-count', render(request, 'cart_count.html', {'count': count}))
return response
```

The first argument is a CSS selector of the element to update. The `style`
keyword accepts `hx-swap` styles; it is empty by default, which means
`innerHTML` — the target element itself stays intact.

### Swap control

`AjaxResponse` attributes allow the server to override where and how
the response is swapped on the client:

```python
response = AjaxResponse(render(request, 'form.html', {'form': form}))

response.retarget = '#form-container'  # Swap into this element instead of hx-target.
response.reswap = 'outerHTML'          # Use this style instead of hx-swap.
response.reselect = '#content'         # Swap only this part of the response.

return response
```

!!! note

    `reselect` requires htmx 2.0+. Also note that htmx does not swap
    error (4xx/5xx) response bodies unless configured to do so on the client.

### Navigation

```python
response = AjaxResponse(render(request, 'news.html', {'news': news}))

# AJAX navigation without a full page reload (HX-Location):
response.set_location('/news/')
# Extended form:
response.set_location('/news/', target='#main', swap='innerHTML', push='false')

response.url = '/news/'  # Replace the current url without a new history entry.

return response
```

`history_item` sets both `HX-Push` (htmx 1.x) and `HX-Push-Url` (htmx 2.x).

!!! note

    htmx processes these headers on 2xx responses only.

### CSRF protection

Include `siteajax/init_csrf.js` in your template (page's `body`) to initialize CSRF
token required to `POST`, `PUT`, `DELETE`.

```html
<script>{% include "siteajax/init_csrf.js" %}</script>
```
### Include htmx from CDN

You can make use of including `siteajax/cdn.html` in your template (page's `head`)
to get `htmx` right from a CDN.

```html
{% include "siteajax/cdn.html" %}
```
!!! note

    If you're not satisfied with the version included you can always
    define your own `<script src=`.
