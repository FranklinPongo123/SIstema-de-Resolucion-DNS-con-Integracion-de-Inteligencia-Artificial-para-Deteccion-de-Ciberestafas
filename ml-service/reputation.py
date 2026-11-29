"""Enriquecimiento opcional con fuentes externas. Un fallo de proveedor no se considera amenaza,
pero nunca se bloquea por ausencia/error de un proveedor. Solo devuelve evidencia.
"""
from __future__ import annotations
import json, os, threading, time, urllib.parse, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict

TIMEOUT = float(os.getenv('GUARDDNS_REPUTATION_TIMEOUT', '1.8'))
TTL = int(os.getenv('GUARDDNS_REPUTATION_TTL', '21600'))
GOOGLE_KEY = os.getenv('GUARDDNS_GOOGLE_SAFE_BROWSING_KEY', '').strip()
VT_KEY = os.getenv('GUARDDNS_VIRUSTOTAL_KEY', '').strip()
PHISHTANK_KEY = os.getenv('GUARDDNS_PHISHTANK_KEY', '').strip()
_cache, _lock = OrderedDict(), threading.Lock()


def _request(url: str, method='GET', headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def _cached(key, fn):
    now = time.time()
    with _lock:
        item = _cache.get(key)
        if item and item[0] > now:
            return item[1]
    try:
        value = fn()
    except Exception as exc:  # API quota/network errors are not threat evidence
        value = {'status': 'unavailable', 'detail': type(exc).__name__}
    cache_ttl = 60 if value.get('status') == 'unavailable' else TTL
    with _lock:
        _cache[key] = (now + cache_ttl, value)
        while len(_cache) > 20000:
            _cache.popitem(last=False)
    return value


def google_safe_browsing(host: str):
    if not GOOGLE_KEY:
        return {'status': 'not_configured'}
    def call():
        url = 'https://safebrowsing.googleapis.com/v4/threatMatches:find?' + urllib.parse.urlencode({'key': GOOGLE_KEY})
        body = {'client': {'clientId': 'guarddns-lab', 'clientVersion': '2.0'},
                'threatInfo': {'threatTypes': ['MALWARE', 'SOCIAL_ENGINEERING', 'UNWANTED_SOFTWARE', 'POTENTIALLY_HARMFUL_APPLICATION'],
                               'platformTypes': ['ANY_PLATFORM'], 'threatEntryTypes': ['URL'],
                               'threatEntries': [{'url': 'http://' + host + '/'}, {'url': 'https://' + host + '/'}]}}
        data = json.dumps(body).encode()
        result = _request(url, 'POST', {'Content-Type': 'application/json'}, data)
        matches = result.get('matches') or []
        return {'status': 'malicious' if matches else 'clean', 'matches': len(matches),
                'threat_types': sorted({m.get('threatType', 'UNKNOWN') for m in matches})}
    return _cached('google:' + host, call)


def virustotal(host: str):
    if not VT_KEY:
        return {'status': 'not_configured'}
    def call():
        result = _request('https://www.virustotal.com/api/v3/domains/' + urllib.parse.quote(host, safe=''),
                          headers={'x-apikey': VT_KEY, 'Accept': 'application/json'})
        attrs = result.get('data', {}).get('attributes', {})
        stats = attrs.get('last_analysis_stats', {})
        malicious = int(stats.get('malicious', 0) or 0)
        suspicious = int(stats.get('suspicious', 0) or 0)
        total = sum(int(v or 0) for v in stats.values() if isinstance(v, (int, float)))
        return {'status': 'malicious' if malicious >= 5 else ('suspicious' if malicious + suspicious else 'clean'),
                'malicious': malicious, 'suspicious': suspicious, 'total': total,
                'reputation': attrs.get('reputation')}
    return _cached('vt:' + host, call)


def phishtank(host: str):
    if not PHISHTANK_KEY:
        return {'status': 'not_configured'}
    def call():
        target = 'http://' + host + '/'
        body = urllib.parse.urlencode({'url': target, 'format': 'json', 'app_key': PHISHTANK_KEY}).encode()
        result = _request('https://checkurl.dev.phishtank.com/checkurl/', 'POST',
                          {'Content-Type': 'application/x-www-form-urlencoded',
                           'User-Agent': 'GuardDNS/2.0 (domain reputation checker)'}, body)
        item = result.get('results', {})
        verified = bool(item.get('in_database')) and str(item.get('verified', 'no')).lower() == 'yes'
        return {'status': 'malicious' if verified else 'clean', 'in_database': bool(item.get('in_database')),
                'verified': str(item.get('verified', 'no')).lower() == 'yes', 'phish_id': item.get('phish_id')}
    return _cached('phishtank:' + host, call)


def check_reputation(host: str) -> dict:
    """Consulta proveedores configurados. Cada fallo queda como unavailable.
    Se usa solo para dominios que requieren enriquecimiento, no en cada consulta DNS.
    """
    jobs = {'google_safe_browsing': google_safe_browsing,
            'virustotal': virustotal, 'phishtank': phishtank}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {name: pool.submit(fn, host) for name, fn in jobs.items()}
        providers = {}
        for name, future in futures.items():
            try:
                providers[name] = future.result(timeout=TIMEOUT + 0.5)
            except Exception as exc:
                providers[name] = {'status': 'unavailable', 'detail': type(exc).__name__}
    positive = [name for name, value in providers.items() if value.get('status') == 'malicious']
    suspicious = [name for name, value in providers.items() if value.get('status') == 'suspicious']
    configured = [name for name, value in providers.items() if value.get('status') != 'not_configured']
    # Google/PhishTank son evidencia directa; VirusTotal exige >=5 motores maliciosos.
    strong = ('google_safe_browsing' in positive or 'phishtank' in positive or
              len(positive) >= 2)
    return {'providers': providers, 'positive_sources': positive, 'suspicious_sources': suspicious,
            'configured_sources': configured, 'strong_evidence': strong}
