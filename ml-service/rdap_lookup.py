"""Consulta RDAP asíncrona para obtener la fecha de registro del dominio.

La consulta es de mejor esfuerzo y se ejecuta fuera de la ruta de respuesta DNS.
Ante falta de Internet, timeout, respuesta incompleta o dominio sin RDAP,
se conserva la clasificación original del modelo.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

_USER_AGENT = 'GuardDNS-Lab/1.0 (RDAP domain-age lookup)'
_TIMEOUT = float(os.getenv('GUARDDNS_RDAP_TIMEOUT', '1.0'))
_CACHE_TTL = int(os.getenv('GUARDDNS_RDAP_CACHE_TTL', '86400'))
_cache: dict[str, tuple[float, dict | None]] = {}
_cache_lock = threading.Lock()
_inflight: set[str] = set()
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix='guarddns-rdap')


def _parse_datetime(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def get_cached_domain_age(domain: str) -> tuple[bool, dict | None]:
    """Indica si hay una consulta reciente (incluso si RDAP no tuvo resultado)."""
    now = time.time()
    with _cache_lock:
        cached = _cache.get(domain)
        if cached and cached[0] > now:
            return True, cached[1]
        if cached:
            _cache.pop(domain, None)
    return False, None


def lookup_domain_age(domain: str) -> dict | None:
    """Consulta RDAP; debe invocarse desde un worker, no desde una petición DNS."""
    domain = (domain or '').strip('.').lower()
    if not domain or len(domain) > 253:
        return None

    url = 'https://rdap.org/domain/' + urllib.parse.quote(domain, safe='.-')
    request = urllib.request.Request(
        url,
        headers={'Accept': 'application/rdap+json, application/json', 'User-Agent': _USER_AGENT},
    )
    result = None
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
            payload = json.loads(response.read(512_000).decode('utf-8'))
        events = payload.get('events', []) if isinstance(payload, dict) else []
        candidates: list[datetime] = []
        for event in events:
            if not isinstance(event, dict):
                continue
            action = str(event.get('eventAction', '')).lower()
            if action in {'registration', 'registered', 'created'}:
                dt = _parse_datetime(event.get('eventDate', ''))
                if dt is not None:
                    candidates.append(dt)
        if candidates:
            created = min(candidates)
            age_days = max(0, int((datetime.now(timezone.utc) - created).total_seconds() // 86400))
            result = {'created_at': created.isoformat(), 'age_days': age_days}
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeError, json.JSONDecodeError, ValueError):
        result = None

    # Un resultado negativo (timeout o RDAP sin fecha) caduca antes para
    # permitir un nuevo intento cuando la conectividad se restablezca.
    cache_ttl = _CACHE_TTL if result is not None else min(_CACHE_TTL, 600)
    with _cache_lock:
        _cache[domain] = (time.time() + cache_ttl, result)
    return result


def _background_lookup(domain: str) -> None:
    try:
        lookup_domain_age(domain)
    finally:
        with _cache_lock:
            _inflight.discard(domain)


def schedule_domain_age_lookup(domain: str) -> None:
    """Programa una única consulta RDAP por dominio, sin bloquear al llamador."""
    domain = (domain or '').strip('.').lower()
    if not domain:
        return
    now = time.time()
    with _cache_lock:
        cached = _cache.get(domain)
        if cached and cached[0] > now:
            return
        if domain in _inflight:
            return
        _inflight.add(domain)
    try:
        _pool.submit(_background_lookup, domain)
    except RuntimeError:
        with _cache_lock:
            _inflight.discard(domain)
