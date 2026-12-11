import os
import smtplib
import ssl
from datetime import date, datetime, timedelta
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from flask import (Blueprint, flash, redirect, render_template,
                   request, send_file, session, url_for)

from database import get_db, formato_pesos
from auth import _cfg_db

financiero_bp = Blueprint('financiero', __name__, url_prefix='/admin/financiero')


# ---------------------------------------------------------------------------
# Guards y contexto
# ---------------------------------------------------------------------------

@financiero_bp.before_request
def verificar_financiero():
    if 'usuario_id' not in session:
        return redirect(url_for('auth.login'))
    if session.get('tipo') != 'admin_financiero':
        flash('No tenés permisos para acceder a esta sección.', 'error')
        return redirect(url_for('admin.dashboard'))
    db = get_db()
    u  = db.execute('SELECT estado FROM usuarios WHERE id=?',
                    (session['usuario_id'],)).fetchone()
    if u and u['estado'] != 'ACTIVA':
        return redirect(url_for('auth.login'))


def _fctx():
    db  = get_db()
    hoy = date.today().isoformat()
    return {
        'nombre':               session.get('nombre', ''),
        'apellido':             session.get('apellido', ''),
        'tipo_usuario':         'admin_financiero',
        'contactos_nuevos':     db.execute(
            """SELECT COUNT(*) AS c FROM contactos c
               JOIN usuarios u ON c.usuario_id = u.id
               WHERE c.estado='NUEVO'"""
        ).fetchone()['c'],
        'usuarios_bloqueados':  db.execute(
            "SELECT COUNT(*) AS c FROM usuarios WHERE estado='BLOQUEADA'"
        ).fetchone()['c'],
        'conflictos_activos':   db.execute(
            "SELECT COUNT(*) AS c FROM servicios WHERE conflicto=1 AND estado='ACTIVO'"
        ).fetchone()['c'],
        'servicios_activos_hoy': db.execute(
            "SELECT COUNT(*) AS c FROM servicios "
            "WHERE estado IN ('ACEPTADO','ACTIVO') AND fecha_servicio=?", (hoy,)
        ).fetchone()['c'],
    }


# ---------------------------------------------------------------------------
# Helpers compartidos (importables desde otros módulos)
# ---------------------------------------------------------------------------

def comision_amparo(pago):
    """
    Lo que le queda a Amparo de un pago (application_fee / marketplace_fee).
    - Servicio: comision_solicitante (15%) + comision_prestador (7%).
    - Penalidad por cancelación: comision_monto (la parte de Amparo de la
      penalidad, cancelacion_amparo_pct; el resto es para el prestador).
    """
    if (pago['tipo_pago'] or 'servicio') == 'penalidad':
        return round(float(pago['comision_monto'] or 0), 2)
    return round(float(pago['comision_solicitante'] or 0)
                 + float(pago['comision_prestador'] or 0), 2)


def monto_a_cobrar(pago):
    """Lo que se le cobra al solicitante: monto_bruto + comision_solicitante
    (en una penalidad comision_solicitante es NULL: se cobra solo la penalidad)."""
    return round(float(pago['monto_bruto'] or 0) + float(pago['comision_solicitante'] or 0), 2)


def cobrar_con_split(db, pago, payment_fields, access_token_prestador):
    """
    Cobra usando el modelo Marketplace de MP: crea el pago con el access_token
    OAuth del prestador (obtenido al vincular su cuenta) + application_fee, de
    modo que el reparto ocurre en el mismo cobro — Amparo ya no necesita
    ejecutar ningún paso de transferencia posterior (ver disbursement_prestador,
    confirmado no viable por MP, ticket WCS-44983).

    application_fee = comision_solicitante (15%) + comision_prestador (7%).
    La comisión de procesamiento de MP la descuenta MP de la parte del
    prestador (quien cobra con su access_token). Lo que realmente le queda al
    prestador es net_received_amount: el llamador lo guarda en
    pagos.monto_neto para que mail y pantallas muestren el número real.

    payment_fields: dict con transaction_amount, token, payment_method_id,
    description, payer — igual a lo que arma _cobrar_tarjeta_automatico.

    Retorna (aprobado: bool, mp_payment_id: str, detalle: str, net_recibido: float|None)
    net_recibido es transaction_details.net_received_amount de la respuesta de
    MP — lo que realmente entra a la cuenta del prestador. Puede venir None si
    MP no lo informa en la respuesta; en ese caso el llamador debe conservar
    la estimación previa en vez de pisarla con un valor inválido.
    """
    import mercadopago

    # Decisión del dueño (27/11/2026): Amparo se lleva su 15% (solicitante) + su
    # 7% (prestador). La comisión de MP la descuenta MP de la parte del
    # prestador (reglas de MP para split 1:1). Ej.: servicio $10.000 → tarjeta
    # $11.500 → Amparo $2.200 → prestador $11.500 - $2.200 - comisión MP.
    application_fee = comision_amparo(pago)
    payment_data = dict(payment_fields)
    payment_data['application_fee'] = application_fee

    sdk    = mercadopago.SDK(access_token_prestador)
    resp   = sdk.payment().create(payment_data)
    result = resp.get('response', {})
    status = result.get('status')
    mp_pid = str(result.get('id', ''))
    net_recibido = (result.get('transaction_details') or {}).get('net_received_amount')
    print(f'[COBRO_SPLIT] pago={pago["id"]} application_fee={application_fee} '
          f'net_received_amount={net_recibido} status={status} id={mp_pid} '
          f'detail={result.get("status_detail")} fee_details={result.get("fee_details")} resp={resp}')

    detalle = result.get('status_detail', status or 'error desconocido')
    return status == 'approved', mp_pid, detalle, net_recibido


def crear_preferencia_split(pago, titulo, base_url, access_token_prestador):
    """
    PLAN B de cobro (config cobro_modo = 'checkout_pro'): arma una preferencia
    de Checkout Pro creada con el access_token OAuth del PRESTADOR y con
    marketplace_fee = comisión de Amparo (15% solicitante + 7% prestador).
    El solicitante paga con su tarjeta en la pantalla de MP y MP reparte en el
    mismo cobro (documentado por MP para split 1:1 con Checkout Pro).

    Retorna (init_point: str|None, detalle: str).
    """
    import mercadopago

    # En una penalidad: total = penalidad, marketplace_fee = parte de Amparo
    # (bug del 11/12/2026: la penalidad salía con marketplace_fee 0).
    monto_total = monto_a_cobrar(pago)
    marketplace_fee = comision_amparo(pago)
    pid = pago['id']
    sid = pago['servicio_id']
    preference_data = {
        'items': [{
            'title': titulo,
            'quantity': 1,
            'unit_price': monto_total,
            'currency_id': 'ARS',
        }],
        'marketplace_fee': marketplace_fee,
        'back_urls': {
            'success': f'{base_url}/solicitante/pago/mp/ok?pago_id={pid}&sid={sid}',
            'failure': f'{base_url}/solicitante/pago/mp/fallo?pago_id={pid}&sid={sid}',
            'pending': f'{base_url}/solicitante/pago/mp/pendiente?pago_id={pid}&sid={sid}',
        },
        'auto_return': 'approved',
        # pago_id en la URL: el pago es de la cuenta del prestador, así que para
        # consultarlo hace falta saber de qué prestador es (ver webhook).
        'notification_url': f'{base_url}/solicitante/pago/mp/webhook?pago_id={pid}',
        'external_reference': str(pid),
    }
    try:
        sdk  = mercadopago.SDK(access_token_prestador)
        resp = sdk.preference().create(preference_data)
        pref = resp.get('response', {})
        print(f'[PREF_SPLIT] pago={pid} total={monto_total} marketplace_fee={marketplace_fee} '
              f'status={resp.get("status")} id={pref.get("id")} '
              f'error={pref.get("message") or pref.get("error")}')
        init_point = pref.get('init_point')
        if init_point:
            return init_point, 'ok'
        return None, str(pref.get('message') or pref.get('error') or 'sin init_point')[:200]
    except Exception as e:
        print(f'[PREF_SPLIT] Error pago={pid}: {e}')
        return None, str(e)[:200]


def disbursement_prestador(db, pago_id, access_token):
    """
    Transfiere el monto_neto al prestador vía MP Transfers API.
    Actualiza pagos.disbursement_* con el resultado.
    Retorna (ok: bool, detalle: str)
    """
    import requests
    from database import ahora_argentina

    pago = db.execute('SELECT * FROM pagos WHERE id=?', (pago_id,)).fetchone()
    if not pago:
        return False, f'Pago #{pago_id} no encontrado'

    pr = db.execute(
        'SELECT pr.metodo_cobro, pr.cbu, pr.alias_mp, pr.email_mp, '
        'u.nombre, u.apellido, pr.usuario_id '
        'FROM prestadores pr JOIN usuarios u ON u.id=pr.usuario_id '
        'WHERE pr.id=?',
        (pago['prestador_id'],)
    ).fetchone()
    if not pr:
        return False, 'Prestador no encontrado'

    monto = round(float(pago['monto_neto'] or 0), 2)
    if monto <= 0:
        return False, f'Monto neto inválido: {monto}'

    # Prioridad: email_mp > CBU (transferencia bancaria)
    metodo = pr['metodo_cobro'] or 'mercadopago'
    if metodo == 'transferencia' and pr['cbu']:
        receiver_type, receiver_value = 'cbu', pr['cbu']
    elif pr['email_mp']:
        receiver_type, receiver_value = 'email', pr['email_mp']
    elif pr['cbu']:
        receiver_type, receiver_value = 'cbu', pr['cbu']
    else:
        ahora = ahora_argentina()
        db.execute(
            "UPDATE pagos SET disbursement_estado='FALLIDO', disbursement_error=?, "
            "disbursement_fecha=? WHERE id=?",
            ('Prestador sin datos de cobro (sin email MP ni CBU)', ahora, pago_id)
        )
        return False, 'Prestador sin datos de cobro configurados'

    ahora = ahora_argentina()
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json',
        'X-Idempotency-Key': f'amparo-disbursement-{pago_id}',
    }
    payload = {
        'amount': monto,
        'currency_id': 'ARS',
        'receiver': {'type': receiver_type, 'value': receiver_value},
        'metadata': {
            'pago_id': str(pago_id),
            'servicio_id': str(pago['servicio_id']),
        },
    }

    try:
        resp = requests.post(
            'https://api.mercadopago.com/v1/transfers',
            json=payload,
            headers=headers,
            timeout=30
        )
        data = resp.json()
        print(f'[DISBURSEMENT] pago={pago_id} monto={monto} '
              f'{receiver_type}={receiver_value} HTTP={resp.status_code} resp={data}')

        transfer_id = data.get('id')
        if resp.status_code in (200, 201) and transfer_id:
            db.execute(
                "UPDATE pagos SET disbursement_id=?, disbursement_estado='COMPLETADO', "
                "disbursement_fecha=?, disbursement_error=NULL WHERE id=?",
                (str(transfer_id), ahora, pago_id)
            )
            registrar_movimiento(
                db, 'PAGO_PRESTADOR',
                f"Transferencia MP a {pr['nombre']} {pr['apellido']} — pago #{pago_id}",
                monto_salida=monto,
                referencia=str(transfer_id),
                pago_id=pago_id,
                usuario_id=pr['usuario_id']
            )
            return True, str(transfer_id)
        else:
            msg = (data.get('message') or data.get('error') or str(data))[:300]
            db.execute(
                "UPDATE pagos SET disbursement_estado='FALLIDO', disbursement_error=?, "
                "disbursement_fecha=? WHERE id=?",
                (msg, ahora, pago_id)
            )
            return False, msg
    except Exception as e:
        msg = str(e)[:300]
        db.execute(
            "UPDATE pagos SET disbursement_estado='FALLIDO', disbursement_error=?, "
            "disbursement_fecha=? WHERE id=?",
            (msg, ahora, pago_id)
        )
        return False, msg


def registrar_movimiento(db, tipo, descripcion, monto_entrada=0, monto_salida=0,
                         referencia=None, pago_id=None, usuario_id=None):
    """Inserta un movimiento con saldo acumulado running. No hace commit."""
    ultimo = db.execute(
        'SELECT saldo_acumulado FROM movimientos_financieros ORDER BY fecha DESC, id DESC LIMIT 1'
    ).fetchone()
    saldo_ant  = ultimo['saldo_acumulado'] if ultimo else 0
    nuevo_saldo = saldo_ant + (monto_entrada or 0) - (monto_salida or 0)
    print(f'[MOVIMIENTO] Registrando: {tipo} entrada=${monto_entrada or 0} salida={monto_salida or 0} saldo={nuevo_saldo}')
    db.execute(
        '''INSERT INTO movimientos_financieros
           (fecha, tipo, descripcion, monto_entrada, monto_salida,
            saldo_acumulado, referencia, pago_id, usuario_id)
           VALUES (datetime('now', '-3 hours'), ?, ?, ?, ?, ?, ?, ?, ?)''',
        (tipo, descripcion, monto_entrada or 0, monto_salida or 0,
         nuevo_saldo, referencia, pago_id, usuario_id)
    )


def _enviar_excel_email(destinatario, asunto, cuerpo_texto, ruta_archivo, nombre_archivo):
    smtp_host = _cfg_db('mail_servidor', '') or os.environ.get('SMTP_HOST', 'smtp.gmail.com')
    smtp_port = int(_cfg_db('mail_puerto', '') or os.environ.get('SMTP_PORT', '587'))
    smtp_user = _cfg_db('mail_usuario', '') or os.environ.get('SMTP_USER', '')
    smtp_pass = _cfg_db('mail_password', '') or os.environ.get('SMTP_PASS', '')

    if not smtp_user or not smtp_pass:
        print(f'[AMPARO] Cierre para {destinatario} — SMTP no configurado.')
        return False

    msg = MIMEMultipart()
    msg['Subject'] = asunto
    msg['From']    = smtp_user
    msg['To']      = destinatario
    msg.attach(MIMEText(cuerpo_texto, 'plain', 'utf-8'))

    try:
        with open(ruta_archivo, 'rb') as f:
            part = MIMEBase(
                'application',
                'vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header('Content-Disposition',
                        f'attachment; filename="{nombre_archivo}"')
        msg.attach(part)
    except Exception as e:
        print(f'[AMPARO] Error adjuntando Excel: {e}')
        return False

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(smtp_host, 465, context=context) as server:
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, destinatario, msg.as_string())
        return True
    except Exception as e:
        print(f'[AMPARO] Error enviando cierre: {e}')
        return False


def generar_cierre_diario(fecha):
    """
    Genera el Excel de movimientos del día indicado y lo envía por email.
    Guarda el archivo en backups/financiero/. Retorna la ruta o None.
    """
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        print('[AMPARO] openpyxl no instalado — cierre diario no generado.')
        return None

    FORMATO_IMPORTE = '#,##0.00'

    db = get_db()

    movimientos = db.execute(
        'SELECT * FROM movimientos_financieros WHERE date(fecha) = ? ORDER BY fecha ASC',
        (fecha,)
    ).fetchall()

    saldo_ant_row = db.execute(
        '''SELECT COALESCE(
               (SELECT saldo_acumulado FROM movimientos_financieros
                WHERE date(fecha) < ? ORDER BY fecha DESC LIMIT 1),
           0) AS s''',
        (fecha,)
    ).fetchone()
    saldo_anterior = saldo_ant_row['s'] if saldo_ant_row else 0

    # ── Crear workbook ──────────────────────────────────────────────────────
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f'Movimientos {fecha}'

    # Fila 1: título
    ws.merge_cells('A1:F1')
    ws['A1'] = f'AMPARO — Movimientos del {fecha}'
    ws['A1'].font      = Font(bold=True, size=14, color='1A5276')
    ws['A1'].alignment = Alignment(horizontal='left')

    # Fila 3: saldo inicial
    ws.merge_cells('A3:F3')
    ws['A3'] = f'Saldo al inicio del día: $ {formato_pesos(saldo_anterior)}'
    ws['A3'].font      = Font(bold=True, size=11)
    ws['A3'].alignment = Alignment(horizontal='left')

    # Fila 5: encabezados de columna (sin Referencia)
    encabezados = ['Hora', 'Tipo', 'Descripción', 'Entrada $', 'Salida $', 'Saldo $']
    for col, enc in enumerate(encabezados, 1):
        cell = ws.cell(row=5, column=col, value=enc)
        cell.font      = Font(bold=True, color='FFFFFF')
        cell.fill      = PatternFill(fill_type='solid', fgColor='1A5276')
        cell.alignment = Alignment(horizontal='center')

    colores = {
        'COBRO':                  'D5F5E3',
        'PAGO_PRESTADOR':         'FDEBD0',
        'TRANSFERENCIA_PERSONAL': 'D6EAF8',
        'PENALIDAD':              'FADBD8',
    }

    total_entradas = 0
    total_salidas  = 0
    saldo_final    = saldo_anterior

    for fila, mov in enumerate(movimientos, 6):
        try:
            hora = datetime.fromisoformat(str(mov['fecha'])).strftime('%H:%M:%S')
        except Exception:
            hora = str(mov['fecha'])[-8:]
        color   = colores.get(mov['tipo'], 'FFFFFF')
        entrada = mov['monto_entrada'] or 0
        salida  = mov['monto_salida']  or 0
        saldo_final = mov['saldo_acumulado']
        datos = [hora, mov['tipo'], mov['descripcion'],
                 entrada if entrada else '',
                 salida  if salida  else '',
                 mov['saldo_acumulado']]
        for col, dato in enumerate(datos, 1):
            cell = ws.cell(row=fila, column=col, value=dato)
            cell.fill = PatternFill(fill_type='solid', fgColor=color)
            if col >= 4:
                cell.number_format = FORMATO_IMPORTE
        total_entradas += entrada
        total_salidas  += salida

    # Fila de totales
    fila_tot = len(movimientos) + 6
    ws.cell(row=fila_tot, column=1, value='TOTALES DEL DÍA').font = Font(bold=True)
    for col, valor in ((4, total_entradas), (5, total_salidas)):
        c = ws.cell(row=fila_tot, column=col, value=round(valor, 2))
        c.font = Font(bold=True)
        c.number_format = FORMATO_IMPORTE
    cell_sf = ws.cell(row=fila_tot, column=6,
                      value=f'{formato_pesos(saldo_final)} — Saldo Final')
    cell_sf.font = Font(bold=True, color='1A5276', size=12)
    cell_sf.fill = PatternFill(fill_type='solid', fgColor='D6EAF8')

    # Anchos de columna
    ws.column_dimensions['A'].width = 12
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 45
    ws.column_dimensions['D'].width = 14
    ws.column_dimensions['E'].width = 14
    ws.column_dimensions['F'].width = 22

    # ── Guardar ──────────────────────────────────────────────────────────────
    carpeta = os.path.join('backups', 'financiero')
    os.makedirs(carpeta, exist_ok=True)
    nombre = f'movimientos_{fecha}.xlsx'
    ruta   = os.path.join(carpeta, nombre)
    wb.save(ruta)

    # ── Enviar email ─────────────────────────────────────────────────────────
    email_dest = _cfg_db('admin_financiero_email', '')
    if email_dest:
        saldo_cierre = saldo_anterior + total_entradas - total_salidas
        asunto = f'AMPARO — Movimientos del {fecha}'
        cuerpo = (
            f'Resumen de movimientos financieros del {fecha}.\n\n'
            f'Total entradas:  $ {formato_pesos(total_entradas)}\n'
            f'Total salidas:   $ {formato_pesos(total_salidas)}\n'
            f'Saldo al cierre: $ {formato_pesos(saldo_cierre)}\n\n'
            'Se adjunta el detalle completo en Excel.\n\n'
            'El equipo de AMPARO'
        )
        _enviar_excel_email(email_dest, asunto, cuerpo, ruta, nombre)

    return ruta


def verificar_cierre_diario():
    """
    Genera cierres diarios faltantes (hasta ayer).
    Llamar tras el login del admin_financiero.
    """
    db         = get_db()
    hoy        = date.today()
    ayer       = hoy - timedelta(days=1)
    ultimo_str = _cfg_db('ultimo_cierre_diario', '')

    if not ultimo_str or ultimo_str < ayer.isoformat():
        if not ultimo_str:
            fecha_inicio = ayer
        else:
            fecha_inicio = date.fromisoformat(ultimo_str) + timedelta(days=1)

        fecha_actual = fecha_inicio
        while fecha_actual <= ayer:
            try:
                generar_cierre_diario(fecha_actual.isoformat())
            except Exception as e:
                print(f'[AMPARO] Error generando cierre {fecha_actual}: {e}')
            fecha_actual += timedelta(days=1)

        db.execute("UPDATE configuracion SET valor=? WHERE clave=?",
                   (ayer.isoformat(), 'ultimo_cierre_diario'))
        db.commit()


# ---------------------------------------------------------------------------
# Ruta: Movimientos
# ---------------------------------------------------------------------------

@financiero_bp.route('/movimientos')
def movimientos():
    db          = get_db()
    fecha_desde = request.args.get('desde', '')
    fecha_hasta = request.args.get('hasta', '')

    query  = 'SELECT * FROM movimientos_financieros WHERE 1=1'
    params = []
    if fecha_desde:
        query  += ' AND date(fecha) >= ?'
        params.append(fecha_desde)
    if fecha_hasta:
        query  += ' AND date(fecha) <= ?'
        params.append(fecha_hasta)
    query += ' ORDER BY fecha DESC'

    movs = db.execute(query, params).fetchall()

    return render_template(
        'admin/financiero/movimientos.html',
        seccion_activa='fin_movimientos',
        movs=movs,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        **_fctx()
    )


@financiero_bp.route('/movimientos/registrar', methods=['POST'])
def movimientos_registrar():
    monto_str   = request.form.get('monto', '').replace(',', '.').strip()
    descripcion = request.form.get('descripcion', '').strip()
    referencia  = request.form.get('referencia', '').strip() or None

    try:
        monto = float(monto_str)
        if monto <= 0:
            raise ValueError
    except (ValueError, TypeError):
        flash('El monto debe ser un número mayor a cero.', 'error')
        return redirect(url_for('financiero.movimientos'))

    if not descripcion:
        flash('La descripción es obligatoria.', 'error')
        return redirect(url_for('financiero.movimientos'))

    db = get_db()
    registrar_movimiento(
        db, 'TRANSFERENCIA_PERSONAL', descripcion,
        monto_salida=monto, referencia=referencia,
        usuario_id=session.get('usuario_id')
    )
    db.commit()
    flash(f'Transferencia de ${monto:,.2f} registrada correctamente.', 'success')
    return redirect(url_for('financiero.movimientos'))


# ---------------------------------------------------------------------------
# Ruta: Saldo y Acumulados
# ---------------------------------------------------------------------------

@financiero_bp.route('/saldo')
def saldo():
    db = get_db()

    ultimo = db.execute(
        'SELECT saldo_acumulado FROM movimientos_financieros ORDER BY id DESC LIMIT 1'
    ).fetchone()
    saldo_actual = ultimo['saldo_acumulado'] if ultimo else 0

    totales = db.execute(
        '''SELECT tipo,
                  SUM(monto_entrada) AS total_entrada,
                  SUM(monto_salida)  AS total_salida,
                  COUNT(*)           AS cantidad
           FROM movimientos_financieros
           GROUP BY tipo
           ORDER BY tipo'''
    ).fetchall()

    por_mes = db.execute(
        '''SELECT strftime('%Y-%m', fecha) AS mes,
                  SUM(monto_entrada) AS entradas,
                  SUM(monto_salida)  AS salidas
           FROM movimientos_financieros
           GROUP BY mes
           ORDER BY mes DESC
           LIMIT 12'''
    ).fetchall()

    return render_template(
        'admin/financiero/saldo.html',
        seccion_activa='fin_saldo',
        saldo_actual=saldo_actual,
        totales=totales,
        por_mes=por_mes,
        **_fctx()
    )


# ---------------------------------------------------------------------------
# Ruta: Historial de Cierres
# ---------------------------------------------------------------------------

@financiero_bp.route('/cierres')
def cierres():
    carpeta  = os.path.join('backups', 'financiero')
    archivos = []
    if os.path.isdir(carpeta):
        for f in sorted(os.listdir(carpeta), reverse=True):
            if f.startswith('movimientos_') and f.endswith('.xlsx'):
                ruta      = os.path.join(carpeta, f)
                fecha_str = f[len('movimientos_'):-len('.xlsx')]
                archivos.append({
                    'nombre':  f,
                    'fecha':   fecha_str,
                    'size_kb': round(os.path.getsize(ruta) / 1024, 1),
                })

    return render_template(
        'admin/financiero/cierres.html',
        seccion_activa='fin_cierres',
        archivos=archivos,
        **_fctx()
    )


@financiero_bp.route('/cierres/<fecha>/descargar')
def cierre_descargar(fecha):
    ruta = os.path.join('backups', 'financiero', f'movimientos_{fecha}.xlsx')
    if not os.path.isfile(ruta):
        flash('Archivo no encontrado.', 'error')
        return redirect(url_for('financiero.cierres'))
    return send_file(
        ruta,
        as_attachment=True,
        download_name=f'movimientos_{fecha}.xlsx',
        mimetype=(
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    )


@financiero_bp.route('/cierres/<fecha>/regenerar', methods=['POST'])
def cierre_regenerar(fecha):
    try:
        ruta = generar_cierre_diario(fecha)
        if ruta:
            flash(f'Cierre del {fecha} regenerado correctamente.', 'success')
        else:
            flash('No se pudo regenerar (openpyxl no instalado).', 'error')
    except Exception as e:
        flash(f'Error al regenerar: {e}', 'error')
    return redirect(url_for('financiero.cierres'))


# ---------------------------------------------------------------------------
# Ruta: Configuración Financiera
# ---------------------------------------------------------------------------

@financiero_bp.route('/configuracion', methods=['GET', 'POST'])
def configuracion():
    db = get_db()

    if request.method == 'POST':
        email_fin    = request.form.get('admin_financiero_email', '').strip()
        hora_cierre  = request.form.get('cierre_diario_hora', '00:00').strip()
        anios_str    = request.form.get('movimientos_backup_anios', '10').strip()
        try:
            dias_ret = int(float(anios_str)) * 365
        except ValueError:
            dias_ret = 3650

        for clave, valor in [
            ('admin_financiero_email',  email_fin),
            ('cierre_diario_hora',      hora_cierre),
            ('movimientos_backup_dias', str(dias_ret)),
        ]:
            db.execute('UPDATE configuracion SET valor=? WHERE clave=?', (valor, clave))
        db.commit()
        flash('Configuración financiera guardada.', 'success')
        return redirect(url_for('financiero.configuracion'))

    cfg = {r['clave']: r['valor'] for r in db.execute(
        "SELECT clave, valor FROM configuracion "
        "WHERE clave IN ('admin_financiero_email','cierre_diario_hora','movimientos_backup_dias')"
    ).fetchall()}
    anios_ret = round(int(cfg.get('movimientos_backup_dias', 3650)) / 365)

    return render_template(
        'admin/financiero/configuracion.html',
        seccion_activa='fin_configuracion',
        cfg=cfg,
        anios_ret=anios_ret,
        **_fctx()
    )
