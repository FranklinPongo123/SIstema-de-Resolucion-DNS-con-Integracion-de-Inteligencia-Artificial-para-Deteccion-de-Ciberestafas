#!/usr/bin/env python3
"""Gateway DNS de GuardDNS.

Arquitectura DNS principal + asistente IA externo:
  1. El gateway DNS inicia y reenvía consultas a los resolutores upstream.
  2. Consulta FastAPI para priorizar la allowlist y la política de reputación equilibrada.
  3. Si FastAPI no responde, aplica URLhaus local como respaldo y, en otro caso,
     permite la resolución registrándola como
     no analizada; la IA nunca es un requisito para mantener activo el DNS.
Los dominios bloqueados se resuelven a la IP de la pantalla de alerta (GUARDDNS_ALERT_IP).
"""
from __future__ import annotations

import json
import logging
import os
import queue
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import certifi
from dnslib import QTYPE, RCODE, RR, A, DNSRecord

HOST = os.getenv('GUARDNS_DNS_HOST', '127.0.0.1')
PORT = int(os.getenv('GUARDNS_DNS_PORT', '5353'))
LOG_URL = os.getenv('GUARDNS_LOG_URL', 'http://127.0.0.1/guarddns-xampp/api/log_dns.php')
LOG_API_KEY = os.getenv('GUARDDNS_LOG_API_KEY', '').strip()
UPSTREAMS = [s.strip() for s in os.getenv('GUARDDNS_UPSTREAM', '1.1.1.1:53,8.8.8.8:53').split(',') if s.strip()]
URLHAUS_AUTH_KEY = os.getenv('GUARDNS_URLHAUS_AUTH_KEY', '').strip()
FEED_URL_OVERRIDE = os.getenv('GUARDNS_FEED_URL', '').strip()
FEED_REFRESH = int(os.getenv('GUARDNS_FEED_REFRESH', '21600'))
HTTP_TIMEOUT = float(os.getenv('GUARDNS_HTTP_TIMEOUT', '8'))
DNS_TIMEOUT = float(os.getenv('GUARDNS_DNS_TIMEOUT', '2'))
AI_URL = os.getenv('GUARDDNS_AI_URL', 'http://127.0.0.1:8000').rstrip('/')
AI_TIMEOUT = float(os.getenv('GUARDDNS_AI_TIMEOUT', '1.0'))
AI_KEY = os.getenv('GUARDDNS_API_KEY', os.getenv('GUARDDNS_AI_KEY', '')).strip()
ALERT_IP = os.getenv('GUARDDNS_ALERT_IP', '127.0.0.1')
BLOCK_SUSPICIOUS = os.getenv('GUARDDNS_BLOCK_SUSPICIOUS', '0') == '1'
POLICY = os.getenv('GUARDDNS_POLICY', 'balanced').strip().lower()
DECISION_TTL = int(os.getenv('GUARDDNS_DECISION_TTL', '600'))
WORKERS = int(os.getenv('GUARDDNS_WORKERS', '32'))

SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
logging.basicConfig(level=os.getenv('GUARDNS_LOG_LEVEL', 'INFO'), format='%(asctime)s %(levelname)s %(message)s')
log = logging.getLogger('guarddns-dns')

blocked_domains: set = set()
last_feed_update = 0.0
_cache: dict = {}
_cache_lock = threading.Lock()
_log_queue: queue.Queue = queue.Queue(maxsize=5000)
_last_warn: dict = {}
_NAME_RE = re.compile(r'^[a-z0-9.-]+$')
_SKIP_SUFFIX = ('.arpa', '.local', '.lan', '.home', '.internal', '.localdomain', '.localhost')


def warn_throttled(key: str, msg: str, *args) -> None:
    now = time.time()
    if now - _last_warn.get(key, 0) > 60:
        _last_warn[key] = now
        log.warning(msg, *args)


def parse_server(value: str):
    value = value.strip()
    if value.startswith('[') and ']:' in value:
        host, _, port = value[1:].partition(']:')
    else:
        host, sep, port = value.rpartition(':')
        if not sep:
            return value, 53
    port_number = int(port)
    if not host or not 1 <= port_number <= 65535:
        raise ValueError(f'Servidor upstream inválido: {value}')
    return host.strip('[]'), port_number


# ---------------- Lista URLhaus ----------------
def refresh_feed(force: bool = False) -> None:
    global blocked_domains, last_feed_update
    if not force and time.time() - last_feed_update < FEED_REFRESH:
        return
    if FEED_URL_OVERRIDE:
        feed_url = FEED_URL_OVERRIDE
    elif URLHAUS_AUTH_KEY:
        feed_url = f'https://urlhaus-api.abuse.ch/v2/files/exports/{URLHAUS_AUTH_KEY}/hostfile.txt'
    else:
        log.warning('Sin GUARDNS_URLHAUS_AUTH_KEY: se omite URLhaus (el motor de IA sigue activo).')
        last_feed_update = time.time()
        return
    request = urllib.request.Request(feed_url, headers={'User-Agent': 'GuardDNS-Lab/1.0'})
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT, context=SSL_CONTEXT) as response:
            content = response.read().decode('utf-8', errors='ignore')
        fresh = set()
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split()
            if len(parts) >= 2 and parts[0] in {'127.0.0.1', '0.0.0.0'}:
                domain = parts[1].strip('.').lower()
                if '.' in domain and not domain.startswith('localhost'):
                    fresh.add(domain)
        if fresh:
            blocked_domains = fresh
            last_feed_update = time.time()
            log.info('Lista URLhaus actualizada: %s dominios', len(blocked_domains))
        else:
            log.warning('URLhaus respondió sin dominios; se conserva la última lista válida')
    except (urllib.error.URLError, TimeoutError, UnicodeError, OSError) as exc:
        log.error('No se pudo actualizar URLhaus: %s', exc)
        last_feed_update = time.time() - max(0, FEED_REFRESH - 300)


def feed_loop() -> None:
    while True:
        time.sleep(60)
        try:
            refresh_feed()
        except Exception:  # noqa: BLE001
            log.exception('Error en la actualización de la lista')


def is_blocked(domain: str) -> bool:
    # Coincidencia exacta: evita bloquear dominios hermanos o subdominios
    # ajenos por una entrada demasiado amplia en un feed.
    return domain.lower().rstrip('.') in blocked_domains


# ---------------- Motor de IA ----------------
def ask_ai(domain: str):
    url = f'{AI_URL}/predict?domain={urllib.parse.quote(domain)}'
    headers = {'X-API-Key': AI_KEY} if AI_KEY else {}
    try:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=AI_TIMEOUT) as response:
            result = json.loads(response.read().decode('utf-8'))
        if not isinstance(result, dict):
            raise ValueError('La API de IA devolvió una respuesta no válida.')
        return result
    except Exception as exc:  # noqa: BLE001
        warn_throttled('ai', 'Motor de IA no disponible (%s): se permite sin análisis.', exc)
        return None


def cache_get(domain: str):
    with _cache_lock:
        item = _cache.get(domain)
        if item and item[0] > time.time():
            return item[1]
    return None


def cache_set(domain: str, decision: dict, ttl: int | None = None) -> None:
    with _cache_lock:
        if len(_cache) > 50_000:
            _cache.clear()
        effective_ttl = DECISION_TTL if ttl is None else max(1, ttl)
        _cache[domain] = (time.time() + effective_ttl, decision)


def decide(domain: str) -> dict:
    cached = cache_get(domain)
    if cached:
        return cached
    # Consultar primero FastAPI permite que su allowlist verificada tenga
    # precedencia sobre feeds locales. Si FastAPI no responde, se conserva
    # el bloqueo local URLhaus como respaldo.
    r = ask_ai(domain)
    if r is None:
        if is_blocked(domain):
            d = {'blocked': True, 'classification': 'malicious', 'risk_score': 100, 'source': 'urlhaus',
                 'domain_age_days': None, 'registered_at': None,
                 'reasons': ['Coincidencia en la lista local URLhaus; FastAPI no disponible.'], 'latency_ms': 0}
            cache_set(domain, d)
            return d
        return {'blocked': False, 'classification': 'trusted', 'risk_score': 0, 'source': 'fallback',
                'domain_age_days': None, 'registered_at': None,
                'reasons': ['Motor de IA no disponible: el dominio se permitió sin análisis.'], 'latency_ms': 0}

    classification = r.get('classification', 'suspicious')
    if classification not in {'trusted', 'suspicious', 'malicious'}:
        classification = 'suspicious'
    try:
        risk_score = max(0, min(100, int(r.get('risk_score', 0))))
    except (TypeError, ValueError):
        risk_score = 0
    reasons = r.get('reasons', [])
    if not isinstance(reasons, list):
        reasons = []
    reasons = [str(reason)[:500] for reason in reasons[:20]]
    blocked = r.get('action') == 'blocked' or (POLICY == 'legacy' and BLOCK_SUSPICIOUS and classification == 'suspicious')
    try:
        latency_ms = float(r.get('latency_ms', 0) or 0)
        if not (latency_ms >= 0 and latency_ms < float('inf')):
            latency_ms = 0.0
    except (TypeError, ValueError):
        latency_ms = 0.0
    age_value = r.get('domain_age_days')
    try:
        domain_age_days = None if age_value is None else max(0, min(65535, int(age_value)))
    except (TypeError, ValueError):
        domain_age_days = None
    registered_at = r.get('registered_at')
    if not isinstance(registered_at, str):
        registered_at = None
    d = {'blocked': blocked, 'classification': classification, 'risk_score': risk_score,
         'domain_age_days': domain_age_days, 'registered_at': registered_at,
         'reasons': reasons, 'source': str(r.get('source', 'model'))[:32],
         'latency_ms': max(0, min(60000, latency_ms))}
    # Si falta RDAP y el resultado es sospechoso, renueva pronto la consulta a
    # FastAPI para recoger un resultado RDAP que ya haya llegado en segundo plano.
    short_ttl = 30 if classification in {'suspicious', 'malicious'} and domain_age_days is None else None
    cache_set(domain, d, ttl=short_ttl)
    return d


# ---------------- Bitácora (asíncrona) ----------------
def post_log(payload: dict, timeout: float) -> None:
    headers = {'Content-Type': 'application/json'}
    if LOG_API_KEY:
        headers['X-API-Key'] = LOG_API_KEY
    req = urllib.request.Request(LOG_URL, data=json.dumps(payload).encode('utf-8'),
                                 headers=headers, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as response:
        response.read(1024)
        if response.status not in (200, 201):
            raise OSError(f'HTTP {response.status} al registrar la bitácora')


def log_decision(domain: str, d: dict) -> None:
    payload = {'domain': domain, 'risk_score': d['risk_score'], 'classification': d['classification'],
               'action': 'blocked' if d['blocked'] else 'allowed', 'source': d.get('source', 'unknown'),
               'domain_age_days': d.get('domain_age_days'), 'registered_at': d.get('registered_at'),
               'reasons': d['reasons'], 'latency_ms': d['latency_ms']}

    # Para un bloqueo se intenta registrar antes de responder DNS. Así la alerta
    # PHP puede recuperar inmediatamente el puntaje y los motivos. Si falla,
    # se pasa a la cola y nunca se interrumpe el servicio DNS.
    if d['blocked']:
        try:
            post_log(payload, timeout=min(0.8, HTTP_TIMEOUT))
            return
        except Exception as exc:  # noqa: BLE001
            warn_throttled('log-blocked', 'No se pudo registrar el bloqueo de forma inmediata: %s', exc)

    try:
        _log_queue.put_nowait(payload)
    except queue.Full:
        warn_throttled('logq', 'Cola de bitácora llena: se descartan registros.')


def log_worker() -> None:
    while True:
        payload = _log_queue.get()
        try:
            post_log(payload, timeout=HTTP_TIMEOUT)
        except Exception as exc:  # noqa: BLE001
            warn_throttled('log', 'No se pudo guardar en la bitácora (¿Apache/MySQL/API key?): %s', exc)
        finally:
            _log_queue.task_done()


# ---------------- Respuestas DNS ----------------
def alert_reply(request: DNSRecord, qtype: str) -> bytes:
    reply = request.reply()
    reply.header.aa = 1
    if qtype == 'A':
        reply.add_answer(RR(request.q.qname, QTYPE.A, rdata=A(ALERT_IP), ttl=30))
    return reply.pack()      # AAAA/HTTPS/otros: NOERROR sin respuesta (el cliente usa la A)


def servfail(request: DNSRecord) -> bytes:
    reply = request.reply()
    reply.header.rcode = RCODE.SERVFAIL
    return reply.pack()


def forward(packet: bytes) -> bytes:
    last = None
    for server in UPSTREAMS:
        host, port = parse_server(server)
        try:
            addresses = socket.getaddrinfo(host, port, type=socket.SOCK_DGRAM)
            for family, socktype, proto, _canonname, sockaddr in addresses:
                try:
                    with socket.socket(family, socktype, proto) as upstream_sock:
                        upstream_sock.settimeout(DNS_TIMEOUT)
                        upstream_sock.sendto(packet, sockaddr)
                        return upstream_sock.recvfrom(4096)[0]
                except OSError as exc:
                    last = exc
        except OSError as exc:      # incluye socket.timeout y error DNS upstream
            last = exc
    raise last or OSError('sin upstream')


def analyzable(domain: str) -> bool:
    return '.' in domain and bool(_NAME_RE.match(domain)) and not domain.endswith(_SKIP_SUFFIX)


def handle(packet: bytes) -> bytes:
    request = DNSRecord.parse(packet)
    if len(request.questions) != 1:
        return request.reply().pack()
    question = request.questions[0]
    domain = str(question.qname).rstrip('.').lower()
    try:
        qtype = QTYPE[question.qtype]
    except Exception:  # noqa: BLE001
        qtype = str(question.qtype)

    if qtype in ('A', 'AAAA', 'HTTPS') and analyzable(domain):
        d = decide(domain)
        if qtype == 'A':
            log.info('%-45s %-5s %-10s riesgo=%s [%s]', domain, qtype, 'BLOQUEADO' if d['blocked'] else 'PERMITIDO',
                     d['risk_score'], d['source'])
            log_decision(domain, d)
        if d['blocked']:
            return alert_reply(request, qtype)
    try:
        return forward(packet)
    except OSError as exc:
        warn_throttled('up', 'Ningún upstream respondió (%s). Prueba otro con GUARDDNS_UPSTREAM.', exc)
        return servfail(request)


def worker(sock: socket.socket, packet: bytes, address) -> None:
    try:
        sock.sendto(handle(packet), address)
    except Exception:  # noqa: BLE001
        log.exception('Error procesando consulta desde %s', address)


def check_ai_after_start() -> None:
    """Comprueba el asistente en segundo plano; no retrasa el arranque del DNS."""
    ai_ok = ask_ai('example.com') is not None
    log.info('Asistente IA %s (%s).', 'disponible' if ai_ok else 'no disponible; DNS continúa en modo independiente', AI_URL)


def main() -> None:
    threading.Thread(target=feed_loop, daemon=True).start()
    threading.Thread(target=log_worker, daemon=True).start()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if hasattr(socket, 'SIO_UDP_CONNRESET'):          # Windows: ignora errores ICMP de clientes caídos
        sock.ioctl(socket.SIO_UDP_CONNRESET, False)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((HOST, PORT))
    sock.settimeout(1.0)     # en Windows, sin esto Ctrl+C no responde mientras se espera un paquete
    log.info('GuardDNS DNS principal escuchando en %s:%s | upstreams=%s', HOST, PORT, ','.join(UPSTREAMS))
    log.info('Asistente IA externo: %s | IP de alerta=%s | bloquear sospechosos=%s | autenticacion_bitacora=%s',
             AI_URL, ALERT_IP, BLOCK_SUSPICIOUS, 'configurada' if LOG_API_KEY else 'FALTA CONFIGURAR')
    # El DNS ya está escuchando. Las comprobaciones externas se realizan en segundo plano.
    threading.Thread(target=refresh_feed, kwargs={'force': True}, daemon=True).start()
    threading.Thread(target=check_ai_after_start, daemon=True).start()
    pool = ThreadPoolExecutor(max_workers=WORKERS)
    try:
        while True:
            try:
                packet, address = sock.recvfrom(4096)
            except (socket.timeout, ConnectionResetError):
                continue
            pool.submit(worker, sock, packet, address)
    except KeyboardInterrupt:
        log.info('Gateway detenido.')


if __name__ == '__main__':
    main()
