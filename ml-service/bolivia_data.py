"""Conocimiento de dominio para Bolivia: marcas, palabras de engaño y TLD sospechosos.

IMPORTANTE: estas listas son un punto de partida. Los dominios oficiales deben
verificarse manualmente y ampliarse con las entidades de tu comunidad.
"""

# nombre_de_marca -> dominios oficiales (dominio registrable)
BRANDS = {
    # Banca boliviana
    "bancounion": ["bancounion.com.bo"],
    "bnb": ["bnb.com.bo"],
    "bcp": ["bcp.com.bo"],
    "mercantilsantacruz": ["bmsc.com.bo"],
    "bmsc": ["bmsc.com.bo"],
    "bancoganadero": ["bg.com.bo"],
    "bisa": ["bisa.com"],
    "bancosol": ["bancosol.com.bo"],
    "baneco": ["baneco.com.bo"],
    "fassil": ["fassil.com.bo"],
    "prodem": ["prodem.bo"],
    "bancofie": ["bancofie.com.bo"],
    # Telecomunicaciones y servicios
    "tigomoney": ["tigo.com.bo"],
    "tigo": ["tigo.com.bo"],
    "entel": ["entel.bo"],
    "viva": ["viva.com.bo"],
    "boa": ["boa.bo"],
    # Estado
    "segip": ["segip.gob.bo"],
    "impuestos": ["impuestos.gob.bo"],
    "aduana": ["aduana.gob.bo"],
    "ypfb": ["ypfb.gob.bo"],
    # Marcas globales muy suplantadas
    "paypal": ["paypal.com"],
    "facebook": ["facebook.com", "fb.com"],
    "instagram": ["instagram.com"],
    "whatsapp": ["whatsapp.com", "whatsapp.net"],
    "google": ["google.com"],
    "gmail": ["gmail.com"],
    "microsoft": ["microsoft.com", "live.com", "office.com"],
    "netflix": ["netflix.com"],
    "amazon": ["amazon.com"],
    "apple": ["apple.com", "icloud.com"],
    "mercadolibre": ["mercadolibre.com"],
    "binance": ["binance.com"],
    "tiktok": ["tiktok.com"],
    "dhl": ["dhl.com"],
}

OFFICIAL_DOMAINS = {d for doms in BRANDS.values() for d in doms}

# Dominios legítimos bolivianos adicionales (noticias, universidades, etc.). Ampliar/verificar.
LEGIT_BOLIVIA_EXTRA = [
    "lostiempos.com", "la-razon.com", "opinion.com.bo", "paginasiete.bo",
    "eldeber.com.bo", "correodelsur.com", "atb.com.bo", "unitel.bo",
    "umsa.bo", "umss.edu.bo", "ucb.edu.bo", "upb.edu", "gob.bo",
]

# Señales de engaño genéricas (inglés/español)
KEYWORDS_GENERIC = [
    "login", "signin", "secure", "security", "verify", "verification", "account",
    "update", "confirm", "support", "wallet", "payment", "billing", "invoice",
    "banking", "access", "recover", "suspended", "unlock", "official", "alert",
]

# Señales típicas de estafas locales (Bolivia)
KEYWORDS_BOLIVIA = [
    "banco", "banca", "bono", "bonos", "premio", "sorteo", "ganador", "gratis",
    "promocion", "oferta", "factura", "deposito", "transferencia", "cuenta",
    "clave", "token", "tarjeta", "credito", "prestamo", "cedula", "licencia",
    "devolucion", "subsidio", "renta", "dignidad", "juancito", "pinto",
    "canasta", "reintegro", "verificacion", "seguridad", "billetera", "multa",
    "encomienda", "paquete", "entrega", "soat", "solicitud", "reclamar",
]

# Palabras usadas al generar dominios sintéticos de entrenamiento
LURE_WORDS = [
    "seguro", "verificacion", "acceso", "clave", "token", "bono", "premio",
    "soporte", "ingreso", "actualizar", "login", "secure", "verify", "app",
    "online", "cliente", "banca", "movil", "reclamar", "gratis", "oficial",
]

SUSPICIOUS_TLDS = {
    "xyz", "top", "click", "icu", "shop", "live", "online", "site", "buzz",
    "cfd", "sbs", "cyou", "rest", "monster", "vip", "work", "loan", "gq", "ml",
    "tk", "cf", "ga", "support", "fit", "bond", "life", "store", "link",
    "website", "space", "pw", "ws",
}

# Sufijos de dos partes para extraer el dominio registrable sin dependencias externas
MULTI_PART_SUFFIXES = {
    "com.bo", "gob.bo", "org.bo", "net.bo", "edu.bo", "mil.bo", "tv.bo", "int.bo",
    "co.uk", "org.uk", "com.br", "com.ar", "com.pe", "com.mx", "com.co", "com.ec",
    "com.cl", "com.py", "com.uy", "com.ve", "com.au", "co.jp", "co.in", "co.za",
    "com.tr", "com.cn",
}
