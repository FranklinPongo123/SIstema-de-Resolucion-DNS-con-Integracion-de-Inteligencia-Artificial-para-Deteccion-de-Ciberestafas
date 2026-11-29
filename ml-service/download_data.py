"""Paso 1: descarga las fuentes de datos gratuitas a data/raw/.

  Legítimos : Tranco top-1M (respaldo: OpenDNS top domains)
  Maliciosos: Phishing.Database, OpenPhish, PhishTank (feed verificado; clave opcional) y URLhaus
              (requiere GUARDNS_URLHAUS_AUTH_KEY; es opcional).

Cada fuente que falle se omite con un aviso; el script sigue con las demás.
"""
from __future__ import annotations

import io
import bz2
import json
import os
import ssl
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlparse

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()

RAW = Path(__file__).parent / 'data' / 'raw'
RAW.mkdir(parents=True, exist_ok=True)
LEGIT_MAX = 200_000          # cuántos dominios de Tranco conservar


def fetch(url: str, timeout: int = 180) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': 'GuardDNS-Research/1.0'})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.read()


def save(name: str, domains: list) -> None:
    path = RAW / f'{name}.txt'
    path.write_text('\n'.join(domains), encoding='utf-8')
    print(f'  [OK] {name}: {len(domains):,} dominios -> {path}')


def host_of(line: str) -> str:
    line = line.strip()
    if '://' in line:
        return (urlparse(line).hostname or '').lower()
    return line.lower()


def legit() -> None:
    print('Legítimos (Tranco)...')
    try:
        data = fetch('https://tranco-list.eu/top-1m.csv.zip')
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            text = z.read(z.namelist()[0]).decode('utf-8', 'ignore')
        domains = [ln.split(',', 1)[1].strip() for ln in text.splitlines() if ',' in ln]
        save('tranco', domains[:LEGIT_MAX])
        return
    except Exception as e:  # noqa: BLE001
        print(f'  [AVISO] Tranco falló ({e}). Probando respaldo OpenDNS (solo ~10k dominios)...')
    try:
        data = fetch('https://raw.githubusercontent.com/opendns/public-domain-lists/master/opendns-top-domains.txt')
        save('tranco', [d.strip() for d in data.decode().splitlines() if d.strip()])
    except Exception as e:  # noqa: BLE001
        print(f'  [ERROR] No se pudo obtener ninguna lista legítima: {e}')


def phishing_database() -> None:
    print('Maliciosos (Phishing.Database)...')
    try:
        data = fetch('https://raw.githubusercontent.com/mitchellkrogza/Phishing.Database/master/phishing-domains-ACTIVE.txt')
        save('phishing_database', [d.strip().lower() for d in data.decode('utf-8', 'ignore').splitlines() if d.strip()])
    except Exception as e:  # noqa: BLE001
        print(f'  [AVISO] Phishing.Database falló: {e}')


def openphish() -> None:
    print('Maliciosos (OpenPhish)...')
    try:
        data = fetch('https://openphish.com/feed.txt')
        save('openphish', sorted({host_of(u) for u in data.decode('utf-8', 'ignore').splitlines() if u.strip()}))
    except Exception as e:  # noqa: BLE001
        print(f'  [AVISO] OpenPhish falló: {e}')


def urlhaus() -> None:
    key = os.getenv('GUARDNS_URLHAUS_AUTH_KEY', '').strip()
    if not key:
        print('Maliciosos (URLhaus): omitido (define GUARDNS_URLHAUS_AUTH_KEY para incluirlo).')
        return
    print('Maliciosos (URLhaus)...')
    try:
        data = fetch(f'https://urlhaus-api.abuse.ch/v2/files/exports/{key}/hostfile.txt')
        out = []
        for ln in data.decode('utf-8', 'ignore').splitlines():
            parts = ln.split()
            if len(parts) >= 2 and parts[0] in {'127.0.0.1', '0.0.0.0'} and not ln.startswith('#'):
                out.append(parts[1].lower())
        save('urlhaus', out)
    except Exception as e:  # noqa: BLE001
        print(f'  [AVISO] URLhaus falló: {e}')




def phishtank() -> None:
    key = os.getenv('GUARDDNS_PHISHTANK_KEY', '').strip()
    if not key:
        print('PhishTank: omitido (define GUARDDNS_PHISHTANK_KEY para descargar el feed verificado).')
        return
    print('Maliciosos (PhishTank: verificados y en línea)...')
    try:
        url = f'https://data.phishtank.com/data/{key}/online-valid.json.bz2'
        data = fetch(url, timeout=240)
        records = json.loads(bz2.decompress(data).decode('utf-8', 'ignore'))
        domains = []
        for item in records:
            if str(item.get('verified', '')).lower() == 'yes' and str(item.get('online', '')).lower() == 'yes':
                host = host_of(item.get('url', ''))
                if host:
                    domains.append(host)
        save('phishtank', sorted(set(domains)))
    except Exception as e:  # noqa: BLE001
        print(f'  [AVISO] PhishTank falló: {e}')

if __name__ == '__main__':
    legit()
    phishing_database()
    openphish()
    phishtank()
    urlhaus()
    print('\nListo. Siguiente paso: python build_dataset.py')
