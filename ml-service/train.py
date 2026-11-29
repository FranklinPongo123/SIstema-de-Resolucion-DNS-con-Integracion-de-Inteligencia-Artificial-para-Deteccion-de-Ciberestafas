"""Paso 3: entrena y evalúa el modelo. Genera models/guarddns_model.joblib y models/metrics.json.

Modelo = promedio de tres clasificadores complementarios:
  A) n-gramas de caracteres (TF-IDF) + Regresión Logística
  B) características léxicas + HistGradientBoosting
  C) características léxicas + ExtraTrees
Los umbrales de decisión se eligen sobre validación fijando una tasa de falsos positivos máxima.
"""
from __future__ import annotations

import csv
import json
import time
import zlib
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier, ExtraTreesClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline

from features import FEATURE_NAMES, analyze, text_view

ROOT = Path(__file__).parent
DATASET = ROOT / 'data' / 'dataset.csv'
MODEL_OUT = ROOT / 'models' / 'guarddns_model.joblib'
METRICS_OUT = ROOT / 'models' / 'metrics.json'
FPR_BLOCK, FPR_WARN = 0.005, 0.02      # tasa máxima de falsos positivos para bloquear / avisar
SEED = 42


def bucket(group: str) -> int:
    return zlib.crc32(group.encode()) % 100


def threshold_for_fpr(neg_scores: np.ndarray, fpr: float) -> float:
    """Umbral t tal que (p > t) produce a lo sumo `fpr` de falsos positivos sobre los negativos."""
    s = np.sort(neg_scores)[::-1]
    k = int(np.floor(fpr * len(s)))
    return float(s[k]) if k < len(s) else -1.0


def metrics_at(y, p, t, prevalence=0.01) -> dict:
    pred = p > t
    tp = int(np.sum(pred & (y == 1))); fp = int(np.sum(pred & (y == 0)))
    fn = int(np.sum(~pred & (y == 1))); tn = int(np.sum(~pred & (y == 0)))
    tpr = tp / max(tp + fn, 1); fpr = fp / max(fp + tn, 1)
    prec = tp / max(tp + fp, 1)
    f1 = 2 * prec * tpr / max(prec + tpr, 1e-9)
    prec_real = tpr * prevalence / max(tpr * prevalence + fpr * (1 - prevalence), 1e-12)
    return {'umbral': round(float(t), 4), 'recall': round(tpr, 4), 'fpr': round(fpr, 5),
            'precision': round(prec, 4), 'f1': round(f1, 4),
            f'precision_con_prevalencia_{prevalence:.0%}': round(prec_real, 4),
            'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn}


def main() -> None:
    t0 = time.time()
    with DATASET.open(encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    print(f'Dataset: {len(rows):,} filas. Extrayendo características...')
    hosts = [r['domain'] for r in rows]
    y = np.array([int(r['label']) for r in rows])
    src = np.array([r['source'] for r in rows])
    b = np.array([bucket(r['group']) for r in rows])
    X_num = np.array([analyze(h).features for h in hosts], dtype=np.float64)
    X_txt = np.array([text_view(h) for h in hosts])
    tr, va, te = b < 70, (b >= 70) & (b < 85), b >= 85
    print(f'  entrenamiento={tr.sum():,}  validación={va.sum():,}  prueba={te.sum():,}  ({time.time() - t0:.0f}s)')

    print('Entrenando modelo A (n-gramas + regresión logística)...')
    text_model = make_pipeline(
        TfidfVectorizer(analyzer='char', ngram_range=(2, 4), min_df=3, sublinear_tf=True,
                        lowercase=False, max_features=200_000, dtype=np.float32),
        LogisticRegression(C=4.0, solver='liblinear', class_weight='balanced', max_iter=300),
    )
    text_model.fit(X_txt[tr], y[tr])

    print('Entrenando modelo B (características + gradient boosting)...')
    gb = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, max_leaf_nodes=48,
                                        class_weight='balanced', early_stopping=True,
                                        validation_fraction=0.1, random_state=SEED)
    gb.fit(X_num[tr], y[tr])

    print('Entrenando modelo C (ExtraTrees + características)...')
    extra = ExtraTreesClassifier(n_estimators=300, max_depth=28, min_samples_leaf=2,
                                 max_features='sqrt', class_weight='balanced',
                                 n_jobs=-1, random_state=SEED)
    extra.fit(X_num[tr], y[tr])

    def scores(mask):
        pa = text_model.predict_proba(X_txt[mask])[:, 1]
        pb = gb.predict_proba(X_num[mask])[:, 1]
        pc = extra.predict_proba(X_num[mask])[:, 1]
        return pa, pb, pc, (pa + pb + pc) / 3

    pa_v, pb_v, pc_v, pe_v = scores(va)
    t_block = threshold_for_fpr(pe_v[y[va] == 0], FPR_BLOCK)
    t_warn = min(threshold_for_fpr(pe_v[y[va] == 0], FPR_WARN), t_block)
    print(f'Umbrales (elegidos en validación): aviso>{t_warn:.3f}  bloqueo>{t_block:.3f}')

    pa, pb, pc, pe = scores(te)
    yt, st = y[te], src[te]
    report = {
        'version': time.strftime('%Y-%m-%d'), 'sklearn': sklearn.__version__,
        'n_train': int(tr.sum()), 'n_val': int(va.sum()), 'n_test': int(te.sum()),
        'fpr_objetivo_bloqueo': FPR_BLOCK, 'fpr_objetivo_aviso': FPR_WARN,
        'auc': {'texto': round(roc_auc_score(yt, pa), 4), 'hist_gradient_boosting': round(roc_auc_score(yt, pb), 4),
                'extra_trees': round(roc_auc_score(yt, pc), 4), 'ensamble': round(roc_auc_score(yt, pe), 4)},
        'average_precision_ensamble': round(average_precision_score(yt, pe), 4),
        'bloqueo': metrics_at(yt, pe, t_block), 'aviso': metrics_at(yt, pe, t_warn),
        'recall_por_fuente': {},
    }
    for s in sorted(set(st[yt == 1])):
        m = (st == s) & (yt == 1)
        report['recall_por_fuente'][s] = {'n': int(m.sum()),
                                          'bloqueado': round(float(np.mean(pe[m] > t_block)), 4),
                                          'detectado_o_aviso': round(float(np.mean(pe[m] > t_warn)), 4)}
    print('Calculando importancia de características...')
    idx = np.random.RandomState(SEED).choice(len(yt), size=min(20_000, len(yt)), replace=False)
    imp = permutation_importance(gb, X_num[te][idx], yt[idx], scoring='roc_auc', n_repeats=3, random_state=SEED)
    order = np.argsort(imp.importances_mean)[::-1]
    report['importancia_caracteristicas'] = {FEATURE_NAMES[i]: round(float(imp.importances_mean[i]), 5) for i in order}

    MODEL_OUT.parent.mkdir(exist_ok=True)
    joblib.dump({'text_model': text_model, 'gb_model': gb, 'extra_model': extra, 't_block': t_block, 't_warn': t_warn,
                 'version': report['version'], 'feature_names': FEATURE_NAMES}, MODEL_OUT, compress=3)
    METRICS_OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')

    print('\n================ RESULTADOS EN PRUEBA (datos no vistos) ================')
    print(f"AUC  texto={report['auc']['texto']}  HGB={report['auc']['hist_gradient_boosting']}  ExtraTrees={report['auc']['extra_trees']}  ensamble={report['auc']['ensamble']}")
    for nombre in ('bloqueo', 'aviso'):
        m = report[nombre]
        print(f"[{nombre.upper():7s}] recall={m['recall']:.3f}  FPR={m['fpr']:.4f}  precisión={m['precision']:.3f}  F1={m['f1']:.3f}")
    print('Recall por fuente:', json.dumps(report['recall_por_fuente'], ensure_ascii=False))
    print('Top características:', list(report['importancia_caracteristicas'].items())[:6])
    print(f'\nModelo guardado en {MODEL_OUT}  ({time.time() - t0:.0f}s en total)')


if __name__ == '__main__':
    main()
