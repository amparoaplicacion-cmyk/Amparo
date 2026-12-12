# Para retomar el proyecto AMPARO (actualizado el 11/12/2026)

## ** 11/12/2026 (tarde): CAMBIOS ANTES DEL LANZAMIENTO **
- Kile: la consulta mostró que SÍ tiene MP vinculado (los 3 prestadores en 1). Cerrado.
- "Olvidé mi contraseña": enlace en los 3 logins y en "cuenta bloqueada". Manda un
  correo con enlace de 2 horas, de un solo uso (/restablecer_password/<token>).
  Cambiar la contraseña también desbloquea la cuenta. Columnas nuevas en usuarios:
  token_reset y token_reset_expira (las crea init_db al arrancar). Como es web (PWA),
  las apps de los celulares lo toman solas: no hay que reinstalarlas.
- SEGURIDAD (el repositorio de GitHub es PÚBLICO):
  - Se sacaron /init y /reset-admin de app.py: cualquiera podía poner la contraseña
    del dueño en un valor que estaba escrito en el código.
  - init_db ya no crea admin@amparo.com con clave fija ni la imprime en el log. Al
    arrancar, si un admin tiene una de las claves que estuvieron publicadas, se anula
    (entrar con "Olvidé mi contraseña").
  - La clave de sesiones ya no es fija: usa la variable SECRET_KEY o, si no está, una
    clave al azar guardada en ~/amparo/.secret_key (fuera de git). Al aplicarlo se
    cierran las sesiones abiertas una vez.
  - Se borró de pedido_windsurf_seed_datos.txt un token de MP de marzo. Sigue en el
    historial de git: si es el token actual, hay que regenerarlo en MP.
- Correos (spam): remitente "AMPARO <...>", Date, Message-ID, versión en texto además
  del HTML, Reply-To y el logo como imagen publicada (antes iba embebido "data:").
- Alta desde el panel admin (prestador o solicitante): ahora manda correo con la
  contraseña temporal y el enlace de ingreso.
- Perfil del prestador: aviso de que el certificado de antecedentes no se sube desde
  la app (se reenvía el correo del Registro); botón renombrado "Subir certificación
  (cursos, títulos)".
- Geocerca: 50 m aplicado en producción (11/12).
- Movimientos: se ve un solo movimiento (#7, penalidad) porque los anteriores se
  borraron con las limpiezas de datos de prueba; pagos y movimientos coinciden.
  Las pantallas ahora muestran centavos.
- Correos: las direcciones web son enlaces que se pueden tocar.
- Anulación de claves publicadas: ya corrió (marca claves_publicadas_anuladas=1).
- === AMPARO LISTO PARA OPERAR (11/12/2026) ===
- App vieja de MP 3466505023264581: no existe en la cuenta (solo está la 281380903524855). Cerrado.
- Limpieza (commit 2dea5f8): fuera del repo las fotos/DNI/certificados de prueba de
  marzo (44 MB) y scripts viejos. Los archivos que suben los usuarios quedan solo en el
  servidor (.gitignore). limpiar_base.py quedó solo en la compu local.
- Los datos de prueba en producción (Julia, Nahuel, Kile, servicios, pagos) se
  CONSERVAN para mostrar la app. Se borran cuando entren usuarios reales: antes,
  backup de amparo.db; conservar al dueño (usuario 4), los admins y la configuración.
  Ojo en las demos: los prestadores tienen MP vinculado real, un pago sería real.
- 12/12: Excel del cierre llegó con centavos. OK.
- 12/12: decisión del dueño sobre los plazos de MP: el plazo en que MP libera el dinero
  al prestador es tema de cada prestador con MP; el de la comisión de AMPARO se acepta
  como venga (igual que una venta común). Ticket WCS-58435: no se necesita nada más.
  SIN PENDIENTES.

## ** 04/12/2026: PRUEBA EN LO DE JULIA — VINCULACIÓN OK Y COBRO CON SPLIT OK **
- La vinculación OAuth de Julia FUNCIONÓ (un solo intento, desde SU celular). La causa
  del bloqueo de noviembre era la Redirect URL del panel de MP.
- PLAN A (tarjeta guardada + cobro automático) NO SIRVE con split: servicio #28, pago #26,
  19:11 → MP 400 "Customer not found" (code 2002). La tarjeta (customer 3376661530-...)
  está guardada en la cuenta de AMPARO y el pago se crea con el token de Julia. No es
  culpa de la tarjeta (el cambio crédito/débito/crédito no influyó).
- Se activó PLAN B (Admin → Configuración → Pagos → Checkout Pro) y QUEDÓ ACTIVO en
  producción. Se repitió el servicio completo: pago APROBADO con reparto. Circuito cerrado.
- PROBLEMA: en la pantalla de MP el dueño quedó logueado en SU cuenta MP y se pagó con
  dinero en cuenta, no con la Visa. Arreglo: en crear_preferencia_split
  (routes/financiero.py) agregar payment_methods.excluded_payment_types para dejar solo
  tarjetas (falta definir: ¿solo crédito o crédito + débito?). No está claro si MP deja
  excluir account_money en Checkout Pro: probar con un pago real chico.
- Arreglo de fondo a evaluar: volver a cobro automático sin pantalla de MP guardando
  cliente/tarjeta en la cuenta de CADA prestador (preguntado a MP en el ticket).
- La app NO muestra al solicitante ningún botón para pagar un servicio cuyo cobro
  automático falló (solo existe para penalidades). Hubo que usar el link directo
  /solicitante/contrataciones/<sid>/pagar. Agregar el botón.
- Limpiar: servicio #28 / pago #26 quedaron PENDIENTE (prueba fallida).
- Seguridad: (resuelto el 11/12/2026, ver arriba).
- Ticket MP WCS-58435: se respondió informando el éxito + consulta sobre tarjeta
  guardada en split. Primero se respondió el mail; después el dueño confirmó que quedó
  hecho en el ticket (04/12). Esperar respuesta a la consulta.

## Estado
- El código del modelo Marketplace (OAuth + application_fee) ya está hecho y en main.
- Bloqueo: al vincular la cuenta MP del prestador, MP muestra "La aplicación no está
  preparada para conectar con Mercado Pago" (App 281380903524855). Según MP (WCS-45763)
  falta que habiliten el flujo OAuth (allow_flow) del lado de ellos; no es autoservicio.
- Tickets anteriores: WCS-44983 y WCS-45763 (cerrados).
- 11/11/2026: se abrió un ticket nuevo por el asistente de MP Developers (producto
  Credentials). Número: WCS-58435 (producto: Online Payments - Checkout API).
- 12/11/2026 13:56 respondió MP (Sofía) en el ticket: allow_flow vacío y validación de
  permisos para vincular vendedores NO aprobada. No lo pueden activar desde ese canal;
  quedó ESCALADO. Pidieron NO repetir intentos con cuentas reales hasta que confirmen.
  No contestaron las 2 preguntas (cuenta personal vs negocio; fondos inmediatos).
- 19/11/2026 10:28 respondió MP de nuevo: la guía pública NO exige cuenta negocio para
  el dueño de la app; la autorización se corta antes de emitir el código y están
  confirmando la elegibilidad de la cuenta y el circuito de habilitación. Disponibilidad
  del dinero del prestador = plazo que el prestador tenga configurado en su cuenta MP;
  la comisión del marketplace se libera aparte. Requisito del vendedor: KYC 6.
- 20/11/2026: se le respondió a MP con los datos del intento del 11/11 y la consulta
  sobre "dinero disponible al instante" en split. Esperando respuesta.
- 27/11/2026: llegó un aviso automático de MP ("tu solicitud sigue abierta, respondé
  antes del 01/12 o se cierra"). Nuestro mensaje del 20/11 sí había salido. Se respondió
  el aviso el 27/11 pidiendo que no cierren el ticket y preguntando en qué estado está
  la revisión. Si vuelve a llegar un aviso así, contestarlo siempre antes de la fecha.
- 27/11/2026 (tarde): respondió MP. No identifican la causa; no confirman ningún
  "allow_flow"; no piden cuenta negocio; ofrecen formulario de evaluación comercial
  (https://www.mercadopago.com.ar/herramientas-para-vender/cobrar/contacto) — NO enviado.
- ** 27/11/2026: CAUSA PROBABLE ENCONTRADA **: en el panel de MP (Tus integraciones →
  Amparo-Platafoma → Configuración de la aplicación → Configuración avanzada) la
  Redirect URL era https://www.mercadopago.com, pero el código manda
  https://amparoaplicacion.pythonanywhere.com/prestador/mercadopago/callback. Deben
  coincidir exactamente. El dueño la CORRIGIÓ y guardó el 27/11. PKCE = No.
  La app figura con Producto integrado = Checkout Pro (no aparece "Marketplace").
- 30/11/2026: MP confirmó que la Redirect URL era un punto de configuración que había
  que corregir. Esperan el resultado de la vinculación. Para probar la vinculación NO
  hace falta cobrar. Si funciona: avisarles (sin mandar códigos/tokens/secretos). Si
  falla: mensaje visible + fecha y hora con zona horaria. NO cambiar otras
  configuraciones del panel ni repetir vinculaciones en serie (UN intento).
- Seguir el ticket desde el botón "Revisar solicitud" del mail (las respuestas no
  siempre llegan por mail). Si para el 24/11 no hay novedades, mandar un seguimiento.

## PRUEBA COMPLETA DEL 09/12/2026 (en curso)
- Corregido: el Excel del cierre diario y su correo ahora muestran centavos (commit 61d212c).
- 1. Alta de solicitante desde la app (Oscar Agüero, colosorodas5@gmail.com) → OK, llegó
  la bienvenida.
- 2. Alta de prestador desde la app + aprobación → los correos SALEN bien (log OK), pero
  se usó jorgeagueroar@gmail.com, que NO recibe nada: tiene el almacenamiento de Google
  lleno. No es problema de la app. Hay que borrar ese prestador y repetir el alta con
  otro correo, y verificar los correos de "Recibimos tu registro" y "Tu perfil fue aprobado".
- OJO: el alta desde el PANEL de admin (solicitante o prestador) NO manda ningún correo
  (la contraseña temporal solo se ve en pantalla). Decidir si se agrega.
- OJO: al arrancar, el servidor escribe en el log el usuario y la contraseña del admin por defecto.
  Cambiar esa contraseña y sacarla del log antes de lanzar.
- Tarde del 09/12: dos altas más de prestador (una aprobada, otra rechazada por documentación)
  → todos los correos llegaron bien. Se rechazó y se recargó el certificado de antecedentes:
  circuito OK.
- Corregido: el correo de rechazo de perfil mostraba "{link_app}" tal cual. Ahora se reemplaza,
  y enviar_email reemplaza cualquier {link_app} que haya quedado (commit b854f38).
- Aclarado: el certificado de ANTECEDENTES no se sube desde la app, a propósito. Reincidencia lo manda
  a amparo.aplicacion@gmail.com y el admin lo carga. El botón "Subir certificado" del perfil
  es de CERTIFICACIONES (cursos/títulos) y confunde. PROPUESTO, sin respuesta todavía: aviso claro
  bajo Antecedentes y cambiar el nombre del botón a "Subir certificación (cursos, títulos)".
- 11/12: cancelación SIN penalidad → OK. CON penalidad → la penalidad NUNCA se cobraba
  (se marcaba como cobrada sin llamar a MP) y el correo usaba el recibo de servicio.
  CORREGIDO (commit a752c86): se cobra por Checkout Pro con split (marketplace_fee = 30%
  de AMPARO), bloquea pedidos nuevos hasta pagarla y tiene correos propios.
  Falta: borrar el pago y el movimiento falsos de $170 (referencia AUTO-PENALIDAD) y
  averiguar por qué Kile (sin MP vinculado) pudo aceptar el servicio. Hay que repetir la
  prueba con un prestador vinculado (Julia).
- 11/12 (tarde): penalidad repetida con Julia → OK: cobro real de $0,33 (Julia $0,22, AMPARO $0,10).
  Se pagó con el débito Patagonia, pero el celular tenía abierta la cuenta MP de AMPARO, así que
  MP lo mostró como pago desde esa cuenta (para probar: ventana de incógnito). Correo con
  detalle de la penalidad (commit c6cf63f).
- Bloqueo de cuenta: el correo de bloqueo no traía el enlace (el texto guardado decía
  "fue desbloqueada"). Corregido (eeca9c6). Bloqueo, desbloqueo por correo y desbloqueo desde
  el panel → OK.
- Reseteo de contraseña desde el admin → OK (el enlace ahora va al ingreso según el tipo de usuario, a64f6cf).
- Mi cuenta, búsqueda, contacto, reclamos, notificaciones, reportes y movimientos → OK.
- === PLAN DE PRUEBAS COMPLETO (11/12/2026) ===
- Sin verificar: por qué Kile (sin MP vinculado) pudo aceptar un servicio. Revisar mp_client_id y
  quién está vinculado (consulta en el chat del 11/12).
- (Plan original) probar cancelación SIN penalidad y CON penalidad (y sus correos).
  Después: bloqueo de login, Mi cuenta del solicitante, búsqueda, admin (config/reportes/
  movimientos/cierres), contacto, reclamos y notificaciones.

## PRUEBA DEL 08/12/2026: PAGO CON OTRA CUENTA MP (amigo del dueño) → OK
- Cobros y pagos perfectos según el dueño.
- RESUELTO 09/12: los correos SÍ llegaron, estaban en SPAM. A tener en cuenta antes de
  lanzar: los usuarios reales pueden no verlos (avisarles que revisen spam, o mejorar la
  entrega de mails más adelante).
- (Original) no llegaron los correos del alta ni del cobro. Revisar el 09/12: a qué
  direcciones tenían que llegar (spam incluido) y el log del servidor:
  grep -h -E "\[CORREO\]|\[EMAIL\]|SMTP|Email '" /var/log/amparoaplicacion.pythonanywhere.com.server.log | tail -40

## PRUEBA DEL 05/12/2026: CIRCUITO COMPLETO OK (plan B, tarjeta de crédito)
- Servicio nuevo, todo desde el celular del dueño (Julia NO hizo falta: su vinculación
  quedó guardada). Plan B activo. Pago 28: VISA crédito ICBC 9667, total $22,80.
  Bruto 19,83; 15% = 2,97; 7% = 1,39 → Amparo $4,36 (movimiento COBRO 4,36);
  comisión MP ~0,93; Julia neto $17,51 (monto_neto 17,51, COMPLETADO_SPLIT).
  Mails con centavos OK. A la cuenta del dueño se ven $4,95 = 4,36 + 0,59 (pago 27).
- PROBLEMA ABIERTO: a Julia le figura "Total a recibir el 23/dic $17,51" (no al
  instante). Choca con la condición del dueño (cobro inmediato del prestador). Ayer
  (pago 27, pagado con dinero en cuenta) pudo disponer al instante. Pasos: que Julia
  revise su plazo de disponibilidad en su app MP; preguntar a MP en WCS-58435 (se le
  pasó al dueño el texto el 05/12, confirmando además que la vinculación funcionó).
- Decisión del dueño 05/12: el CIRCUITO DE PAGO SE DA POR COMPLETO. El plazo en que MP
  libera el dinero al prestador es tema de MP; si MP responde algo que se pueda mejorar
  desde Amparo, se hace, pero no bloquea.
- Plan acordado 06/12: la prueba completa de toda la app pasa al MIÉRCOLES 09/12, para
  hacerla completa y bien. NO limpiar la base antes de la prueba con la cuenta MP del
  amigo (se perdería la vinculación de Julia). Al limpiar, conservar a Julia o pedirle
  que vuelva a vincular desde su celular.
- Cierre diario por mail: el dueño decidió dejarlo como está (un mail por día faltante).
- Próxima prueba (~09/12): con un amigo que tiene MP, pagando con OTRA cuenta MP (no la
  del dueño) desde el celular del amigo, para ver el circuito y la confirmación de MP.
- Decisión del dueño 05/12: el solicitante tiene que poder pagar con lo que quiera
  (débito, crédito de cualquier banco, cuenta MP) → plan B (Checkout Pro) como forma
  normal de cobro.
- Mail al prestador dice "acreditado" aunque MP lo libere después: ajustar la plantilla
  mail_pago_liquidado_cuerpo cuando se sepa el plazo.

## Resultado de la prueba del 04/12/2026 (VINCULACIÓN OK — se destrabó MP)
- Julia vinculó su MP desde su celular: FUNCIONÓ (la causa era la Redirect URL).
- Pago 26 (servicio 28, plan A, tarjeta guardada): MP rechazó con 400 "Customer not
  found" (code 2002). CONFIRMADO: una tarjeta guardada en la cuenta de Amparo NO se
  puede cobrar con el token del prestador. Quedó PENDIENTE.
- Pago 27 (servicio 29, plan B / Checkout Pro con split): APROBADO. Datos de MP:
  total 3,07; application_fee (Amparo) 0,59; comisión MP 0,13; neto Julia 2,35.
  El reparto funcionó. Pagó la cuenta MP del dueño (jorgeagueroar = cuenta de Amparo),
  porque era la sesión abierta en su celular. money_release_date = 22/12 (a revisar:
  Julia pudo disponer del dinero en el momento).
- Bugs nuestros, ARREGLADOS 05/12 (commit 51126d3, falta subir a PythonAnywhere): el
  pago 27 se registró como no-split (REQUIERE_VINCULACION_MP y contabilidad con el
  total) porque el token de Amparo también veía el pago; ahora se detecta split por
  fee_details. Los mails redondeaban a pesos enteros (comisión 0,40 → "$ 0"); ahora
  muestran centavos.
- PENDIENTE DECISIÓN DEL DUEÑO: (a) guardar la tarjeta del solicitante en la cuenta
  de cada prestador (la 1ª vez con cada prestador carga la tarjeta completa; después
  solo CVV; cobro automático) o (b) plan B como forma normal (paga en pantalla de MP).

## Resultado de la prueba del 11/11/2026 (casa de Julia Balestre, prestadora)
- Todo se hizo desde el celular del dueño (único que tiene la app): app solicitante y
  app prestador (logueado como Julia en Amparo), y se inició sesión en la cuenta MP
  real de Julia, con ella presente. Repetir igual cuando MP habilite.
- Solicitante de prueba: colosorodas5. Tarjeta: VISA de CRÉDITO terminada en 9667
  (no es débito).
- Flujo completo hasta el cobro: pedido → aceptado → confirmar llegada (GPS) → cobro OK.
  - Pago 24 ($34,50): rechazado por CVV mal cargado (cc_rejected_bad_filled_security_code).
  - Pago 25 ($14,38): aprobado. Entró entero a la cuenta MP de Amparo.
- Julia NO tiene MP vinculado → se usó el modelo viejo (disbursement), que falla con
  HTTP 404: MP no tiene API para transferir de una cuenta a otra. Sus $11,62 se le
  transfirieron a mano desde la app MP.
- Intento de vinculación OAuth: 11/11/2026 11:54 (hora Argentina). Se eligió Argentina y
  salió "La aplicación no está preparada para conectar con Mercado Pago". Hay captura.
- Verificado en producción: mp_client_id = 281380903524855 y
  app_url = https://amparoaplicacion.pythonanywhere.com (correctos).

## OJO: dejado así en producción (volver atrás después de la próxima prueba)
- geofence_radio_metros = 20000 (lo normal es 50). Se subió porque Julia estaba a ~5,9 km
  de la dirección de colosorodas5. Para volver a 50, en el Bash de PythonAnywhere:
  python3 -c "import sqlite3;c=sqlite3.connect('amparo/amparo.db');c.execute(\"UPDATE configuracion SET valor='50' WHERE clave='geofence_radio_metros'\");c.commit()"
- La base que usa la app en PythonAnywhere es ~/amparo/amparo.db (hay otra suelta en
  ~/amparo.db que no se usa).

## Próximo paso (cuando vuelva Julia, ~lunes 30/11 o martes 1/12)
1. HECHO 30/11: PythonAnywhere actualizado a 723818f. Credenciales verificadas: el
   access token real está en ~/amparo/secrets.env (MP_ACCESS_TOKEN, APP_USR-, 72
   caracteres) y tiene prioridad sobre la base (en la base quedó '****xxxx' por un bug
   de la pantalla de admin, ya corregido). mp_client_id, mp_client_secret y app_url OK.
2. Plan decidido: instalar la app en el celular de JULIA (Android: Chrome →
   https://amparoaplicacion.pythonanywhere.com/prestador/login → ⋮ → "Instalar app";
   iPhone: Safari → Compartir → "Agregar a inicio"), que entre con su usuario de Amparo
   → Editar perfil → "Vincular con MercadoPago" con SU cuenta MP desde SU celular
   (así MP no pide validación facial). El servicio de prueba lo hace el dueño desde
   su celular.
   Si queda VERDE, la causa era la Redirect URL.
3. Que Julia tenga "dinero disponible al instante" en su cuenta MP.
4. Servicio de prueba completo y verificar: a Julia le llega lo suyo y a Amparo el
   15% + 7%. Mirar en el log [COBRO_SPLIT] el net_received_amount y fee_details.
5. Si el cobro con split falla por el token de la tarjeta (errores 140/150/2006/
   "card token"), activar el PLAN B: Admin → Configuración → Integración de Pagos →
   "Forma de cobro" → Plan B → Guardar. Repetir el servicio de prueba: al confirmar el
   fin, el solicitante paga con su tarjeta en la pantalla de MP (mismo reparto).

## Pendientes de código
- HECHO 27/11 (commit 548a724): en el cobro con split ya no se manda payer.id (customer
  de Amparo) y el card token se regenera si tiene >= 6 días (MP: vence a los 7 días y es
  de un solo uso). INCERTIDUMBRE: la documentación de MP se contradice sobre si una
  tarjeta guardada en la cuenta de Amparo sirve para cobrar con el token del
  prestador. Solo se sabe probándolo.
- HECHO 27/11: PLAN B listo y apagado (config cobro_modo = 'checkout_pro'; por defecto
  'tarjeta_guardada' = plan A). Al confirmar fin de servicio arma una preferencia de
  Checkout Pro con el token del prestador + marketplace_fee (15% + 7%). /pago/mp/ok y el
  webhook consultan el pago con el token del prestador y liquidan solo si está aprobado.
  La página "pagar" de un pago pendiente, si el prestador vinculó MP, ya no cobra a la
  cuenta de Amparo sola (usa plan A o B). Probado con MP simulado.
- HECHO 27/11 (commit 6e3ae63): comisión Amparo en split = 15% solicitante + 7%
  prestador (application_fee). La comisión de MP la paga el prestador. Ej.: servicio
  $10.000 → tarjeta $11.500 → Amparo $2.200 → prestador $8.610 (con MP 6%).
- HECHO 27/11 (commit 7f2ec02): el prestador no puede aceptar servicios sin MP
  vinculado; aviso en su panel.
- ARREGLADO EN CÓDIGO el 20/11 (subido a PythonAnywhere el 20/11): el 11/11 la app intentó
  el disbursement del pago 24 aunque el cobro fue RECHAZADO. Causa probable: el webhook
  de MP (/solicitante/pago/mp/webhook) y /pago/mp/ok liquidaban sin consultar el estado
  real del pago. Ahora ambos consultan a MP y solo liquidan si status == 'approved'
  (helper _mp_consultar_pago en routes/solicitante.py).
  Confirmar en producción: SELECT estado FROM pagos WHERE id=24 (si quedó LIQUIDADO,
  está mal marcado).
- El mail de contraseña temporal llegó vacío alguna vez. 20/11: la plantilla en
  producción está bien y el código también; no se pudo reproducir. Revisar en la
  prueba completa.
- ARREGLADO 20/11 (commit 132b64d): el total cobrado al solicitante se calculaba con
  comision_monto (incluye la del prestador). Afectaba movimiento COBRO, recibo por mail
  y liquidación del admin. Ahora usa monto_bruto + comision_solicitante.
- Agregar la opción "olvidé mi contraseña" (envío de un link por mail).

## Antes de lanzar (decidido 20/11)
- Cuando se cierre el circuito de pago: LIMPIAR todas las bases (todo lo actual son
  pruebas, nada es real) y hacer una prueba completa de punta a punta, porque los
  cambios de pagos pueden haber roto otras cosas.
- Volver geofence_radio_metros a 50.

## Condiciones del dueño
- El prestador tiene que recibir el dinero en el mismo momento, sin retención.
- El cobro y el pago al prestador tienen que ser 100% automáticos desde el sistema.
  NO es aceptable transferir a mano.
- Ningún trámite fiscal (monotributo / cuenta de negocio) hasta que funcione.
