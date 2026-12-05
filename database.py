import os
import sqlite3
from datetime import datetime, timezone, timedelta

DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'amparo.db')

ARGENTINA_TZ = timezone(timedelta(hours=-3))


def ahora_argentina():
    """Devuelve la fecha y hora actual en zona horaria de Argentina (UTC-3)."""
    return datetime.now(timezone.utc).astimezone(ARGENTINA_TZ).strftime('%Y-%m-%d %H:%M:%S')


def get_db():
    conn = sqlite3.connect(DATABASE, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def formato_pesos(valor):
    """Monto en formato argentino con centavos: 1234.5 -> '1.234,50'.
    (Antes los mails redondeaban a pesos enteros y una comisión de $0,40
    aparecía como '$ 0' — prueba del 04/12/2026.)"""
    try:
        v = float(valor or 0)
    except (TypeError, ValueError):
        v = 0.0
    return f'{v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
