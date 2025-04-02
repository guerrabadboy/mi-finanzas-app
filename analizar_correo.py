import sqlite3
import re

def extraer_nombre(contenido):
    """Extrae el nombre del usuario"""
    nombre = re.search(r"Estimado \(a\) ([A-Z ]+)", contenido)
    return nombre.group(1).strip() if nombre else "Desconocido"

def extraer_tarjeta(contenido):
    """Extrae el tipo de tarjeta y los últimos 4 dígitos"""
    tarjeta = re.search(r"su\s+([\w\s]+),\s+terminada\s+en\s+(\d{4})", contenido)
    if tarjeta:
        return tarjeta.group(1).strip(), tarjeta.group(2).strip()
    return "Desconocido", "XXXX"

def extraer_monto_moneda(contenido):
    """Extrae el monto y la moneda del contenido del correo"""
    lineas = contenido.split("\n")
    lineas = [linea.strip() for linea in lineas if linea.strip()]
    
    indice_transaccion = None
    for i, linea in enumerate(lineas):
        if "Monto" in linea and "Moneda" in linea and "Fecha" in linea and "Comercio" in linea and "Estatus" in linea:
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
        if "Monto" in linea and "Moneda" in linea and "Fecha" in linea and "Comercio" in linea and "Estatus" in linea:
            if i + 1 < len(lineas):
                indice_transaccion = i + 1
            break

    fecha_transaccion = "Desconocida"
    if indice_transaccion is not None and indice_transaccion < len(lineas):
        datos = re.split(r"\s{2,}|\t", lineas[indice_transaccion])
        if len(datos) >= 3:
            fecha_transaccion = datos[2].strip()

    return fecha_transaccion

def extraer_comercio(contenido):
    """Extrae el comercio del contenido del correo"""
    lineas = contenido.split("\n")
    lineas = [linea.strip() for linea in lineas if linea.strip()]

    indice_transaccion = None
    for i, linea in enumerate(lineas):
        if "Monto" in linea and "Moneda" in linea and "Fecha" in linea and "Comercio" in linea and "Estatus" in linea:
            if i + 1 < len(lineas):
                indice_transaccion = i + 1
            break

    comercio = "Desconocido"
    if indice_transaccion is not None and indice_transaccion < len(lineas):
        datos = re.split(r"\s{2,}|\t", lineas[indice_transaccion])
        if len(datos) >= 4:
            comercio = datos[3].strip()

    return comercio

def extraer_datos_correo(contenido):
    """Extrae todos los datos clave del contenido del correo"""
    return {
        "nombre": extraer_nombre(contenido),
        "tarjeta": extraer_tarjeta(contenido)[0],
        "ultimos_digitos": extraer_tarjeta(contenido)[1],
        "monto": extraer_monto_moneda(contenido)[0],
        "moneda": extraer_monto_moneda(contenido)[1],
        "fecha_transaccion": extraer_fecha_transaccion(contenido),
        "comercio": extraer_comercio(contenido)
    }

# Conectar a la base de datos y analizar el último correo
def analizar_ultimo_correo():
    """Extrae y muestra la información clave del último correo en la base de datos"""
    conn = sqlite3.connect('correos.db')
    cursor = conn.cursor()

    cursor.execute("SELECT fecha, remitente, asunto, contenido FROM correos ORDER BY fecha DESC LIMIT 1")
    correo = cursor.fetchone()

    if not correo:
        print("❌ No hay correos en la base de datos.")
        return
    
    fecha_correo, remitente, asunto, contenido = correo

    print(f"📅 Fecha del Correo: {fecha_correo}")
    print(f"📩 Remitente: {remitente}")
    print(f"📝 Asunto: {asunto}")

    datos_extraidos = extraer_datos_correo(contenido)

    print("\n🔍 **Información Extraída:**")
    for clave, valor in datos_extraidos.items():
        print(f"{clave.capitalize()}: {valor}")

    conn.close()

# Ejecutar la extracción
analizar_ultimo_correo()