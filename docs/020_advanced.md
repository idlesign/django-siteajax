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
* `ajax.for_fragment` - the request is for a page fragment, as opposed to navigation
  or a history restoration (ajax and not `restore_history`)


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

### Form handling

Forms need no special API — combine `AjaxResponse` with regular form processing:

```python
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from siteajax.toolbox import AjaxResponse


def item_edit(request, pk):
    form = ItemForm(request.POST or None, instance=get_object_or_404(Item, pk=pk))

    if request.method == 'POST' and form.is_valid():
        form.save()
        response = AjaxResponse(HttpResponse())
        response.set_location('/items/')
        return response

    return render(request, 'items/form.html', {'form': form})
```

Template:

```html+django
<form id="item-form" hx-post="{% url 'item_edit' item.pk %}" hx-target="this" hx-swap="outerHTML">
    {% csrf_token %}
    {{ form.as_p }}
    <button type="submit">Save</button>
</form>
```

On validation errors the same template is rendered again (status 200) and htmx
replaces the form in place. If the request targets another element (e.g. a list),
wrap the re-rendered form into `AjaxResponse` and point errors back to the form
with `retarget='#item-form'` and `reswap='outerHTML'`.

With `django-siteforms` the form binds itself and renders the complete `<form>`
tag (with CSRF token and submit button), so the template is just `{{ form }}`:

```python
def item_edit(request, pk):
    form = ArticleForm(request=request, src='POST', instance=get_object_or_404(Article, pk=pk))

    if form.is_submitted and form.is_valid():
        form.save()
        response = AjaxResponse(HttpResponse())
        response.set_location('/articles/')
        return response

    return render(request, 'form.html', {'form': form})
```

`hx-*` attributes for the form tag can be declared there via `Composer.attrs[FORM]`.

### Messages

`django.contrib.messages` added in an ajax view are not shown by a fragment
response. Render them into a permanent container on the page (e.g. in the base
template) with an out-of-band swap:

```html
<div id="messages">{% include 'messages.html' %}</div>
```

```python
from django.contrib import messages

messages.success(request, 'Saved')

response = AjaxResponse(render(request, 'items/list.html', {'items': items}))
response.swap_element('#messages', render(request, 'messages.html'))
return response
```

Here `messages.html` is your own template iterating over `messages`. An empty
message list renders an empty fragment and clears the container.

!!! note

    Messages are consumed when read. Render them in the ajax response to show
    them immediately; otherwise they will appear on the next full page load.

### Polling

Let htmx poll a status view and stop it from the server with status 286:

```html
<div id="task-status" hx-get="/tasks/42/status/" hx-trigger="every 2s">Running…</div>
```

```python
def task_status(request, pk):
    task = get_object_or_404(Task, pk=pk)

    if task.done:
        return render(request, 'task_done.html', {'task': task}, status=286)

    return render(request, 'task_progress.html', {'task': task})
```

While the task is running, the progress fragment is swapped in every 2 seconds.
The final 286 response stops the polling; its body is still swapped, so it can
carry the final state. Polling also stops if the element is removed from the DOM.

### Caching

A single URL may serve a fragment to htmx and a full page to a regular request.
Caches keyed by URL alone can mix the two up: a cached fragment served as a page,
or a cached page swapped into a fragment target. Mark differing views with the
standard Django decorator so caches keep separate variants:

```python
from django.views.decorators.vary import vary_on_headers


@vary_on_headers('HX-Request')
def index_page(request):
    ...
```

Both responses must carry the `Vary` header — the decorator takes care of that.
Django's cache middleware, browsers and proxies honor it automatically.

!!! note

    With `@ajax_dispatch` the same URL also returns different fragments per
    `HX-Trigger`/`HX-Target`. Adding those to `Vary` multiplies cache variants;
    such entry points are usually better left uncached.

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
