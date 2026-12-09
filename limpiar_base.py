"""
Limpieza de la base antes de lanzar AMPARO (todo lo actual son datos de prueba).

Conserva:
  - la configuración (comisiones, mails, credenciales, zonas, categorías, etc.)
  - los usuarios administradores (admin, admin_financiero, ...)
  - los prestadores que se indiquen con --conservar-prestador (ej. Julia, para no
    perder su vinculación con MercadoPago), con su usuario y su disponibilidad

Borra:
  - todos los servicios, pagos, calificaciones, reclamos, contactos, notificaciones
    y movimientos financieros
  - todos los solicitantes y sus usuarios
  - los demás prestadores y sus usuarios

Uso (en la consola Bash de PythonAnywhere):
  python3 ~/amparo/limpiar_base.py --conservar-prestador 24            # solo muestra
  python3 ~/amparo/limpiar_base.py --conservar-prestador 24 --ejecutar # borra

Antes de borrar hace una copia: amparo.db.antes-de-limpiar-AAAAMMDD-HHMMSS
Los números de servicio y pago NO vuelven a empezar de 1 (siguen desde el último),
para que un aviso viejo de MercadoPago nunca coincida con un pago nuevo.
"""
import argparse
import os
import shutil
import sqlite3
from datetime import datetime

TABLAS_TRANSACCIONALES = [
    'calificaciones', 'reclamos', 'pagos', 'movimientos_financieros',
    'notificaciones', 'contactos', 'servicios',
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'amparo.db'))
    ap.add_argument('--conservar-prestador', type=int, action='append', default=[],
                    help='id de la tabla prestadores a conservar (se puede repetir)')
    ap.add_argument('--ejecutar', action='store_true', help='sin esto, solo muestra lo que haría')
    args = ap.parse_args()

    c = sqlite3.connect(args.db)
    c.row_factory = sqlite3.Row
    tablas = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]

    def cols(t):
        return [r[1] for r in c.execute(f'PRAGMA table_info({t})')]

    # Qué se conserva
    admins = c.execute(
        "SELECT id, email, tipo_usuario FROM usuarios WHERE tipo_usuario LIKE 'admin%'"
    ).fetchall()
    prest = []
    for pid in args.conservar_prestador:
        r = c.execute(
            'SELECT p.id, p.usuario_id, u.nombre, u.apellido, u.email, '
            'p.mp_oauth_access_token IS NOT NULL AS mp_vinculado '
            'FROM prestadores p JOIN usuarios u ON u.id = p.usuario_id WHERE p.id=?', (pid,)
        ).fetchone()
        if not r:
            raise SystemExit(f'No existe el prestador con id {pid}. No se hizo nada.')
        prest.append(r)

    usuarios_ok = {a['id'] for a in admins} | {p['usuario_id'] for p in prest}
    prest_ok = {p['id'] for p in prest}

    print('SE CONSERVAN:')
    for a in admins:
        print(f'  usuario {a["id"]:>4}  {a["tipo_usuario"]:<17} {a["email"]}')
    for p in prest:
        print(f'  prestador {p["id"]} (usuario {p["usuario_id"]}) {p["nombre"]} {p["apellido"]} '
              f'{p["email"]}  MP vinculado: {"SÍ" if p["mp_vinculado"] else "NO"}')
    print('  + toda la configuración, zonas y categorías')
    print()

    # Qué se borra
    ops = []
    for t in TABLAS_TRANSACCIONALES:
        if t in tablas:
            ops.append((t, f'DELETE FROM {t}', ()))
    ph_u = ','.join('?' * len(usuarios_ok)) or 'NULL'
    ph_p = ','.join('?' * len(prest_ok)) or 'NULL'
    for t in tablas:
        if t in TABLAS_TRANSACCIONALES or t in ('usuarios', 'prestadores', 'solicitantes',
                                                'configuracion', 'zonas', 'categorias',
                                                'sqlite_sequence'):
            continue
        cc = cols(t)
        if 'solicitante_id' in cc:
            ops.append((t, f'DELETE FROM {t}', ()))
        elif 'prestador_id' in cc:
            ops.append((t, f'DELETE FROM {t} WHERE prestador_id NOT IN ({ph_p})', tuple(prest_ok)))
        elif 'usuario_id' in cc:
            ops.append((t, f'DELETE FROM {t} WHERE usuario_id NOT IN ({ph_u})', tuple(usuarios_ok)))
    if 'solicitantes' in tablas:
        ops.append(('solicitantes', 'DELETE FROM solicitantes', ()))
    ops.append(('prestadores', f'DELETE FROM prestadores WHERE id NOT IN ({ph_p})', tuple(prest_ok)))
    ops.append(('usuarios', f'DELETE FROM usuarios WHERE id NOT IN ({ph_u})', tuple(usuarios_ok)))

    print('SE BORRAN:')
    for t, sql, params in ops:
        n = c.execute(sql.replace('DELETE FROM', 'SELECT COUNT(*) FROM', 1), params).fetchone()[0]
        print(f'  {t:<26} {n:>5} filas')
    print()

    if not args.ejecutar:
        print('Esto fue solo una vista previa: NO se borró nada.')
        print('Para borrar, repetí el comando agregando --ejecutar')
        return

    copia = args.db + '.antes-de-limpiar-' + datetime.now().strftime('%Y%m%d-%H%M%S')
    c.close()
    shutil.copy2(args.db, copia)
    print(f'Copia de seguridad: {copia}')

    c = sqlite3.connect(args.db)
    try:
        c.execute('BEGIN')
        for t, sql, params in ops:
            c.execute(sql, params)
        c.commit()
    except Exception as e:
        c.rollback()
        raise SystemExit(f'ERROR, no se borró nada: {e}')
    print('LISTO: base limpia.')


if __name__ == '__main__':
    main()
