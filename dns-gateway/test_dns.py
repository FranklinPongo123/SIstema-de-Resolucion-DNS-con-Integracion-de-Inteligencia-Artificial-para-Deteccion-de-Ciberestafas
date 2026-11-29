"""Prueba una consulta A al gateway: python test_dns.py google.com [puerto]"""
from __future__ import annotations

import socket
import sys

from dnslib import DNSRecord, QTYPE, RCODE


def main() -> int:
    if len(sys.argv) < 2:
        print('Uso: python test_dns.py dominio.com [puerto]')
        return 2

    domain = sys.argv[1].strip()
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 5353
    if not domain or not 1 <= port <= 65535:
        print('Dominio o puerto inválido.')
        return 2

    query = DNSRecord.question(domain, 'A')
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(5)
            sock.sendto(query.pack(), ('127.0.0.1', port))
            data, _ = sock.recvfrom(4096)
        response = DNSRecord.parse(data)
    except OSError as exc:
        print(f'No se recibió respuesta del gateway en 127.0.0.1:{port}: {exc}')
        return 1

    answers = [str(rr.rdata) for rr in response.rr if rr.rtype == QTYPE.A]
    print(f'Dominio: {domain}')
    print(f'Puerto: {port}')
    print(f'RCODE: {RCODE[response.header.rcode]}')
    print(f'Respuesta A: {", ".join(answers) if answers else "sin registros A"}')
    print(f'Flag AA: {response.header.aa}')
    if answers == ['127.0.0.1']:
        print('Resultado: el gateway devolvió la IP de la pantalla de alerta.')
    elif answers:
        print('Resultado: se recibió una dirección de resolución del upstream.')
    else:
        print('Resultado: respuesta sin registro A; revisa el tipo de consulta o la decisión DNS.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
