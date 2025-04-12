import os
import sqlite3
import datetime
import base64
import re
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

def conectar_gmail():
    """Autenticación con la API de Gmail"""
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    
    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
        creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())

    return build('gmail', 'v1', credentials=creds)

def inicializar_bd():
    """Crea la base de datos 'correos.db' y la tabla si no existen"""
    conn = sqlite3.connect('correos.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS correos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT,
            remitente TEXT,
            asunto TEXT,
            contenido TEXT UNIQUE
        )
    ''')
    conn.commit()
    conn.close()

def inicializar_bd_transacciones():
    """Crea la base de datos 'transacciones.db' y la tabla si no existen"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transacciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarjeta TEXT,
            ultimos_digitos TEXT,
            monto REAL,
            moneda TEXT,
            fecha_transaccion TEXT,
            comercio TEXT,
            UNIQUE(tarjeta, ultimos_digitos, monto, fecha_transaccion, comercio)
        )
    ''')
    conn.commit()
    conn.close()

def obtener_ultima_fecha():
    """Obtiene la última fecha de correo almacenada en la base de datos"""
    conn = sqlite3.connect('correos.db')
    cursor = conn.cursor()
    cursor.execute("SELECT fecha FROM correos ORDER BY fecha DESC LIMIT 1")
    ultima_fecha = cursor.fetchone()
    conn.close()

    if ultima_fecha:
        return ultima_fecha[0].split(" ")[0]  # Extrae solo la fecha YYYY-MM-DD
    else:
        return None  # Si no hay registros, devuelve None
    
def obtener_categoria(comercio):
    """Devuelve la categoría correspondiente a un comercio basado en las reglas de palabras clave"""
    conn = sqlite3.connect("transacciones.db")
    cursor = conn.cursor()
    cursor.execute("SELECT nombre_categoria, palabras_clave FROM categorias")
    categorias = cursor.fetchall()
    conn.close()

    comercio_lower = comercio.lower()
    for nombre_categoria, palabras_clave in categorias:
        if palabras_clave:  
            palabras = palabras_clave.split(",")  
            for palabra in palabras:
                if palabra.strip().lower() in comercio_lower:
                    return nombre_categoria  

    return ""  # Si no coincide con ninguna regla, se devuelve vacío para asignarla manualmente


def leer_correos():
    """Obtiene TODOS los correos de los últimos 90 días y evita duplicados"""
    print("🔄 Verificando nuevos correos...")
    service = conectar_gmail()

    #fecha_limite = (datetime.datetime.now() - datetime.timedelta(days=90)).strftime('%Y/%m/%d')

     # Obtener la última fecha registrada en la base de datos
    ultima_fecha = obtener_ultima_fecha()
    if ultima_fecha:
        fecha_limite = ultima_fecha  # Solo buscar desde la última fecha registrada
        print(f"📅 Última fecha registrada: {fecha_limite}")
    else:
        # Si no hay registros, buscar los últimos 365 días
        fecha_limite = (datetime.datetime.now() - datetime.timedelta(days=365)).strftime('%Y/%m/%d')
        print(f"⚠️ No hay correos previos en la base de datos. Descargando últimos 365 días.")

    conn = sqlite3.connect('correos.db')
    cursor = conn.cursor()

    query = f'from:notificaciones@popularenlinea.com after:{fecha_limite}'
    results = service.users().messages().list(userId='me', q=query).execute()

    messages = []
    while results:
        messages.extend(results.get('messages', []))
        results = service.users().messages().list(userId='me', q=query, pageToken=results.get('nextPageToken')).execute() if 'nextPageToken' in results else None

    if not messages:
        print('✅ No hay correos nuevos.')
        conn.close()
        return

    nuevos_correos = 0
    for message in messages:
        msg = service.users().messages().get(userId='me', id=message['id']).execute()

        fecha = datetime.datetime.fromtimestamp(int(msg['internalDate']) / 1000).strftime('%Y-%m-%d %H:%M:%S')
        remitente = next((h['value'] for h in msg['payload']['headers'] if h['name'] == 'From'), 'Desconocido')
        asunto = next((h['value'] for h in msg['payload']['headers'] if h['name'] == 'Subject'), 'Sin Asunto')
        contenido = ""

        if 'parts' in msg['payload']:
            for part in msg['payload']['parts']:
                if 'body' in part and 'data' in part['body']:
                    contenido = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='ignore')
                    break
        elif 'body' in msg['payload']:
            contenido = base64.urlsafe_b64decode(msg['payload']['body']['data']).decode('utf-8', errors='ignore')

        # Verificar si el correo ya existe en la base de datos antes de insertarlo
        cursor.execute("SELECT 1 FROM correos WHERE fecha = ? AND remitente = ? AND asunto = ? AND contenido = ?", 
                       (fecha, remitente, asunto, contenido))
        existe = cursor.fetchone()

        if not existe:
            cursor.execute("INSERT INTO correos (fecha, remitente, asunto, contenido) VALUES (?, ?, ?, ?)",
                           (fecha, remitente, asunto, contenido))
            nuevos_correos += 1

    conn.commit()
    conn.close()
    print(f"✅ {nuevos_correos} correos recientes guardados en la base de datos.")

def extraer_monto_moneda(contenido):
    """Extrae el monto y la moneda del contenido del correo"""
    lineas = contenido.split("\n")
    lineas = [linea.strip() for linea in lineas if linea.strip()]
    
    indice_transaccion = None
    for i, linea in enumerate(lineas):
        if "Monto" in linea and "Moneda" in linea and "Fecha" in linea and ("Comercio" in linea or "Cajero Automatico" in linea) and "Estatus" in linea:
            if i + 1 < len(lineas):
                indice_transaccion = i + 1
            break

    monto, moneda = "Desconocido", "Desconocido"
    if indice_transaccion is not None and indice_transaccion < len(lineas):
        datos = re.split(r"\s{2,}|\t", lineas[indice_transaccion])
        if len(datos) >= 2:
            monto, moneda = datos[:2]
            monto, moneda = monto.strip(), moneda.strip()

    return monto, moneda

def extraer_fecha_transaccion(contenido):
    """Extrae la fecha de la transacción"""
    lineas = contenido.split("\n")
    lineas = [linea.strip() for linea in lineas if linea.strip()]

    indice_transaccion = None
    for i, linea in enumerate(lineas):
        #if "Monto" in linea and "Moneda" in linea and "Fecha" in linea and "Comercio" in linea and "Estatus" in linea:
        if "Monto" in linea and "Moneda" in linea and "Fecha" in linea and ("Comercio" in linea or "Cajero Automatico" in linea) and "Estatus" in linea:
            if i + 1 < len(lineas):
                indice_transaccion = i + 1
            break

    fecha_transaccion = "Desconocida"
    if indice_transaccion is not None and indice_transaccion < len(lineas):
        datos = re.split(r"\s{2,}|\t", lineas[indice_transaccion])
        if len(datos) >= 3:
            fecha_transaccion = datos[2].strip()

    return fecha_transaccion

def extraer_comercio(contenido, asunto):
    """Extrae el comercio del contenido del correo y detecta retiros de cajero automático y Código Cash correctamente"""
    lineas = contenido.split("\n")
    lineas = [linea.strip() for linea in lineas if linea.strip()]

    # 🔹 Imprimir el asunto del correo
    #print(f"\n📩 [extraer_comercio] Asunto recibido: {asunto}")

    # Determinar si es un retiro normal o Código Cash
    es_cajero = "Notificación de Retiro" in asunto and "Código Cash" not in asunto
    es_codigo_cash = "Código Cash" in asunto

    # Buscar línea donde aparece el cajero o comercio
    indice_transaccion = None
    for i, linea in enumerate(lineas):
        if "Monto" in linea and "Fecha" in linea and "Estatus" in linea:
            if i + 1 < len(lineas):
                indice_transaccion = i + 1
            break

    comercio = "Desconocido"
    if indice_transaccion is not None and indice_transaccion < len(lineas):
        datos = re.split(r"\s{2,}|\t", lineas[indice_transaccion])
        #print(f"\n🔹 Datos extraídos de la línea de transacción: {datos}")

        if len(datos) >= 4:  # Ajustado para tomar correctamente el comercio
            comercio = datos[-1].strip()  # Toma el último valor, que suele ser el comercio o cajero

    # 🔹 Agregar print para verificar qué comercio está extrayendo
    #print(f"📢 Comercio detectado antes de evaluar retiro: {comercio}")

    # Si la transacción es un retiro en cajero, agregar "Cajero - " antes de la descripción
    if es_cajero:
        if not comercio.startswith("Cajero - "):
            comercio = f"Cajero - {comercio}"

    if es_codigo_cash:
        comercio = "Cajero - Código Cash"

    #print(f"✅ Comercio final guardado: {comercio}")

    return comercio

def extraer_datos(contenido, asunto):
    """Extrae la información de los correos de forma más robusta"""
    try:
        # 🔹 Identificar si el correo es de Código Cash
        es_codigo_cash = "Código Cash" in asunto
        es_transferencia = "Notificaciones Pagos al Instante transferencia enviada" in asunto

        tarjeta = re.search(r"su\s+([\w\s]+),\s+terminada\s+en\s+(\d{4})", contenido)
        tarjeta_tipo = tarjeta.group(1).strip() if tarjeta else "Desconocido"
        ultimos_digitos = tarjeta.group(2).strip() if tarjeta else "XXXX"

        # 🔹 Extraer Beneficiario, Monto y Fecha en caso de Transferencia
        if es_transferencia:
            lineas = contenido.split("\n")
            lineas = [linea.strip() for linea in lineas if linea.strip()]

            beneficiario = "Desconocido"
            monto = "Desconocido"
            fecha_transaccion = "Desconocida"
            moneda = "Peso dominicano"

            for i, linea in enumerate(lineas):
                if "Beneficiario:" in linea:
                    beneficiario = linea.split(":")[1].strip()
                elif "Monto:" in linea:
                    monto = linea.split(":")[1].strip()
                elif "Fecha:" in linea:
                    fecha_transaccion = linea.split(":")[1].strip()

            comercio = f"Transferencia - {beneficiario}"

            #print(f"✅ [Transferencia] Beneficiario: {beneficiario}, Monto: {monto}, Fecha: {fecha_transaccion}, Comercio: {comercio}")

            return "Tarjeta Visa Débito Clásica", "No Aplica", monto, moneda, fecha_transaccion, comercio

        # 🔹 Si es Código Cash, extraemos los valores en un orden diferente
        if es_codigo_cash:
            lineas = contenido.split("\n")
            lineas = [linea.strip() for linea in lineas if linea.strip()]

            for i, linea in enumerate(lineas):
                if "Monto" in linea and "Fecha" in linea and "Estatus" in linea:
                    if i + 1 < len(lineas):
                        datos = re.split(r"\s{2,}|\t", lineas[i + 1])  # Tomamos la siguiente línea
                        if len(datos) >= 3:
                            monto = datos[0].strip()  # Monto
                            fecha_transaccion = datos[1].strip()  # Fecha
                            moneda = "Peso dominicano"  # Código Cash siempre es en pesos dominicanos
                            comercio = "Cajero - Código Cash"
                            
                            #print(f"✅ [Código Cash] Monto: {monto}, Fecha: {fecha_transaccion}, Comercio: {comercio}")

                            return "Tarjeta Visa Débito Clásica", "No Aplica", monto, moneda, fecha_transaccion, comercio

        # 🔹 Si no es Código Cash, usar la lógica normal
        monto, moneda = extraer_monto_moneda(contenido)
        fecha = extraer_fecha_transaccion(contenido)
        comercio = extraer_comercio(contenido, asunto)

        return tarjeta_tipo, ultimos_digitos, monto, moneda, fecha, comercio

    except Exception as e:
        print(f"⚠️ Error al extraer datos: {str(e)}")
        return None

def procesar_correos():
    """Procesa solo los correos nuevos y guarda las transacciones en 'transacciones.db' en el formato correcto"""
    conn_correos = sqlite3.connect('correos.db')
    cursor_correos = conn_correos.cursor()
    cursor_correos.execute("SELECT fecha, asunto, contenido FROM correos ORDER BY fecha DESC")
    correos = cursor_correos.fetchall()
    conn_correos.close()

    if not correos:
        print("✅ No hay correos nuevos para procesar.")
        return

    conn_transacciones = sqlite3.connect('transacciones.db')
    cursor_transacciones = conn_transacciones.cursor()

    nuevos_registros = 0
    usuario_id = int(os.environ.get('USUARIO_ID', 1))  # Valor por defecto: 1
    
    for correo in correos:
        fecha, asunto, contenido = correo
        datos = extraer_datos(contenido, asunto)  # Ahora pasamos también el asunto

        if datos:
            tarjeta, ultimos_digitos, monto, moneda, fecha_transaccion, comercio = datos
            
            # 🔹 Detectar si el correo es una transferencia enviada
            #if "Notificaciones Pagos al Instante transferencia enviada" in asunto:
                #print("\n📩 [TRANSFERENCIA ENVIADA] Asunto detectado:", asunto)
                #print("📜 Contenido del correo:\n", contenido)
                #print("="*80)  # Separador para mejor visualización
            
            # 🔹 Si es un retiro Código Cash, establecer "No Aplica" en los campos faltantes
            if "Código Cash" in asunto:
                #print("🔍 Ajustando datos para Código Cash")
                tarjeta = "Tarjeta Visa Débito Clásica"
                ultimos_digitos = "No Aplica"
                moneda = "Peso dominicano"

            # 🔹 Imprimir los datos antes de la consulta de existencia (corregida la indentación)
            #print(f"🔎 Verificando si ya existe: {tarjeta}, {ultimos_digitos}, {monto}, {fecha_transaccion}, {comercio}")

            # Convertir la fecha de DD/MM/YYYY a YYYY-MM-DD para guardarla en la base de datos
            fecha_transaccion = convertir_fecha_yyyy_mm_dd(fecha_transaccion)

            # Obtener la categoría automáticamente según las reglas
            categoria = obtener_categoria(comercio)

            cursor_transacciones.execute(
                "SELECT 1 FROM transacciones WHERE tarjeta = ? AND ultimos_digitos = ? AND monto = ? AND fecha_transaccion = ? AND comercio = ?",
                (tarjeta, ultimos_digitos, monto, fecha_transaccion, comercio)
            )
            existe = cursor_transacciones.fetchone()

            if not existe:
                if fecha_transaccion != "2000-01-01":
                    #print(f"✅ Insertando en la base de datos: {tarjeta}, {ultimos_digitos}, {monto}, {moneda}, {fecha_transaccion}, {comercio}")
                    cursor_transacciones.execute(
                    "INSERT INTO transacciones (tarjeta, ultimos_digitos, monto, moneda, fecha_transaccion, comercio, categoria, usuario_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (tarjeta, ultimos_digitos, monto, moneda, fecha_transaccion, comercio, categoria, usuario_id)
                )
                nuevos_registros += 1

    conn_transacciones.commit()
    conn_transacciones.close()

    print(f"✅ {nuevos_registros} nuevas transacciones guardadas en la base de datos.")
    
def convertir_fecha_yyyy_mm_dd(fecha):
    """Convierte una fecha de DD/MM/YYYY a YYYY-MM-DD"""
    try:
        return datetime.datetime.strptime(fecha, "%d/%m/%Y").strftime("%Y-%m-%d")
    except ValueError:
        return "2000-01-01"  # Fecha por defecto en caso de error

def obtener_configuracion_correo():
    """Lee el proveedor y banco configurado en la base de datos"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT proveedor, banco FROM configuracion_correo LIMIT 1")
    resultado = cursor.fetchone()
    conn.close()
    if resultado:
        return resultado[0], resultado[1]
    return "gmail", "popular"  # Valores por defecto
    
# Ejecutar procesos
inicializar_bd()
inicializar_bd_transacciones()
proveedor_config, banco_config = obtener_configuracion_correo()
print(f"🔧 Configuración seleccionada: Correo = {proveedor_config}, Banco = {banco_config}")

if proveedor_config != "gmail":
    print("🚫 Este script solo está preparado para trabajar con cuentas Gmail.")
elif banco_config != "popular":
    print("🚫 Este script solo soporta el análisis de correos de Banco Popular por ahora.")
else:
    leer_correos()
    procesar_correos()