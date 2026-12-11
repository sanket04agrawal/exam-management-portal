"""Pagination and sorting for list endpoints.

Pagination is opt-in so dropdowns can still load every option:
    GET /api/admin/bookings                 -> every booking
    GET /api/admin/bookings?page=2          -> 20 bookings (page 2)
    GET /api/admin/bookings?page=2&per_page=50
The response then contains "pagination": {page, per_page, total, pages}.
"""
from flask import current_app, request

from app.utils.errors import ApiError


def page_params():
    """(page, per_page) from the query string, or (None, None) when not paginating."""
    if 'page' not in request.args:
        return None, None
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', current_app.config['DEFAULT_PAGE_SIZE']))
    except ValueError:
        raise ApiError('page and per_page must be whole numbers.')
    if page < 1 or per_page < 1:
        raise ApiError('page and per_page must be at least 1.')
    return page, min(per_page, current_app.config['MAX_PAGE_SIZE'])


def paginate(query):
    """Run the query. Returns (items, pagination-dict-or-None)."""
    page, per_page = page_params()
    if page is None:
        return query.all(), None
    total = query.order_by(None).count()
    items = query.limit(per_page).offset((page - 1) * per_page).all()
    pages = max(1, -(-total // per_page))  # ceiling division
    return items, {'page': page, 'per_page': per_page, 'total': total, 'pages': pages}


def apply_sort(query, options, default):
    """options maps a sort name to column(s); "-name" sorts descending.
    Unknown names are rejected so callers cannot sort by arbitrary columns."""
    sort = request.args.get('sort') or default
    descending = sort.startswith('-')
    key = sort.lstrip('-')
    if key not in options:
        raise ApiError(f'sort must be one of: {", ".join(sorted(options))} '
                       f'(prefix with "-" for descending).')
    columns = options[key] if isinstance(options[key], (list, tuple)) else [options[key]]
    return query.order_by(*[c.desc() if descending else c.asc() for c in columns])
