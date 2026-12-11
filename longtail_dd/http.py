"""Shared HTTP helper: timeout, retries on 429/5xx with backoff, and a
per-host minimum interval so the free CoinGecko API is never hammered.
"""

import time

import requests

from . import config

_last_call = {}


def _respect_interval(host_key, min_interval):
    now = time.monotonic()
    last = _last_call.get(host_key, 0)
    wait = min_interval - (now - last)
    if wait > 0:
        time.sleep(wait)
    _last_call[host_key] = time.monotonic()


def get_json(url, params=None, min_interval=0.0, host_key="default", timeout=None):
    """GET url, return parsed JSON. Retries 429/5xx with exponential backoff.

    Raises requests.HTTPError / ValueError on a final failure so the caller
    can decide how to degrade (a missing factor is reported, never faked).
    """
    timeout = timeout or config.HTTP_TIMEOUT
    last_exc = None
    for attempt in range(config.HTTP_RETRIES + 1):
        _respect_interval(host_key, min_interval)
        try:
            resp = requests.get(url, params=params, timeout=timeout,
                                headers={"Accept": "application/json",
                                         "User-Agent": "longtail-dd/0.1"})
            if resp.status_code == 429:
                wait = 5 * (2 ** attempt)
                time.sleep(wait)
                last_exc = requests.HTTPError(f"429 from {url}")
                continue
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            if attempt < config.HTTP_RETRIES:
                time.sleep(2 * (2 ** attempt))
    raise last_exc


def post_json(url, payload, timeout=None):
    """POST JSON-RPC style payload, return parsed JSON. Retries on 429/5xx."""
    timeout = timeout or config.HTTP_TIMEOUT
    last_exc = None
    for attempt in range(config.HTTP_RETRIES + 1):
        try:
            resp = requests.post(url, json=payload, timeout=timeout,
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "longtail-dd/0.1"})
            if resp.status_code == 429:
                time.sleep(5 * (2 ** attempt))
                last_exc = requests.HTTPError(f"429 from {url}")
                continue
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            if attempt < config.HTTP_RETRIES:
                time.sleep(2 * (2 ** attempt))
    raise last_exc
