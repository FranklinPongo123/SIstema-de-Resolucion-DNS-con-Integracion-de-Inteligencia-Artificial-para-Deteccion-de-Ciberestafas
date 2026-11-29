"""API REST del motor de IA de GuardDNS (FastAPI).
Orden de decision: 1) lista blanca  2) lista negra  3) modelo de IA. Con cache.
Ejecutar: python -m uvicorn api_server:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import os
import secrets
import threading
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

from bolivia_data import OFFICIAL_DOMAINS
from features import normalize_host, registered_domain
from scorer import Scorer
from reputation import check_reputation
from rdap_lookup import get_cached_domain_age, schedule_domain_age_lookup

ROOT = Path(__file__).parent
RAW = ROOT / 'data' / 'raw'
API_KEY = os.getenv('GUARDDNS_API_KEY', os.getenv('GUARDDNS_AI_KEY', '')).strip()
CACHE_TTL = int(os.getenv('GUARDDNS_CACHE_TTL', '3600'))
CACHE_MAX = int(os.getenv('GUARDDNS_CACHE_MAX', '100000'))
ALLOW_TOP_N = int(os.getenv('GUARDDNS_ALLOW_TOP_N', '20000'))  # solo señal de popularidad; NO es allowlist dura
REPUTATION_MIN_SCORE = float(os.getenv('GUARDDNS_REPUTATION_MIN_SCORE', '0.40'))
MODEL_BLOCK_MIN = float(os.getenv('GUARDDNS_MODEL_BLOCK_MIN', '0.97'))
TRUSTED_FILE = ROOT / 'trusted_domains.txt'


def read_hosts(name: str, limit: int | None = None) -> list:
    path = RAW / f'{name}.txt'
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding='utf-8', errors='ignore').splitlines():
        h = normalize_host(line)
        if h:
            out.append(h)
            if limit and len(out) >= limit:
                break
    return out


class TTLCache:
    def __init__(self, max_items: int, ttl: int):
        self._d: OrderedDict = OrderedDict()
        self._lock = threading.Lock()
        self.max_items, self.ttl = max_items, ttl

    def get(self, key):
        with self._lock:
            item = self._d.get(key)
            if item is None:
                return None
            expires, value = item
            if expires < time.time():
                del self._d[key]
                return None
            self._d.move_to_end(key)
            return value

    def set(self, key, value):
        with self._lock:
            self._d[key] = (time.time() + self.ttl, value)
            self._d.move_to_end(key)
            while len(self._d) > self.max_items:
                self._d.popitem(last=False)

    def __len__(self):
        return len(self._d)


def read_hosts_from_path(path: Path) -> list:
    out = []
    for line in path.read_text(encoding='utf-8', errors='ignore').splitlines():
        h = normalize_host(line.split('#', 1)[0].strip())
        if h:
            out.append(h)
    return out


scorer = Scorer()
# Tranco ya no permite dominios automáticamente: solo se conserva como referencia
# de popularidad para auditoría. La confianza dura requiere dominios verificados.
POPULAR = set(read_hosts('tranco', ALLOW_TOP_N))
TRUSTED = set()  # confianza dura solo desde trusted_domains.txt, revisado por el administrador
if TRUSTED_FILE.exists():
    TRUSTED.update(read_hosts_from_path(TRUSTED_FILE))
BAD_HIGH = {name: set(read_hosts(name)) for name in ('openphish', 'urlhaus', 'phishtank')}
BAD_LOW = set(read_hosts('phishing_database'))
cache = TTLCache(CACHE_MAX, CACHE_TTL)
scorer.predict('calentamiento-inicial.example.com')

app = FastAPI(title='GuardDNS - Motor de IA', version='1.0',
              description='Clasifica dominios como trusted / suspicious / malicious.')


def check_key(x_api_key: str | None = Header(default=None)) -> None:
    if not API_KEY:
        raise HTTPException(status_code=503, detail='Configura GUARDDNS_API_KEY antes de exponer la API')
    if not secrets.compare_digest(x_api_key or '', API_KEY):
        raise HTTPException(status_code=401, detail='API key invalida')


def build(host, p, cls, action, reasons, source, t0) -> dict:
    return {'domain': host, 'probability': round(p, 4), 'risk_score': int(round(p * 100)),
            'classification': cls, 'action': action, 'reasons': reasons, 'source': source,
            'latency_ms': round((time.perf_counter() - t0) * 1000, 3)}


def decide(raw_domain: str, enrich_rdap: bool = True) -> dict:
    host = normalize_host(raw_domain)
    if not host:
        raise HTTPException(status_code=422, detail='Dominio invalido')
    hit = cache.get(host)
    if hit is not None:
        return {**hit, 'cached': True}

    t0 = time.perf_counter()
    registered = registered_domain(host)
    # Lista blanca estricta: solo dominios verificados, nunca el Top-N de Tranco.
    trusted_match = registered in TRUSTED
    if trusted_match:
        res = build(host, 0.0, 'trusted', 'allowed',
                    ['Dominio incluido en la lista blanca explícita administrada.'], 'allowlist', t0)
        res['evidence'] = {'trusted_domain': registered, 'external': {}}
        cache.set(host, res)
        return {**res, 'cached': False}

    # Feeds verificados de dominios activos: evidencia fuerte. Phishing.Database
    # es señal de apoyo, nunca bloqueo directo por sí sola.
    strong_feed = None
    for source in ('openphish', 'phishtank', 'urlhaus'):
        if host in BAD_HIGH[source]:
            strong_feed = source
            break

    r = scorer.predict(host)
    p = float(r['probability'])
    reasons = list(r.get('reasons', []))
    evidence = {'strong_feed': strong_feed, 'phishing_database_match': any(
        host == d for d in BAD_LOW), 'external': {}}
    if strong_feed:
        cls, action, source = 'malicious', 'blocked', strong_feed
        p = max(p, 0.995)
        reasons.insert(0, f'Coincidencia exacta de host en fuente de amenazas de alta confianza: {strong_feed}.')
    else:
        # Las consultas externas consumen cuota; se ejecutan solo en dominios que
        # el modelo considera relevantes o que figuran en la lista agregada de apoyo.
        should_enrich = p >= REPUTATION_MIN_SCORE or evidence['phishing_database_match']
        rep = check_reputation(host) if should_enrich and enrich_rdap else {
            'providers': {}, 'positive_sources': [], 'suspicious_sources': [],
            'configured_sources': [], 'strong_evidence': False}
        evidence['external'] = rep
        strong_external = bool(rep.get('strong_evidence'))
        vt = rep.get('providers', {}).get('virustotal', {})
        vt_confirmed = vt.get('status') == 'malicious' and int(vt.get('malicious', 0) or 0) >= 5
        if strong_external or vt_confirmed:
            cls, action, source = 'malicious', 'blocked', 'reputation'
            p = max(p, 0.99)
            reasons.insert(0, 'Amenaza corroborada por fuentes externas independientes: ' +
                           ', '.join(rep.get('positive_sources', [])) + '.')
        else:
            if evidence['phishing_database_match']:
                reasons.append('Aparece en Phishing.Database; se trata como señal de revisión, no como bloqueo automático.')
            if p >= MODEL_BLOCK_MIN:
                cls, action, source = 'suspicious', 'allowed', 'model_review'
                reasons.append('Puntaje ML elevado; requiere corroboración externa antes del bloqueo.')
            elif p >= scorer.t_warn:
                cls, action, source = 'suspicious', 'allowed', 'model'
            else:
                cls, action, source = 'trusted', 'allowed', 'model'

    res = build(host, p, cls, action, reasons, source, t0)
    res['evidence'] = evidence
    res['signals'] = r.get('signals', {})
    res['domain_age_days'] = None
    res['registered_at'] = None
    if enrich_rdap and cls in {'suspicious', 'malicious'}:
        rdap_cached, rdap = get_cached_domain_age(registered)
        if rdap_cached and rdap:
            res['domain_age_days'] = rdap['age_days']
            res['registered_at'] = rdap['created_at']
            if rdap['age_days'] < 30:
                res['reasons'].append(f"Dominio registrado hace {rdap['age_days']} días; es una señal contextual, no prueba de fraude.")
        elif not rdap_cached:
            schedule_domain_age_lookup(registered)
    cache.set(host, res)
    return {**res, 'cached': False}


class PredictIn(BaseModel):
    domain: str = Field(min_length=3, max_length=253)


@app.get('/sources', dependencies=[Depends(check_key)])
def sources_status():
    return {'feeds': {'openphish': len(BAD_HIGH['openphish']), 'urlhaus': len(BAD_HIGH['urlhaus']),
                      'phishtank': len(BAD_HIGH['phishtank']), 'phishing_database_support': len(BAD_LOW)},
            'trusted_domains': len(TRUSTED),
            'providers': {'google_safe_browsing': bool(os.getenv('GUARDDNS_GOOGLE_SAFE_BROWSING_KEY')),
                          'virustotal': bool(os.getenv('GUARDDNS_VIRUSTOTAL_KEY')),
                          'phishtank_api': bool(os.getenv('GUARDDNS_PHISHTANK_KEY'))}}


@app.get('/health')
def health():
    return {'status': 'ok', 'model_version': scorer.version, 't_warn': scorer.t_warn,
            't_block': scorer.t_block, 'model_block_min': MODEL_BLOCK_MIN,
            'trusted_domains': len(TRUSTED), 'popular_domains_reference_only': len(POPULAR),
            'known_bad_high_confidence': {k: len(v) for k, v in BAD_HIGH.items()},
            'phishing_database_support': len(BAD_LOW),
            'providers_configured': {'google_safe_browsing': bool(os.getenv('GUARDDNS_GOOGLE_SAFE_BROWSING_KEY')),
                                     'virustotal': bool(os.getenv('GUARDDNS_VIRUSTOTAL_KEY')),
                                     'phishtank': bool(os.getenv('GUARDDNS_PHISHTANK_KEY'))},
            'rdap': 'best-effort', 'cache_items': len(cache)}


@app.post('/predict', dependencies=[Depends(check_key)])
def predict(body: PredictIn):
    return decide(body.domain)


@app.get('/predict', dependencies=[Depends(check_key)])
def predict_get(domain: str = Query(..., min_length=3, max_length=253)):
    return decide(domain)


@app.post('/test', dependencies=[Depends(check_key)])
def test_domain(body: PredictIn):
    """Prueba aislada: usa el modelo/listas locales y NO cambia DNS ni consulta RDAP."""
    result = decide(body.domain, enrich_rdap=False)
    # Nunca incluir metadatos RDAP, aunque existan en una entrada previa de caché.
    result.pop('registered_at', None)
    result.pop('domain_age_days', None)
    result['test_mode'] = True
    result['network_side_effects'] = False
    return result
