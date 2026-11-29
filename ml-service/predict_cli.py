"""Prueba rápida del modelo:  python predict_cli.py dominio1.com dominio2.xyz ..."""
import json
import sys

from scorer import Scorer

if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('Uso: python predict_cli.py dominio [dominio ...]')
    scorer = Scorer()
    print(f'Modelo: {scorer.version} | umbral bloqueo={scorer.t_block:.3f} | umbral aviso={scorer.t_warn:.3f}\n')
    for d in sys.argv[1:]:
        try:
            r = scorer.predict(d)
            print(f"{r['domain']:45s} {r['classification']:10s} p={r['probability']:.3f}  ({r['latency_ms']} ms)")
            for reason in r['reasons']:
                print(f'    - {reason}')
        except ValueError as e:
            print(f'{d}: {e}')
