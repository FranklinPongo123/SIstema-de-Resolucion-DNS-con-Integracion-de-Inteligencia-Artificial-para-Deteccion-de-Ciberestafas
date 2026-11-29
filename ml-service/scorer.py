"""Carga modelos compatibles (v1/v2) y aplica política ML prudente.
La decisión de bloqueo se combina después con reputación externa en api_server.
"""
from __future__ import annotations
import time
from pathlib import Path
import joblib
import numpy as np
from features import analyze, explain, normalize_host, text_view
MODEL_PATH = Path(__file__).parent / 'models' / 'guarddns_model.joblib'

class Scorer:
    def __init__(self, path: Path = MODEL_PATH):
        bundle = joblib.load(path)
        self.text_model = bundle['text_model']
        self.gb_model = bundle['gb_model']
        self.extra_model = bundle.get('extra_model')
        self.t_block = float(bundle.get('t_block', 0.95))
        self.t_warn = float(bundle.get('t_warn', 0.65))
        self.version = bundle.get('version', 'desconocida')

    def probability(self, a) -> float:
        probs = [float(self.text_model.predict_proba([text_view(a.host)])[0, 1]),
                 float(self.gb_model.predict_proba(np.array([a.features]))[0, 1])]
        if self.extra_model is not None:
            probs.append(float(self.extra_model.predict_proba(np.array([a.features]))[0, 1]))
        return float(np.mean(probs))

    def predict(self, raw_host: str) -> dict:
        t0 = time.perf_counter()
        host = normalize_host(raw_host)
        if not host:
            raise ValueError('Dominio inválido')
        a = analyze(host)
        p = self.probability(a)
        reasons = explain(a)
        if p > self.t_warn and not reasons:
            reasons = ['El modelo estadístico encontró similitudes con dominios maliciosos conocidos.']
        # ML por sí solo no bloquea: exige evidencia adicional en api_server.
        if p >= self.t_block:
            cls, action = 'malicious', 'review'
        elif p >= self.t_warn:
            cls, action = 'suspicious', 'allowed'
        else:
            cls, action = 'trusted', 'allowed'
        return {'domain': host, 'probability': round(p, 4), 'risk_score': int(round(p * 100)),
                'classification': cls, 'action': action, 'reasons': reasons,
                'signals': {'brand_similarity': a.info.get('typo_target') is not None,
                            'brand': a.info.get('brand'), 'typo_target': a.info.get('typo_target')},
                'latency_ms': round((time.perf_counter() - t0) * 1000, 3)}
