"""Extracción de características léxicas de un nombre de dominio.

Este módulo lo comparten el entrenamiento y la API, de modo que el modelo
siempre ve exactamente las mismas variables al entrenar y al predecir.
Solo usa el nombre del dominio (un DNS no ve la URL completa).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from bolivia_data import (BRANDS, KEYWORDS_BOLIVIA, KEYWORDS_GENERIC,
                          MULTI_PART_SUFFIXES, OFFICIAL_DOMAINS, SUSPICIOUS_TLDS)

try:  # opcional: acelera la distancia de Levenshtein si está instalado
    from rapidfuzz.distance import Levenshtein as _RF
except ImportError:  # pragma: no cover
    _RF = None

_HOST_RE = re.compile(r'^[a-z0-9\-\.]+$')
_VOWELS = set('aeiou')
_CONSONANT_RUN = re.compile(r'[bcdfghjklmnpqrstvwxyz]+')
_DIGIT_RUN = re.compile(r'[0-9]+')
_LEET_MIX = re.compile(r'(?<=[a-z])[0-9]|[0-9](?=[a-z])')
_LEET_L = str.maketrans('013457@$', 'oleastas')   # 1 -> l
_LEET_I = str.maketrans('013457@$', 'oieastas')   # 1 -> i

# Marcas ordenadas de la más larga a la más corta (tigomoney antes que tigo)
BRAND_NAMES = sorted(BRANDS, key=len, reverse=True)
LONG_BRANDS = [b for b in BRAND_NAMES if len(b) >= 5]

FEATURE_NAMES = [
    'len_host', 'n_labels', 'n_subdomains', 'len_sld', 'sld_digit_ratio',
    'sld_hyphens', 'sld_entropy', 'sld_vowel_ratio', 'sld_max_consonant_run',
    'sld_max_digit_run', 'host_digit_ratio', 'max_label_len', 'mean_label_len',
    'tld_suspicious', 'tld_len', 'tld_is_bo', 'is_punycode', 'looks_like_ip',
    'leet_mix', 'kw_generic', 'kw_bolivia', 'brand_hit', 'brand_impersonation',
    'brand_similarity', 'typosquat',
]


def normalize_host(raw: str) -> str:
    """Devuelve el host en minúsculas o '' si no es un nombre de dominio válido."""
    h = (raw or '').strip().lower().rstrip('.')
    if h.startswith('*.'):
        h = h[2:]
    if not h or '.' not in h or len(h) > 253 or not _HOST_RE.match(h):
        return ''
    for label in h.split('.'):
        if not label or len(label) > 63 or label.startswith('-') or label.endswith('-'):
            return ''
    return h


def split_host(host: str):
    """(subdominios, sld, sufijo). Ej.: www.banco-x.com.bo -> (['www'], 'banco-x', 'com.bo')"""
    labels = host.split('.')
    if len(labels) == 1:
        return [], labels[0], ''
    n_suffix = 2 if len(labels) >= 3 and '.'.join(labels[-2:]) in MULTI_PART_SUFFIXES else 1
    sld = labels[-(n_suffix + 1)]
    return labels[:-(n_suffix + 1)], sld, '.'.join(labels[-n_suffix:])


def registered_domain(host: str) -> str:
    _, sld, suffix = split_host(host)
    return f'{sld}.{suffix}' if suffix else sld


def text_view(host: str) -> str:
    """Cadena que ve el modelo de n-gramas de caracteres."""
    return f'^{host}$'


def _lev(a: str, b: str, cap: int = 2) -> int:
    """Levenshtein acotada: devuelve cap+1 si la distancia supera cap."""
    if _RF is not None:
        return _RF.distance(a, b, score_cutoff=cap)
    la, lb = len(a), len(b)
    if abs(la - lb) > cap:
        return cap + 1
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        best = i
        ca = a[i - 1]
        for j in range(1, lb + 1):
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != b[j - 1]))
            cur[j] = v
            if v < best:
                best = v
        if best > cap:
            return cap + 1
        prev = cur
    return min(prev[lb], cap + 1)


def _entropy(s: str) -> float:
    if not s:
        return 0.0
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


def _variants(cand: str):
    v1 = cand.translate(_LEET_L)
    return {cand, v1, v1.replace('rn', 'm').replace('vv', 'w'), cand.translate(_LEET_I)}


@dataclass
class Analysis:
    host: str
    registered: str
    features: list
    info: dict = field(default_factory=dict)


def analyze(raw_host: str) -> Analysis:
    host = normalize_host(raw_host)
    if not host:
        raise ValueError('Dominio inválido')
    subs, sld, suffix = split_host(host)
    registered = f'{sld}.{suffix}' if suffix else sld
    tld = suffix.split('.')[-1] if suffix else ''
    labels = host.split('.')
    name_part = '.'.join(subs + [sld])
    flat = re.sub(r'[^a-z0-9]', '', name_part)
    tokens = {t for t in re.split(r'[^a-z0-9]+', name_part) if t}
    official = registered in OFFICIAL_DOMAINS

    # --- Marcas: suplantación y typosquatting ---
    brand_hit = None
    typo_target, best_eff, best_sim = None, 9, 0.0
    if not official:
        for name in BRAND_NAMES:
            if (len(name) >= 6 and name in flat) or name in tokens:
                brand_hit = name
                break
        cands = {sld} | {t for t in sld.split('-') if len(t) >= 5} | {l for l in subs if len(l) >= 5}
        for cand in cands:
            if len(cand) < 5 or len(cand) > 30:
                continue
            for v in _variants(cand):
                for name in LONG_BRANDS:
                    if abs(len(v) - len(name)) > 2:
                        continue
                    d = _lev(v, name, 2)
                    if d == 0:
                        if v == cand:
                            continue          # coincidencia exacta: ya cuenta como suplantación
                        d = 1                 # difiere solo por sustitución leet (paypa1)
                    if d <= 2 and (d == 1 or len(name) >= 8):
                        sim = 1 - d / len(name)
                        if d < best_eff or (d == best_eff and sim > best_sim):
                            best_eff, best_sim, typo_target = d, sim, name
    impersonation = brand_hit is not None

    kw_g = [k for k in KEYWORDS_GENERIC if k in flat]
    kw_b = [k for k in KEYWORDS_BOLIVIA if k in flat]
    consonant_runs = _CONSONANT_RUN.findall(sld)
    digit_runs = _DIGIT_RUN.findall(sld)
    entropy = _entropy(sld)

    features = [
        len(host), len(labels), len(subs), len(sld),
        sum(c.isdigit() for c in sld) / max(len(sld), 1),
        sld.count('-'), entropy,
        sum(c in _VOWELS for c in sld) / max(len(sld), 1),
        max((len(r) for r in consonant_runs), default=0),
        max((len(r) for r in digit_runs), default=0),
        sum(c.isdigit() for c in host) / len(host),
        max(len(l) for l in labels), sum(len(l) for l in labels) / len(labels),
        1.0 if tld in SUSPICIOUS_TLDS else 0.0, len(tld), 1.0 if tld == 'bo' else 0.0,
        1.0 if 'xn--' in host else 0.0,
        1.0 if re.fullmatch(r'\d{1,3}(\.\d{1,3}){3}', host) else 0.0,
        len(_LEET_MIX.findall(sld)), len(kw_g), len(kw_b),
        1.0 if brand_hit else 0.0, 1.0 if impersonation else 0.0,
        best_sim if typo_target else 0.0, 1.0 if typo_target else 0.0,
    ]
    info = {'official': official, 'brand': brand_hit, 'typo_target': typo_target,
            'kw_generic': kw_g, 'kw_bolivia': kw_b, 'tld': tld, 'entropy': entropy,
            'n_subdomains': len(subs), 'sld': sld}
    return Analysis(host, registered, features, info)


def explain(a: Analysis) -> list:
    """Motivos legibles (para reasons_json y la pantalla de alerta)."""
    i, f = a.info, dict(zip(FEATURE_NAMES, a.features))
    if i['official']:
        return []
    reasons = []
    if i['brand']:
        reasons.append(f"Contiene el nombre «{i['brand']}» pero no es un dominio oficial.")
    if i['typo_target']:
        reasons.append(f"Se parece a «{i['typo_target']}» con pequeñas alteraciones (posible typosquatting).")
    if i['kw_bolivia']:
        reasons.append('Usa términos típicos de estafas locales: ' + ', '.join(i['kw_bolivia'][:4]) + '.')
    if i['kw_generic']:
        reasons.append('Incluye términos de engaño: ' + ', '.join(i['kw_generic'][:4]) + '.')
    if f['tld_suspicious']:
        reasons.append(f"La terminación «.{i['tld']}» es frecuente en dominios fraudulentos.")
    if i['entropy'] > 3.6 and f['len_sld'] >= 12:
        reasons.append('El nombre parece generado al azar (alta entropía).')
    if i['n_subdomains'] >= 3:
        reasons.append('Tiene una cantidad inusual de subdominios.')
    if f['is_punycode']:
        reasons.append('Usa caracteres internacionales (punycode) que pueden imitar letras conocidas.')
    if f['leet_mix'] >= 1 and (i['brand'] or i['typo_target']):
        reasons.append('Mezcla números y letras para imitar una palabra.')
    if f['sld_digit_ratio'] > 0.3:
        reasons.append('Contiene una proporción alta de números.')
    if f['sld_hyphens'] >= 2:
        reasons.append('Contiene varios guiones, típico de dominios de engaño.')
    return reasons
