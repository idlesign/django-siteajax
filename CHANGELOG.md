# django-siteajax changelog

### v1.1.0 [2026-12-13]
* !! CDN now points to htmx 2.0.11 with SRI; htmx 2.x behaves differently from 1.x in some aspects.
* ++ Added 'Ajax.for_fragment' property.
* ++ Added 'AjaxResponse.retarget', 'reswap' and 'reselect' attributes for swap control.
* ++ Added 'AjaxResponse.set_location()' and 'url' attribute; 'history_item' now sets both HX-Push and HX-Push-Url headers.
* ++ Added 'AjaxResponse.swap_element()' for out-of-band swaps.
* ++ Added compound route conditions (trigger/target/method) and 'ajax_only' parameter to 'ajax_dispatch' decorator.
* ** Fixed 'AjaxResponse.refresh' being ignored and 'js_redirect' losing the redirect address.

### v1.0.0 [2023-01-21]
* !! Dropped QA for Py 3.6. Added QA for Django 4.1.
* ++ CDN now points to htmx 1.8.5.

### v0.5.0 [2021-05-28]
* ++ Added wildcards IDs support for 'ajax_dispatch' decorator.
* ** Fixed 'AjaxResponse' handling by 'ajax_dispatch'.

### v0.4.0 [2021-05-27]
* ++ Middleware is now optional in certain cases.

### v0.3.0 [2021-05-27]
* ++ Ajax objects are now lazy to allow faster middleware processing.

### v0.2.0 [2021-05-26]
* ++ Added 'Ajax.restore_history' flag.
* ++ Added 'ajax_dispatch' decorator.
* ++ Added support for 'event-header' htmx extension ('Ajax.event').
* ++ JS. CDN is now linked to 1.4.0.

### v0.1.0 [2021-05-25]
* ++ Basic functionality.
