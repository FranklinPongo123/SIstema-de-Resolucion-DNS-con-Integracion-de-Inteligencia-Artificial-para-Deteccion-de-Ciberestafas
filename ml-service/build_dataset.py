"""Paso 2: une las fuentes, limpia, balancea y genera data/dataset.csv.

Columnas: domain, label (0 legítimo / 1 malicioso), source, group (dominio registrable).
El campo `group` se usa en el entrenamiento para que un mismo dominio registrable
nunca quede a la vez en entrenamiento y prueba (evita fuga de datos).
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

from bolivia_data import (BRANDS, KEYWORDS_BOLIVIA, LEGIT_BOLIVIA_EXTRA, LURE_WORDS,
                          OFFICIAL_DOMAINS, SUSPICIOUS_TLDS)
from features import normalize_host, registered_domain

ROOT = Path(__file__).parent
RAW = ROOT / 'data' / 'raw'
OUT = ROOT / 'data' / 'dataset.csv'
SEED = 42
# PhishTank se incorpora solo desde el feed verified+online.
CAP = {'phishing_database': 100_000, 'openphish': 50_000, 'urlhaus': 50_000, 'phishtank': 50_000}
N_SYNTH_BO = 8_000
PREFIXES = ['www', 'mail', 'app', 'api', 'cdn', 'm', 'login', 'accounts', 'portal', 'shop', 'static', 'secure']
rng = random.Random(SEED)


def load(name: str) -> list:
    p = RAW / f'{name}.txt'
    if not p.exists():
        print(f'  (sin datos: {name})')
        return []
    seen, out = set(), []
    for line in p.read_text(encoding='utf-8', errors='ignore').splitlines():
        h = normalize_host(line)
        if h and h not in seen:
            seen.add(h)
            out.append(h)
    print(f'  {name}: {len(out):,} válidos')
    return out


# ---------- generación sintética de typosquatting boliviano ----------
HOMOGLYPH = {'o': '0', 'l': '1', 'i': '1', 'a': '4', 'e': '3', 's': '5'}


def typo(name: str) -> str:
    op = rng.choice(['omit', 'dup', 'swap', 'leet', 'hyphen', 'none'])
    i = rng.randrange(len(name))
    if op == 'omit' and len(name) > 4:
        return name[:i] + name[i + 1:]
    if op == 'dup':
        return name[:i] + name[i] + name[i:]
    if op == 'swap' and i < len(name) - 1:
        return name[:i] + name[i + 1] + name[i] + name[i + 2:]
    if op == 'leet':
        cand = [k for k, c in enumerate(name) if c in HOMOGLYPH]
        if cand:
            k = rng.choice(cand)
            return name[:k] + HOMOGLYPH[name[k]] + name[k + 1:]
    if op == 'hyphen' and i > 1:
        return name[:i] + '-' + name[i:]
    return name


def random_tld() -> str:
    r = rng.random()
    if r < 0.5:
        return rng.choice(sorted(SUSPICIOUS_TLDS))
    if r < 0.85:
        return rng.choice(['com', 'net', 'info', 'org'])
    return rng.choice(['com.bo', 'bo'])


def synth_bolivia(n: int) -> list:
    names = [b for b in BRANDS if len(b) >= 4]
    kws = LURE_WORDS + KEYWORDS_BOLIVIA
    out = set()
    guard = 0
    while len(out) < n and guard < n * 20:
        guard += 1
        b = rng.choice(names)
        base = typo(b) if rng.random() < 0.6 else b
        kw = rng.choice(kws)
        pattern = rng.choice(['{b}', '{b}-{k}', '{k}-{b}', '{b}{k}', 'sub', 'www'])
        tld = random_tld()
        if pattern == 'sub':
            host = f'{base}.{kw}-{rng.randrange(10, 999)}.{tld}'
        elif pattern == 'www':
            host = f'www.{base}-{kw}.{tld}'
        else:
            host = pattern.format(b=base, k=kw) + '.' + tld
        host = normalize_host(host)
        if host and registered_domain(host) not in OFFICIAL_DOMAINS:
            out.add(host)
    return sorted(out)


def main() -> None:
    print('Cargando fuentes...')
    legit = load('tranco')
    if not legit:
        raise SystemExit('No hay lista de dominios legítimos. Ejecuta primero download_data.py')
    legit_regs = {registered_domain(h) for h in legit}

    rows = []  # (domain, label, source)
    # --- Legítimos: se añaden subdominios comunes a una parte para no sesgar el modelo ---
    for h in legit:
        if rng.random() < 0.30:
            rows.append((f'{rng.choice(PREFIXES)}.{h}', 0, 'legit_aug'))
        else:
            rows.append((h, 0, 'tranco'))
    # Dominios legítimos de Bolivia (oficiales + extra), repetidos con prefijos
    for d in sorted(OFFICIAL_DOMAINS) + LEGIT_BOLIVIA_EXTRA:
        rows.append((d, 0, 'legit_bo'))
        for pre in rng.sample(PREFIXES + ['online', 'banca', 'ebanking'], 4):
            rows.append((f'{pre}.{d}', 0, 'legit_bo'))

    # --- Maliciosos reales (tope proporcional a los legítimos: máx. 1.5x) ---
    dropped = 0
    scale = min(1.0, 1.5 * len(legit) / sum(CAP.values()))
    for src in ('phishing_database', 'openphish', 'urlhaus', 'phishtank'):
        hosts = load(src)
        rng.shuffle(hosts)
        kept = 0
        for h in hosts:
            if kept >= int(CAP[src] * scale):
                break
            reg = registered_domain(h)
            if reg in legit_regs or reg in OFFICIAL_DOMAINS:   # etiqueta ambigua: se descarta
                dropped += 1
                continue
            rows.append((h, 1, src))
            kept += 1
    # --- Maliciosos sintéticos (typosquatting y engaño local en Bolivia) ---
    for h in synth_bolivia(N_SYNTH_BO):
        rows.append((h, 1, 'synthetic_bo'))

    # --- Retroalimentación revisada por una persona (opcional) ---
    # Solo se incorporan etiquetas exportadas desde domain_feedback con reviewed=1.
    feedback_file = RAW / 'feedback_verified.csv'
    if feedback_file.exists():
        added_feedback = 0
        with feedback_file.open(encoding='utf-8-sig', newline='') as f:
            for item in csv.DictReader(f):
                host = normalize_host(item.get('domain', ''))
                raw_label = str(item.get('label', '')).strip().lower()
                label = 0 if raw_label in {'0', 'trusted', 'legitimo', 'legítimo'} else 1 if raw_label in {'1', 'malicious', 'phishing', 'malicioso'} else None
                if host and label is not None:
                    rows.append((host, label, 'verified_feedback'))
                    added_feedback += 1
        print(f'  Retroalimentación revisada incorporada: {added_feedback:,}')
    else:
        print('  Sin feedback_verified.csv: se omite la retroalimentación manual.')

    # Deduplicar por (domain): si aparece con dos etiquetas, se conserva la legítima
    best = {}
    for d, y, s in rows:
        if d not in best or y < best[d][0]:
            best[d] = (y, s)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    counts = {}
    with OUT.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['domain', 'label', 'source', 'group'])
        for d, (y, s) in best.items():
            w.writerow([d, y, s, registered_domain(d)])
            counts[(y, s)] = counts.get((y, s), 0) + 1
    print(f'\nDescartados por etiqueta ambigua: {dropped:,}')
    print('Dataset generado:', OUT)
    for (y, s), c in sorted(counts.items()):
        print(f"  {'malicioso' if y else 'legítimo ':10s} {s:18s} {c:>9,}")
    print('\nSiguiente paso: python train.py')


if __name__ == '__main__':
    main()
