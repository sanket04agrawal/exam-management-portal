"""Helpers so every controller answers in the same JSON shape.

Success:  {"<resource>": {...} | [...], "message": "...", "pagination": {...}}
Errors:   {"message": "...", "error": "<code>", "status": <http status>}  (see middleware/errors.py)
"""
from flask import jsonify


def ok(**data):
    return jsonify(data), 200


def created(**data):
    return jsonify(data), 201


def accepted(**data):
    return jsonify(data), 202


def listing(name, items, pagination=None, **extra):
    """A list response, e.g. listing('courses', rows, pagination)."""
    data = {name: items, **extra}
    if pagination:
        data['pagination'] = pagination
    return jsonify(data), 200
