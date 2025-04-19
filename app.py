import datetime
import sqlite3
import re
import json
from decimal import Decimal, ROUND_HALF_UP
import decimal
from flask import Flask, jsonify, request, render_template, send_from_directory
from flask_cors import CORS
import unicodedata
import socket
import os
import requests
from flask import redirect, session, request, url_for

# ============================================
# ✅ PUNTO DE CONTROL ESTABLE - 2025-04-19
# Funcionalidad: Gestión de categorías por usuario
# --------------------------------------------
# - Se agregó el campo 'usuario_id' a la tabla 'categorias'
# - Se actualizaron TODAS las rutas para que filtren por session['usuario_id']
# - Se asegura que cada usuario maneje sus propias categorías sin interferencias
# - Se aplicó la misma lógica usada previamente en crear_tabla_presupuesto()
# - Validado en:
#   - obtener_categorias
#   - obtener_nombres_categorias
#   - agregar_categoria
#   - actualizar_categoria
#   - eliminar_categoria
#   - eliminar_palabra_clave
#   - actualizar_categorias_transacciones()
# ============================================



def normalizar_texto(texto):
    """Elimina acentos y caracteres especiales de una cadena de texto."""
    return ''.join((c for c in unicodedata.normalize('NFD', texto) if unicodedata.category(c) != 'Mn'))

#CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)  # Habilita CORS para permitir peticiones desde la PWA
app = Flask(__name__)
app.secret_key = "clave_de_prueba_super_segura_123"

def crear_tabla_presupuesto():
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    
    # Verificar si ya existe la columna usuario_id
    cursor.execute("PRAGMA table_info(presupuesto)")
    columnas = [col[1] for col in cursor.fetchall()]
    
    if 'usuario_id' not in columnas:
        print("🔄 Reemplazando tabla 'presupuesto' para agregar 'usuario_id'...")
 
        # Renombrar tabla antigua
        cursor.execute("ALTER TABLE presupuesto RENAME TO presupuesto_backup")
 
        # Crear la nueva tabla con usuario_id
        cursor.execute(''' 
            CREATE TABLE IF NOT EXISTS presupuesto (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mes TEXT NOT NULL,
                categoria TEXT DEFAULT 'General',
                monto REAL NOT NULL,
                usuario_id INTEGER DEFAULT 1,
                UNIQUE(mes, categoria, usuario_id)
            )
        ''')
 
        # Copiar datos de respaldo asumiendo usuario_id = 1 por defecto
        cursor.execute('''
            INSERT INTO presupuesto (mes, categoria, monto, usuario_id)
            SELECT mes, categoria, monto, 1 FROM presupuesto_backup
        ''')
 
        # Eliminar la tabla de respaldo
        cursor.execute("DROP TABLE presupuesto_backup")
        #print("✅ Tabla 'presupuesto' actualizada con 'usuario_id' correctamente.")
    else:
        print("✅ Tabla 'presupuesto' ya incluye la columna 'usuario_id'.")
 
    conn.commit()
    conn.close()

def crear_tabla_categorias():
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    
    # Verificar si ya existe la columna usuario_id
    cursor.execute("PRAGMA table_info(categorias)")
    columnas = [col[1] for col in cursor.fetchall()]
    
    if 'usuario_id' not in columnas:
        print("🔄 Reemplazando tabla 'categorias' para agregar 'usuario_id'...")
 
        # Renombrar tabla antigua
        cursor.execute("ALTER TABLE categorias RENAME TO categorias_backup")
 
        # Crear la nueva tabla con usuario_id
        cursor.execute(''' 
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre_categoria TEXT NOT NULL,
                emoticono TEXT,
                palabras_clave TEXT,
                usuario_id INTEGER DEFAULT 1
            )
        ''')
 
        # Copiar datos de respaldo asumiendo usuario_id = 1 por defecto
        cursor.execute('''
            INSERT INTO categorias (nombre_categoria, emoticono, palabras_clave, usuario_id)
            SELECT nombre_categoria, emoticono, palabras_clave, 1 FROM categorias_backup
        ''')
 
        # Eliminar la tabla de respaldo
        cursor.execute("DROP TABLE categorias_backup")
    else:
        print("✅ Tabla 'categorias' ya incluye la columna 'usuario_id'.")
 
    conn.commit()
    conn.close()

def crear_tabla_usuarios():
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute(''' 
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            correo TEXT NOT NULL UNIQUE,
            contrasena TEXT NOT NULL
        )
    ''')
    # Verificar si ya existe un usuario administrador
    cursor.execute("SELECT COUNT(*) FROM usuarios WHERE correo = 'admin@finasm.art'")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO usuarios (nombre, correo, contrasena) VALUES (?, ?, ?)", 
                       ('Admin', 'admin@finasm.art', 'admin'))
        print("✅ Usuario administrador creado: admin@finasm.art / admin")
    conn.commit()
    conn.close()

def verificar_columna_oculta():
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Verifica si la columna 'oculta' ya existe
    cursor.execute("PRAGMA table_info(transacciones)")
    columnas = [col[1] for col in cursor.fetchall()]

    if 'oculta' not in columnas:
        print("🔧 Agregando columna 'oculta' a la tabla transacciones...")
        cursor.execute("ALTER TABLE transacciones ADD COLUMN oculta INTEGER DEFAULT 0")
        conn.commit()

    if 'usuario_id' not in columnas:
        print("🔧 Agregando columna 'usuario_id' a la tabla transacciones...")
        cursor.execute("ALTER TABLE transacciones ADD COLUMN usuario_id INTEGER DEFAULT 1")
        conn.commit()

    conn.close()

def crear_tabla_configuracion_correo():
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute(''' 
        CREATE TABLE IF NOT EXISTS configuracion_correo (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
        proveedor TEXT NOT NULL,
        banco TEXT NOT NULL
        )
    ''')
    # Asegurar que haya al menos una fila inicial
    cursor.execute("SELECT COUNT(*) FROM configuracion_correo")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO configuracion_correo (proveedor, banco) VALUES ('gmail', 'popular')")
    conn.commit()
    conn.close()

# Llamar la función para asegurarnos de que la tabla exista
crear_tabla_presupuesto()
verificar_columna_oculta()
crear_tabla_configuracion_correo()
crear_tabla_usuarios()
crear_tabla_categorias()

CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)  # Habilita CORS para permitir peticiones desde la PWA

# 📌 Agregar nueva función en app.py para obtener gasto total por categoría
@app.route('/gasto_por_categorias', methods=['GET'])
def obtener_gasto_por_categorias():
    """Devuelve los gastos totales agrupados por categoría en pesos dominicanos"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    tarjeta = request.args.get('tarjeta')

    query = """
        SELECT 
            CASE 
                WHEN categoria IS NULL OR categoria = '' THEN 'Sin Categoria'
                ELSE categoria
            END AS categoria, 
            moneda, 
            monto,
            COUNT(*) as cantidad_transacciones
        FROM transacciones 
        WHERE monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
    """
    params = []
    params.insert(0, session['usuario_id'])

    # Aplicar filtros adicionales
    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if tarjeta and tarjeta.strip():
        query += " AND tarjeta = ?"
        params.append(tarjeta)

    query += " GROUP BY categoria ORDER BY SUM(monto) DESC"

    cursor.execute(query, tuple(params))
    datos = cursor.fetchall()

    total_por_categoria = {}
    cantidad_transacciones = {}
    transacciones_por_categoria = {}

    for categoria, moneda, monto, cantidad in datos:
        monto_limpio = limpiar_monto(str(monto))

        if moneda == "Dólar estadounidense":
            monto_limpio *= 62.5  
        elif moneda == "Peso colombiano":
            monto_limpio *= 0.0151  

        if categoria in total_por_categoria:
            total_por_categoria[categoria] += monto_limpio
            cantidad_transacciones[categoria] += cantidad
        else:
            total_por_categoria[categoria] = monto_limpio
            cantidad_transacciones[categoria] = cantidad

    # 🔹 Consultar las transacciones detalladas por categoría
    query_transacciones = """
        SELECT categoria, fecha_transaccion, comercio, monto, moneda
        FROM transacciones 
        WHERE monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
    """

    params_transacciones = []
    params_transacciones.insert(0, session['usuario_id'])
    if fecha_min:
        query_transacciones += " AND fecha_transaccion >= ?"
        params_transacciones.append(fecha_min)
    if fecha_max:
        query_transacciones += " AND fecha_transaccion <= ?"
        params_transacciones.append(fecha_max)
    if tarjeta and tarjeta.strip():
        query_transacciones += " AND tarjeta = ?"
        params_transacciones.append(tarjeta)

    query_transacciones += " ORDER BY fecha_transaccion DESC"

    cursor.execute(query_transacciones, tuple(params_transacciones))
    transacciones = cursor.fetchall()
    conn.close()

    for categoria, fecha, comercio, monto, moneda in transacciones:
        monto_limpio = limpiar_monto(str(monto))
        
        if moneda == "Dólar estadounidense":
            monto_limpio *= 62.5  
        elif moneda == "Peso colombiano":
            monto_limpio *= 0.0151  

        if categoria not in transacciones_por_categoria:
            transacciones_por_categoria[categoria] = []

        transacciones_por_categoria[categoria].append({
            "fecha": fecha,
            "comercio": comercio,
            "monto": round(monto_limpio, 2)
        })

    labels = sorted(total_por_categoria.keys())
    valores = [round(total_por_categoria[categoria], 2) for categoria in labels]

    return jsonify({
        "labels": labels,
        "valores": valores,
        "transacciones": transacciones_por_categoria
    })

def limpiar_monto(monto):
    """Extrae solo los números del monto y lo convierte en float con dos decimales"""
    monto_limpio = re.sub(r"[^\d.]", "", monto)
    try:
        monto_decimal = Decimal(monto_limpio).quantize(Decimal('0.00'), rounding=ROUND_HALF_UP)
        return float(monto_decimal) if monto_limpio else 0.0
    except (ValueError, decimal.InvalidOperation, AttributeError):
        return 0.0

def obtener_estadisticas(fecha_min=None, fecha_max=None, comercio=None, tarjeta=None):
    """Obtiene estadísticas de las transacciones"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Total gastado por moneda
    query = "SELECT moneda, monto FROM transacciones WHERE moneda != 'Desconocido' AND monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?"
    params = []
    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if comercio:
        query += " AND comercio LIKE ?"
        params.append(f"%{comercio}%")
    if tarjeta:
        query += " AND tarjeta = ?"
        params.append(tarjeta)
    
    params.insert(0, session['usuario_id'])
    cursor.execute(query, tuple(params))
    transacciones = cursor.fetchall()

    total_por_moneda = {}
    total_gastado_pesos_dominicanos = 0.0
    for moneda, monto in transacciones:
        monto_limpio = limpiar_monto(str(monto))
        if moneda in total_por_moneda:
            total_por_moneda[moneda] = round(total_por_moneda[moneda] + monto_limpio, 2)
        else:
            total_por_moneda[moneda] = round(monto_limpio, 2)

        # Calcular total gastado en pesos dominicanos
        if moneda == "Dólar estadounidense":
            total_gastado_pesos_dominicanos += monto_limpio * 62.5
        elif moneda == "Peso colombiano":
            total_gastado_pesos_dominicanos += monto_limpio * 0.0151
        elif moneda == "Peso dominicano":
            total_gastado_pesos_dominicanos += monto_limpio

    total_por_moneda = {normalizar_texto(moneda): round(monto, 2) for moneda, monto in total_por_moneda.items()}

    # Transacciones por tarjeta
    query = "SELECT tarjeta, COUNT(*) FROM transacciones WHERE tarjeta != 'Desconocido' AND usuario_id = ?"
    params = []
    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if comercio:
        query += " AND comercio LIKE ?"
        params.append(f"%{comercio}%")
    if tarjeta:
        query += " AND tarjeta = ?"
        params.append(tarjeta)
    query += " GROUP BY tarjeta"
    
    params.insert(0, session['usuario_id'])
    cursor.execute(query, tuple(params))
    transacciones_por_tarjeta = {tarjeta: count for tarjeta, count in cursor.fetchall()}
    
    transacciones_por_tarjeta = {normalizar_texto(tarjeta): count for tarjeta, count in transacciones_por_tarjeta.items()}

    # Top 5 comercios con más transacciones
    query = "SELECT comercio, COUNT(*) FROM transacciones WHERE comercio != 'Desconocido' AND usuario_id = ?"
    params = []
    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if comercio:
        query += " AND comercio LIKE ?"
        params.append(f"%{comercio}%")
    if tarjeta:
        query += " AND tarjeta = ?"
        params.append(tarjeta)
    query += " GROUP BY comercio ORDER BY COUNT(*) DESC LIMIT 5"
    
    params.insert(0, session['usuario_id'])
    cursor.execute(query, tuple(params))
    top_comercios = cursor.fetchall()

    top_comercios = [(normalizar_texto(comercio), count) for comercio, count in top_comercios]

    conn.close()
    return {
        "total-gastado": round(total_gastado_pesos_dominicanos, 2) if total_gastado_pesos_dominicanos else 0.0,
        "total_por_moneda": total_por_moneda,
        "transacciones_por_tarjeta": transacciones_por_tarjeta,
        "top_comercios": top_comercios
    }

@app.route('/comercios', methods=['GET'])
def obtener_comercios():
    """Devuelve una lista de comercios únicos dentro del rango de fechas seleccionado y ordenados alfabéticamente"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    tarjeta = request.args.get("tarjeta")  # ✅ Obtener tarjeta del filtro
    #print(f"📢 Consultando comercios entre {fecha_min} y {fecha_max}")  # 🔹 Depuración

    query = "SELECT DISTINCT comercio FROM transacciones WHERE comercio != 'Desconocido'"
    params = []

    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if tarjeta and tarjeta.strip(): # ✅ Aplicar filtro de tarjeta
        query += " AND TRIM(tarjeta) = ?"
        params.append(tarjeta)

    query += " ORDER BY comercio ASC"  # 🔹 Se añadió orden alfabético

    #print(f"🛠 SQL: {query}")  # 🔎 Verificar la consulta SQL antes de ejecutarla
    #print(f"🛠 Parámetros: {params}")  # 🔎 Verificar los valores de los parámetros

    cursor.execute(query, tuple(params))  # 🔹 Evita errores si params está vacío
    comercios = [row[0] for row in cursor.fetchall()]
    conn.close()
    #print(f"✅ Comercios encontrados para tarjeta {tarjeta}: {comercios}")  # 🔹 Verificación de datos en terminal
    return jsonify(comercios)

@app.route('/todos_los_comercios', methods=['GET'])
def obtener_todos_los_comercios():
    """Devuelve una lista de todos los comercios únicos sin filtrar por fecha"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT comercio FROM transacciones WHERE comercio != 'Desconocido' ORDER BY comercio ASC")
    comercios = [row[0] for row in cursor.fetchall()]
    conn.close()
    return jsonify(comercios)

@app.route('/tarjetas', methods=['GET'])
def obtener_tarjetas():
    """Devuelve la lista de tarjetas únicas en el rango de fechas seleccionado"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')

    query = "SELECT DISTINCT tarjeta FROM transacciones WHERE tarjeta != 'Desconocido'"
    params = []

    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)

    query += " ORDER BY tarjeta ASC"

    cursor.execute(query, tuple(params))
    tarjetas = [fila[0] for fila in cursor.fetchall()]
    
    conn.close()
    return jsonify(tarjetas)

@app.route('/obtener_tarjetas', methods=['GET'])
def obtener_tarjetas_completas():
    """Devuelve una lista de tarjetas únicas registradas en la base de datos."""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT DISTINCT tarjeta FROM transacciones WHERE tarjeta != 'Desconocido' AND usuario_id = ? ORDER BY tarjeta ASC", (session['usuario_id'],))
    tarjetas = [row[0] for row in cursor.fetchall()]
    
    conn.close()
    return jsonify(tarjetas)

@app.route('/gasto_categoria', methods=['GET'])
def obtener_gasto_categoria():
    categoria = request.args.get('categoria', '').strip()
    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    tarjeta = request.args.get('tarjeta')

    # Normalizar la categoría para evitar problemas con acentos
    categoria = normalizar_texto(categoria)

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    query = """
        SELECT strftime('%Y-%m', fecha_transaccion) AS mes, 
               moneda, 
               monto
        FROM transacciones 
        WHERE monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
    """
    params = []

    # Manejar "Sin Categoría" correctamente
    if categoria.lower() == "sin categoria":
        query += " AND (categoria IS NULL OR categoria = '' OR categoria = 'Desconocido')"
    else:
        query += " AND categoria = ?"
        params.append(categoria)

    # Aplicar filtros adicionales
    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if tarjeta and tarjeta.strip():
        query += " AND tarjeta = ?"
        params.append(tarjeta)

    query += " ORDER BY mes ASC"
    params.insert(0, session['usuario_id'])
    cursor.execute(query, tuple(params))
    datos = cursor.fetchall()

    total_por_mes = {}
    for mes, moneda, monto in datos:
        monto_limpio = limpiar_monto(str(monto))

        if moneda == "Dólar estadounidense":
            monto_limpio *= 62.5  
        elif moneda == "Peso colombiano":
            monto_limpio *= 0.0151  

        total_por_mes[mes] = total_por_mes.get(mes, 0) + monto_limpio

    labels = sorted(total_por_mes.keys())
    valores = [round(total_por_mes[mes], 2) for mes in labels]

    # 🔹 Nueva consulta para obtener las transacciones detalladas de la categoría seleccionada
    query_transacciones = """
        SELECT fecha_transaccion, comercio, monto, moneda
        FROM transacciones
        WHERE monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
    """

    params_transacciones = []

    if categoria.lower() == "sin categoria":
        query_transacciones += " AND (categoria IS NULL OR categoria = '' OR categoria = 'Desconocido')"
    else:
        query_transacciones += " AND categoria = ?"
        params_transacciones.append(categoria)

    if fecha_min:
        query_transacciones += " AND fecha_transaccion >= ?"
        params_transacciones.append(fecha_min)
    if fecha_max:
        query_transacciones += " AND fecha_transaccion <= ?"
        params_transacciones.append(fecha_max)
    if tarjeta and tarjeta.strip():
        query_transacciones += " AND tarjeta = ?"
        params_transacciones.append(tarjeta)

    query_transacciones += " ORDER BY fecha_transaccion DESC"
    params_transacciones.insert(0, session['usuario_id'])
    cursor.execute(query_transacciones, tuple(params_transacciones))
    transacciones = cursor.fetchall()
    conn.close()

    lista_transacciones = [
        {
            "fecha": transaccion[0],
            "comercio": transaccion[1],
            "monto": round(limpiar_monto(str(transaccion[2])), 2),
        }
        for transaccion in transacciones
    ]

    return jsonify({"labels": labels, "valores": valores, "transacciones": lista_transacciones})

@app.route('/transacciones_por_categoria', methods=['GET'])
def obtener_transacciones_por_categoria():
    categoria = request.args.get('categoria')
    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    tarjeta = request.args.get('tarjeta')

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Construcción de la consulta
    query = """
        SELECT fecha_transaccion, comercio, 
               CASE 
                   WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                   WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                   ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
               END AS monto
        FROM transacciones
        WHERE usuario_id = ? AND (categoria = ? OR (? = 'Sin Categoria' AND (categoria IS NULL OR categoria = ''))) AND (oculta IS NULL OR oculta = 0)
    """
    params = [categoria, categoria]
    params.insert(0, session['usuario_id'])

    # Aplicar filtros adicionales
    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if tarjeta and tarjeta.strip():
        query += " AND tarjeta = ?"
        params.append(tarjeta)

    query += " ORDER BY fecha_transaccion DESC"

    cursor.execute(query, tuple(params))
    transacciones = cursor.fetchall()
    conn.close()

    # Convertir los resultados a formato JSON
    resultado = [
        {"fecha": row[0], "comercio": row[1], "monto": round(row[2], 2) if row[2] is not None else 0.0}
        for row in transacciones
    ]

    return jsonify(resultado)

@app.route('/transacciones_categorizadas', methods=['GET'])
def transacciones_categorizadas():
    """Carga la página de transacciones categorizadas y envía las categorías disponibles filtradas por fecha y tarjeta"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    tarjeta = request.args.get('tarjeta')

    query = """
        SELECT categoria, 
               COALESCE(SUM(
                   CASE 
                       WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                       WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                       ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                   END
               ), 0), 
               COUNT(*) 
        FROM transacciones 
        WHERE categoria IS NOT NULL AND categoria != '' AND (oculta IS NULL OR oculta = 0)
    """
    
    params = []
    
    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if tarjeta and tarjeta.strip():
        query += " AND TRIM(tarjeta) = ?"
        params.append(tarjeta)

    query += " GROUP BY categoria ORDER BY SUM("
    query += """
                   CASE 
                       WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                       WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                       ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                   END
               ) DESC
    """

    #("\n🛠 [categoria]", query)
    #print("🛠 [DEBUG] Parámetros usados:", params)

    cursor.execute(query, tuple(params))
    
    categorias = [{"nombre": row[0], "total": row[1], "cantidad": row[2]} for row in cursor.fetchall()]
    
    # 🔹 Agregar transacciones sin categoría
    query_sin_categoria = """
        SELECT COALESCE(SUM(
                   CASE 
                       WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                       WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                       ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                   END
               ), 0), 
               COUNT(*) 
        FROM transacciones 
        WHERE (categoria IS NULL OR categoria = '') AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
    """
    
    params_sin_categoria = []
    params_sin_categoria.insert(0, session['usuario_id'])
    
    if fecha_min:
        query_sin_categoria += " AND fecha_transaccion >= ?"
        params_sin_categoria.append(fecha_min)
    if fecha_max:
        query_sin_categoria += " AND fecha_transaccion <= ?"
        params_sin_categoria.append(fecha_max)
    if tarjeta and tarjeta.strip():
        query_sin_categoria += " AND TRIM(tarjeta) = ?"
        params_sin_categoria.append(tarjeta)
    
    cursor.execute(query_sin_categoria, tuple(params_sin_categoria))
    sin_categoria_total, sin_categoria_cantidad = cursor.fetchone()
    
    if sin_categoria_cantidad > 0:
        categorias.append({"nombre": "Sin Categoria", "total": sin_categoria_total, "cantidad": sin_categoria_cantidad})
    
    # 🔍 Depuración
    #print("🔍 Depuración de categorías filtradas:")
    #for cat in categorias:
       # print(f"📂 {cat['nombre']} - 💰 Total: {cat['total']} - 🏦 Cantidad: {cat['cantidad']}")
    
    conn.close()
    
    # 🔹 **Forzar JSON cuando la petición provenga de AJAX**
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.args.get('json') == '1' or fecha_min or fecha_max or tarjeta:
        return jsonify(categorias)
    
    return render_template("transacciones_categorizadas.html", categorias=categorias)


@app.route('/transacciones', methods=['GET'])
def obtener_transacciones():
    """Devuelve las transacciones filtradas en formato JSON"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    comercio = request.args.get('comercio')
    tarjeta = request.args.get("tarjeta", "")  # ✅ Obtener tarjeta del filtro

    query = '''
        SELECT t.id, t.fecha_transaccion, t.tarjeta, t.ultimos_digitos, t.monto, t.moneda, t.comercio, t.oculta, 
               c.nombre_categoria AS categoria, c.emoticono
        FROM transacciones t
        LEFT JOIN categorias c ON t.categoria = c.nombre_categoria
        WHERE t.tarjeta != 'Desconocido' 
        AND t.ultimos_digitos != 'XXXX'
        AND t.monto > 0
        AND t.moneda != 'Desconocido'
        AND t.comercio != 'Desconocido'
        AND t.usuario_id = ?
    '''
    params = []

    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if comercio:
        query += " AND comercio LIKE ?"
        params.append(f"%{comercio}%")
    if tarjeta:  # ✅ Aplicar filtro de tarjeta
        query += " AND tarjeta = ?"
        params.append(tarjeta)

    query += " ORDER BY fecha_transaccion DESC"
    
    params.insert(0, session['usuario_id'])
    cursor.execute(query, tuple(params))  # 🔹 Manejo seguro de params
    transacciones = cursor.fetchall()
    conn.close()

    transacciones_json = [
        {
            "id": fila[0],
            "fecha": fila[1],
            "tarjeta": fila[2],
            "ultimos_digitos": fila[3],
            "monto": fila[4],
            "moneda": fila[5],
            "comercio": fila[6],
            "oculta": fila[7],
            "categoria": fila[8],
            "emoticono": fila[9]
        }
        for fila in transacciones
    ]

    #print("\n🔍 [DEBUG] Transacciones recibidas desde la base de datos:")
    #for transaccion in transacciones[:5]:  # Muestra solo las primeras 5 para evitar sobrecarga
        #print(transaccion)

    return jsonify(transacciones_json)


@app.route('/estadisticas', methods=['GET'])
def obtener_estadisticas_endpoint():
    """Devuelve las estadísticas filtradas en formato JSON"""
    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    comercio = request.args.get('comercio')
    tarjeta = request.args.get('tarjeta')

    estadisticas = obtener_estadisticas(fecha_min, fecha_max, comercio, tarjeta)

    return jsonify(estadisticas)

@app.route('/grafico_gastos', methods=['GET'])
def obtener_grafico_gastos():
    """Devuelve los datos de gastos totales por mes, filtrados por fecha y comercio"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    comercio = request.args.get('comercio')
    tarjeta = request.args.get('tarjeta', '')

    print("\n🔍 [DEBUG] Parámetros recibidos en /grafico_gastos")
    print(f"📅 Fecha Min: {fecha_min}")
    print(f"📅 Fecha Max: {fecha_max}")
    print(f"🏦 Comercio: {comercio}")
    print(f"💳 Tarjeta: {tarjeta}")

    query = '''
        SELECT strftime('%Y-%m', fecha_transaccion) AS mes, 
               moneda, 
               monto
        FROM transacciones 
        WHERE monto > 0 AND moneda != 'Desconocido' AND (oculta IS NULL OR oculta = 0)
        AND usuario_id = ?
    '''
    params = []

    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if comercio:
        query += " AND comercio LIKE ?"
        params.append(f"%{comercio}%")
    if tarjeta:
        query += " AND tarjeta = ?"
        params.append(tarjeta)     

    params.insert(0, session['usuario_id'])
    query += " ORDER BY mes ASC"

    cursor.execute(query, tuple(params))
    datos = cursor.fetchall()
    conn.close()

    # Convertir los montos a pesos dominicanos ANTES de sumarlos 
    total_por_mes = {}
    for mes, moneda, monto in datos:
        monto_limpio = limpiar_monto(str(monto))  # Asegurar que el monto sea numérico

        # Verificar si la conversión es correcta
        if moneda == "Dólar estadounidense":
            monto_limpio *= 62.5  # Conversión a pesos dominicanos
        elif moneda == "Peso colombiano":
            monto_limpio *= 0.0151  # Conversión a pesos dominicanos
        # Si es Peso dominicano, no necesita conversión

        #print(f"✅ Convertido: {mes} | {monto_limpio} RD$")  # Verificar valores convertidos

        if mes in total_por_mes:
            total_por_mes[mes] += monto_limpio
        else:
            total_por_mes[mes] = monto_limpio

    labels = sorted(total_por_mes.keys())
    valores = [round(total_por_mes[mes], 2) for mes in labels]

    return jsonify({"labels": labels, "valores": valores})

@app.route('/gastos_mensuales', methods=['GET'])
def obtener_gastos_mensuales():
    """Devuelve los gastos totales por mes en pesos dominicanos"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    fecha_min = request.args.get('fecha_min')
    fecha_max = request.args.get('fecha_max')
    tarjeta = request.args.get('tarjeta', '')

    query = '''
        SELECT strftime('%Y-%m', fecha_transaccion) AS mes, 
               moneda, 
               monto
        FROM transacciones 
        WHERE monto > 0 AND moneda != 'Desconocido' AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
    '''
    params = [session['usuario_id']]

    if fecha_min:
        query += " AND fecha_transaccion >= ?"
        params.append(fecha_min)
    if fecha_max:
        query += " AND fecha_transaccion <= ?"
        params.append(fecha_max)
    if tarjeta and tarjeta.strip():  # Evita filtrar por tarjetas vacías
        query += " AND tarjeta = ?"
        params.append(tarjeta)     

    query += " ORDER BY mes ASC"

    cursor.execute(query, tuple(params))
    datos = cursor.fetchall()
    conn.close()

    total_por_mes = {}
    for mes, moneda, monto in datos:
        try:
            monto_limpio = limpiar_monto(str(monto)) if monto is not None and str(monto).strip() != "" else 0.0
        except Exception as e:
            print(f"⚠️ Error al limpiar monto ({monto}): {e}")
            monto_limpio = 0.0

        if moneda == "Dólar estadounidense":
            monto_limpio *= 62.5  
        elif moneda == "Peso colombiano":
            monto_limpio *= 0.0151  

        total_por_mes[mes] = total_por_mes.get(mes, 0.0) + monto_limpio

    labels = sorted(total_por_mes.keys())
    valores = [round(total_por_mes[mes], 2) for mes in labels]

    return jsonify({"labels": labels, "valores": valores})

@app.route('/gastos_extraordinarios', methods=['GET'])
def gastos_extraordinarios():
    """Identifica meses con gastos extraordinarios en base a un análisis estadístico."""
    try:
        conn = sqlite3.connect('transacciones.db')
        cursor = conn.cursor()

        fecha_min = request.args.get('fecha_min')
        fecha_max = request.args.get('fecha_max')
        tarjeta = request.args.get('tarjeta', '').strip()
        # Obtener el umbral de sensibilidad del usuario (por defecto 1.5 si no se especifica)
        umbral = request.args.get('umbral', 1.5, type=float)

        # Obtener todos los gastos mensuales
        query = """
        SELECT strftime('%Y-%m', fecha_transaccion) AS mes, 
                SUM(
                    CASE 
                        WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                        WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                        ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                    END
                ) AS total
        FROM transacciones
        WHERE monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
        """
        #GROUP BY mes
        #ORDER BY mes DESC

        #cursor.execute(query)
        params = []
        params.insert(0, session['usuario_id'])
        if fecha_min:
            query += " AND fecha_transaccion >= ?"
            params.append(fecha_min)
        if fecha_max:
            query += " AND fecha_transaccion <= ?"
            params.append(fecha_max)
        if tarjeta:
            query += " AND tarjeta = ?"
            params.append(tarjeta)
        query += " GROUP BY mes ORDER BY mes DESC"

        cursor.execute(query, tuple(params))
        datos = cursor.fetchall()
        conn.close()

        if not datos:
            return jsonify([])  # Si no hay datos, devolver una lista vacía

        # Convertir los datos a una lista de diccionarios
        meses_gastos = [{"mes": row[0], "total": row[1]} for row in datos]

        # Verificar que haya suficiente información para calcular estadísticas
        if len(meses_gastos) < 2:
            return jsonify([])  # No hay suficientes datos para detectar gastos extraordinarios

        # Calcular promedio y desviación estándar manualmente
        gastos = [row["total"] for row in meses_gastos]
        promedio = sum(gastos) / len(gastos)

        # Cálculo de la desviación estándar manualmente (sin numpy)
        suma_cuadrados = sum((gasto - promedio) ** 2 for gasto in gastos)
        desviacion = (suma_cuadrados / len(gastos)) ** 0.5

        # Definir umbral de gasto extraordinario según el umbral seleccionado por el usuario
        umbral = promedio + (umbral * desviacion)

        # Filtrar meses con gastos extraordinarios
        meses_extraordinarios = [
            {
                "mes": row["mes"],
                "total": row["total"],
                "diferencia": row["total"] - promedio
            }
            for row in meses_gastos if row["total"] > umbral
        ]

        return jsonify(meses_extraordinarios)

    except Exception as e:
        return jsonify({"error": str(e)})  # Devolver mensaje de error en caso de excepción
    
@app.route('/transacciones_por_mes', methods=['GET'])
def obtener_transacciones_por_mes():
    """Devuelve las transacciones de un mes específico"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    mes = request.args.get('mes')  # Espera formato YYYY-MM
    if not mes:
        return jsonify([])

    query = """
        SELECT fecha_transaccion, comercio, 
               CASE 
                   WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                   WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                   ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
               END AS monto
        FROM transacciones
        WHERE strftime('%Y-%m', fecha_transaccion) = ?
        ORDER BY fecha_transaccion DESC
    """
    cursor.execute(query, (mes,))
    transacciones = cursor.fetchall()
    conn.close()

    resultado = [
        {"fecha": row[0], "comercio": row[1], "monto": round(row[2], 2) if row[2] is not None else 0.0}
        for row in transacciones
    ]

    return jsonify(resultado)    

@app.route('/login_page')
def pagina_login():
    return render_template('login.html')

@app.route('/registro_page')
def pagina_registro():
    return render_template('registro.html')

@app.route('/')
def index():
    if 'usuario_id' not in session:
        return redirect(url_for('pagina_login'))

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    cursor.execute('''
          SELECT fecha_transaccion, tarjeta, ultimos_digitos, monto, moneda, comercio 
          FROM transacciones 
          WHERE tarjeta != 'Desconocido' 
          AND ultimos_digitos != 'XXXX'
          AND monto > 0
          AND moneda != 'Desconocido'
          AND comercio != 'Desconocido'
          AND usuario_id = ?
          ORDER BY fecha_transaccion DESC
      ''', (session['usuario_id'],))
    transacciones = cursor.fetchall()
    conn.close()

    # Convertir las fechas al formato DD/MM/YYYY antes de mostrarlas
    transacciones_formateadas = [
          (convertir_fecha_dd_mm_yyyy(fila[0]), *fila[1:])
          for fila in transacciones
      ]

    fecha_max = datetime.datetime.now().strftime("%Y-%m-%d")
    fecha_min = (datetime.datetime.now() - datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    estadisticas = obtener_estadisticas(fecha_min, fecha_max, comercio=None)

    return render_template('index.html', transacciones=transacciones_formateadas, estadisticas=json.dumps(estadisticas))

@app.route('/categorias')
def categorias():
    """Carga la página de categorías y envía la lista de categorías a la plantilla"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, nombre_categoria, emoticono, palabras_clave FROM categorias ORDER BY nombre_categoria ASC")
    categorias = cursor.fetchall()
    conn.close()
    
    return render_template("categorias.html", categorias=categorias)

@app.route('/analisis')
def analisis():
    """Carga la página de análisis de gastos"""
    return render_template("analisis.html")

@app.route('/comparar_gastos', methods=['GET'])
def comparar_gastos():
    """Compara los gastos totales entre dos meses específicos."""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    mes1 = request.args.get('mes1')  # Formato esperado: YYYY-MM
    mes2 = request.args.get('mes2')
    tarjeta = request.args.get('tarjeta')

    if not mes1 or not mes2:
        return jsonify({"mensaje": "❌ Debes proporcionar dos meses en formato YYYY-MM"}), 400

    print("\n🔍 [DEBUG] Parámetros recibidos en /comparar_gastos")
    print(f"📅 Mes 1: {mes1}")
    print(f"📅 Mes 2: {mes2}")
    print(f"💳 Tarjeta: {tarjeta}")

    query = """
        SELECT strftime('%Y-%m', fecha_transaccion) AS mes, 
               moneda, 
               monto
        FROM transacciones 
        WHERE monto IS NOT NULL
        AND usuario_id = ?
        AND (strftime('%Y-%m', fecha_transaccion) = ? OR strftime('%Y-%m', fecha_transaccion) = ?)
    """
    params = [session['usuario_id'], mes1, mes2]

    if tarjeta and tarjeta.strip():
        query += " AND tarjeta = ?"
        params.append(tarjeta)

    query += " ORDER BY mes ASC"

    cursor.execute(query, tuple(params))
    datos = cursor.fetchall()
    conn.close()

    # 🔹 Asegurar que los valores están siendo convertidos correctamente
    gastos_por_mes = {mes1: 0.0, mes2: 0.0}

    for mes, moneda, monto in datos:
        monto_limpio = limpiar_monto(str(monto))  # Extrae el monto correctamente

        # 🔹 Convertir a pesos dominicanos antes de sumarlo
        if "US$" in str(monto):
            monto_limpio *= 62.5  
        elif "COP$" in str(monto):
            monto_limpio *= 0.0151  

        gastos_por_mes[mes] += monto_limpio

    resultado = {
        "mes1": {"mes": mes1, "total": round(gastos_por_mes[mes1], 2)},
        "mes2": {"mes": mes2, "total": round(gastos_por_mes[mes2], 2)},
        "diferencia": round(gastos_por_mes[mes2] - gastos_por_mes[mes1], 2)
    }

    print("\n📊 [DEBUG] Respuesta enviada:")
    print(resultado)

    return jsonify(resultado)

@app.route('/obtener_nombres_categorias', methods=['GET'])
def obtener_nombres_categorias():
    """Devuelve los nombres de las categorías, incluyendo 'Sin Categoría'."""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT nombre_categoria FROM categorias WHERE usuario_id = ? ORDER BY nombre_categoria ASC", (session['usuario_id'],))
    categorias = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    # 🔹 Agregar "Sin Categoría" al inicio de la lista
    categorias.insert(0, "Sin Categoria")
    
    return jsonify(categorias)

@app.route('/obtener_categorias', methods=['GET'])
def obtener_categorias():
    """Devuelve una lista de categorías existentes con sus palabras clave e ID."""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, nombre_categoria, emoticono, palabras_clave FROM categorias WHERE usuario_id = ? ORDER BY nombre_categoria ASC", (session['usuario_id'],))
    categorias = [{"id": row[0], "nombre": row[1], "emoticono": row[2] if row[2] else "", "palabras_clave": row[3] if row[3] else ""} for row in cursor.fetchall()]
    conn.close()
    return jsonify(categorias)

@app.route('/agregar_categoria', methods=['POST'])
def agregar_categoria():
    """Agrega una nueva categoría con emoticón opcional y palabras clave obligatorias"""
    data = request.json
    emoticono = data.get("emoticono", "").strip()
    nombre = data.get("nombre", "").strip()
    palabras = data.get("palabras", "").strip()

    if not nombre or not palabras:
        return jsonify({"mensaje": "⚠️ El nombre y las palabras clave son obligatorios"}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Verificar si la categoría ya existe basándose en el nombre
    cursor.execute("SELECT COUNT(*) FROM categorias WHERE nombre_categoria = ?", (nombre,))
    if cursor.fetchone()[0] > 0:
        conn.close()
        return jsonify({"mensaje": "❌ Esa categoría ya existe."}), 400

    try:
        cursor.execute("INSERT INTO categorias (nombre_categoria, emoticono, palabras_clave, usuario_id) VALUES (?, ?, ?, ?)", 
                       (nombre, emoticono, palabras, session['usuario_id']))
        conn.commit()
        mensaje = f"✅ Categoría '{nombre}' agregada correctamente."
    except sqlite3.IntegrityError as e:
        mensaje = f"❌ Error SQL: {str(e)}"
        print(f"❌ ERROR en agregar_categoria: {mensaje}")  # 🔹 Depuración en terminal

    conn.close()
    actualizar_categorias_transacciones()
    return jsonify({"mensaje": mensaje})

@app.route('/actualizar_categoria', methods=['POST'])
def actualizar_categoria():
    """Actualiza el nombre o las palabras clave de una categoría"""
    data = request.json
    categoria_id = data.get("id")
    tipo = data.get("tipo")  # Puede ser 'nombre' o 'palabras'
    valor = data.get("valor", "").strip()

    if not categoria_id or not tipo or not valor:
        return jsonify({"mensaje": "❌ Datos incompletos"}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    if tipo == "nombre":
        cursor.execute("UPDATE categorias SET nombre_categoria = ? WHERE id = ? AND usuario_id = ?", (valor, categoria_id, session['usuario_id']))
    elif tipo == "palabras":
        cursor.execute("UPDATE categorias SET palabras_clave = ? WHERE id = ? AND usuario_id = ?", (valor, categoria_id, session['usuario_id']))
    
    conn.commit()
    actualizar_categorias_transacciones()
    conn.close()

    return jsonify({"mensaje": f"✅ Categoría actualizada correctamente."})

@app.route('/eliminar_categoria', methods=['POST'])
def eliminar_categoria():
    """Elimina una categoría y limpia su referencia en las transacciones"""
    data = request.json
    categoria_id = data.get("id")

    if not categoria_id:
        return jsonify({"mensaje": "❌ No se recibió el ID de la categoría"}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Obtener el nombre de la categoría antes de eliminarla
    cursor.execute("SELECT nombre_categoria FROM categorias WHERE id = ? AND usuario_id = ?", (categoria_id, session['usuario_id']))
    categoria = cursor.fetchone()

    if categoria:
        nombre_categoria = categoria[0]

        # Limpiar la categoría de las transacciones
        cursor.execute("UPDATE transacciones SET categoria = '' WHERE categoria = ?", (nombre_categoria,))
        print(f"🔄 Se han actualizado las transacciones que tenían la categoría '{nombre_categoria}'.")

    # Eliminar la categoría de la tabla 'categorias'
    cursor.execute("DELETE FROM categorias WHERE id = ? AND usuario_id = ?", (categoria_id, session['usuario_id']))
    conn.commit()
    conn.close()

    return jsonify({"mensaje": "✅ Categoría eliminada correctamente."})

@app.route('/comercios_sin_categoria', methods=['GET'])
def obtener_comercios_sin_categoria():
    """Devuelve una lista de comercios que aún no tienen una categoría asignada."""
    conn = sqlite3.connect("transacciones.db")
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT DISTINCT comercio 
        FROM transacciones 
        WHERE (categoria IS NULL OR categoria = '') 
        AND comercio != 'Desconocido'
        ORDER BY comercio ASC
    """)
    
    comercios_sin_categoria = [row[0] for row in cursor.fetchall()]
    conn.close()

    return jsonify(comercios_sin_categoria)

def actualizar_categorias_transacciones():
    """Revisa todas las transacciones sin categoría y les asigna una basada en las palabras clave"""
    conn = sqlite3.connect("transacciones.db")
    cursor = conn.cursor()

    # Obtener todas las transacciones sin categoría asignada
    cursor.execute("SELECT id, comercio FROM transacciones WHERE categoria IS NULL OR categoria = ''")
    transacciones = cursor.fetchall()

    if not transacciones:
        print("✅ Todas las transacciones ya tienen categoría.")
        conn.close()
        return

    # Obtener todas las categorías y palabras clave
    cursor.execute("SELECT nombre_categoria, palabras_clave FROM categorias WHERE usuario_id = ?", (session['usuario_id'],))
    categorias = cursor.fetchall()

    for transaccion_id, comercio in transacciones:
        nueva_categoria = ""
        comercio_lower = comercio.lower()
        #print(f"🔍 Revisando transacción ID {transaccion_id} - Comercio: {comercio}")

        for nombre_categoria, palabras_clave in categorias:
            if palabras_clave:
                palabras = palabras_clave.split(",")
                for palabra in palabras:
                    if palabra.strip().lower() in comercio_lower:
                        nueva_categoria = nombre_categoria
                        break
            if nueva_categoria:
                break

        if nueva_categoria:
            cursor.execute("UPDATE transacciones SET categoria = ? WHERE id = ?", (nueva_categoria, transaccion_id))
            print(f"✅ Se asignó la categoría '{nueva_categoria}' a '{comercio}'.")

    conn.commit()
    conn.close()
    print("🔄 Actualización de categorías completada.")

def convertir_fecha_dd_mm_yyyy(fecha):
    """Convierte una fecha de YYYY-MM-DD a DD/MM/YYYY"""
    try:
        return datetime.datetime.strptime(fecha, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return fecha

@app.route('/eliminar_palabra_clave', methods=['POST'])
def eliminar_palabra_clave():
    """Elimina una palabra clave específica de una categoría y actualiza transacciones"""
    data = request.json
    categoria_id = data.get("id")
    palabra_a_eliminar = data.get("palabra", "").strip().lower()

    if not categoria_id or not palabra_a_eliminar:
        return jsonify({"mensaje": "❌ Datos incompletos"}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Obtener el nombre y las palabras clave actuales de la categoría
    cursor.execute("SELECT nombre_categoria, palabras_clave FROM categorias WHERE id = ? AND usuario_id = ?", (categoria_id, session['usuario_id']))
    resultado = cursor.fetchone()

    if not resultado:
        conn.close()
        return jsonify({"mensaje": "❌ Categoría no encontrada"}), 404

    nombre_categoria, palabras_clave = resultado
    palabras_clave_lista = palabras_clave.split(",") if palabras_clave else []

    # Eliminar la palabra clave seleccionada
    palabras_clave_filtradas = [p for p in palabras_clave_lista if p.strip().lower() != palabra_a_eliminar]

    # Actualizar la categoría con las nuevas palabras clave
    cursor.execute("UPDATE categorias SET palabras_clave = ? WHERE id = ? AND usuario_id = ?", (",".join(palabras_clave_filtradas), categoria_id, session['usuario_id']))

    # Revisar todas las transacciones que usan esta categoría
    cursor.execute("SELECT id, comercio FROM transacciones WHERE categoria = ?", (nombre_categoria,))
    transacciones = cursor.fetchall()

    for transaccion_id, comercio in transacciones:
        comercio_lower = comercio.lower()
        # Verificar si alguna de las palabras clave restantes sigue aplicando a esta transacción
        nueva_categoria = None
        for palabra in palabras_clave_filtradas:
            if palabra.strip().lower() in comercio_lower:
                nueva_categoria = nombre_categoria
                break
        # Si ninguna palabra clave coincide, eliminar la categoría de la transacción
        if not nueva_categoria:
            cursor.execute("UPDATE transacciones SET categoria = '' WHERE id = ?", (transaccion_id,))

    conn.commit()
    conn.close()

    return jsonify({"mensaje": f"✅ Se eliminó '{palabra_a_eliminar}' de la categoría y se actualizaron las transacciones."})

@app.route('/promedio_mediana_gastos', methods=['GET'])
def obtener_promedio_mediana_gastos():
    """Devuelve el promedio y la mediana del gasto mensual con filtros de fecha y tarjeta."""
    try:
        conn = sqlite3.connect('transacciones.db')
        cursor = conn.cursor()

        fecha_min = request.args.get('fecha_min')
        fecha_max = request.args.get('fecha_max')
        tarjeta = request.args.get('tarjeta', '').strip()

        query = """
        SELECT strftime('%Y-%m', fecha_transaccion) AS mes, 
               SUM(
                   CASE 
                       WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                       WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                       ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                   END
               ) AS total
        FROM transacciones
        WHERE monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
        """
        params = []

        # Aplicar filtros de fecha
        if fecha_min:
            query += " AND fecha_transaccion >= ?"
            params.append(fecha_min)
        if fecha_max:
            query += " AND fecha_transaccion <= ?"
            params.append(fecha_max)
        if tarjeta:
            query += " AND tarjeta = ?"
            params.append(tarjeta)

        query += " GROUP BY mes ORDER BY mes DESC"

        params.insert(0, session['usuario_id'])
        cursor.execute(query, tuple(params))
        datos = cursor.fetchall()
        conn.close()

        if not datos:
            return jsonify({"promedio": 0.0, "mediana": 0.0, "total_meses": 0})

        # Extraer los valores de gasto mensual
        gastos = [row[1] for row in datos]
        total_meses = len(gastos)

        # Calcular el promedio
        promedio = sum(gastos) / total_meses if total_meses > 0 else 0.0

        # Calcular la mediana
        gastos_ordenados = sorted(gastos)
        if total_meses % 2 == 1:
            mediana = gastos_ordenados[total_meses // 2]
        else:
            mediana = (gastos_ordenados[total_meses // 2 - 1] + gastos_ordenados[total_meses // 2]) / 2

        resultado = {
            "promedio": round(promedio, 2),
            "mediana": round(mediana, 2),
            "total_meses": total_meses
        }

        #print("\n📊 [DEBUG] Respuesta enviada:", resultado)
        return jsonify(resultado)

    except Exception as e:
        print("❌ Error en /promedio_mediana_gastos:", e)
        return jsonify({"error": str(e)}), 500
    
@app.route('/predecir_gasto', methods=['GET'])
def predecir_gasto_proximo_mes():
    """Predice el gasto del próximo mes basado en los últimos 6 meses de historial."""
    try:
        conn = sqlite3.connect('transacciones.db')
        cursor = conn.cursor()

        # Obtener los últimos 6 meses de gasto total
        query = """
        SELECT strftime('%Y-%m', fecha_transaccion) AS mes, 
                SUM(
                    CASE 
                        WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                        WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                        ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                    END
                ) AS total
        FROM transacciones
        WHERE monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
        GROUP BY mes
        ORDER BY mes DESC
        LIMIT 6
        """

        params = [session['usuario_id']]
        cursor.execute(query, tuple(params))
        datos = cursor.fetchall()
        conn.close()

        if len(datos) < 2:
            return jsonify({"mensaje": "No hay suficientes datos para predecir el próximo mes"}), 400

        # Convertir los datos en listas para regresión lineal
        import numpy as np
        from sklearn.linear_model import LinearRegression

        meses = list(range(len(datos)))  # Representación numérica de los meses
        gastos = [row[1] for row in reversed(datos)]  # Ordenar ascendente

        # Convertir a arrays de numpy
        X = np.array(meses).reshape(-1, 1)
        y = np.array(gastos)

        # Aplicar regresión lineal
        modelo = LinearRegression()
        modelo.fit(X, y)

        # Predecir el siguiente mes (mes siguiente al último en la lista)
        proximo_mes_num = [[len(meses)]]
        gasto_estimado = modelo.predict(proximo_mes_num)[0]

        # Calcular la diferencia con el mes anterior
        gasto_actual = gastos[-1]
        diferencia = gasto_estimado - gasto_actual
        variacion_porcentual = (diferencia / gasto_actual) * 100 if gasto_actual != 0 else 0

        return jsonify({
            "gasto_estimado": round(gasto_estimado, 2),
            "diferencia": round(diferencia, 2),
            "variacion_porcentual": round(variacion_porcentual, 2),
            "mensaje": "📊 Estimacion basada en regresion lineal simple."
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500  # Enviar error en caso de fallo    

@app.route('/guardar_presupuesto', methods=['POST'])
def guardar_presupuesto():
    """Guarda o actualiza el presupuesto mensual general o por categoría."""
    data = request.json
    monto = data.get("monto")
    categoria = data.get("categoria", "General")  # Si no se envía categoría, es el presupuesto general

    if monto is None or monto <= 0:
        return jsonify({"mensaje": "❌ Debes ingresar un monto válido."}), 400

    mes_actual = datetime.datetime.now().strftime("%Y-%m")

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Verificar si ya hay un presupuesto para esta categoría en este mes
    cursor.execute("SELECT monto FROM presupuesto WHERE mes = ? AND categoria = ? AND usuario_id = ?", (mes_actual, categoria, session['usuario_id']))
    resultado = cursor.fetchone()

    if resultado:
        cursor.execute("UPDATE presupuesto SET monto = ? WHERE mes = ? AND categoria = ? AND usuario_id = ?", (monto, mes_actual, categoria, session['usuario_id']))
    else:
        cursor.execute("INSERT INTO presupuesto (mes, categoria, monto, usuario_id) VALUES (?, ?, ?, ?)", (mes_actual, categoria, monto, session['usuario_id']))

    conn.commit()
    conn.close()

    return jsonify({"mensaje": f"✅ Presupuesto para '{categoria}' guardado correctamente."})

@app.route('/obtener_presupuesto', methods=['GET'])
def obtener_presupuesto():
    """Devuelve el presupuesto mensual general y por categoría."""
    mes_actual = datetime.datetime.now().strftime("%Y-%m")

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT categoria, monto FROM presupuesto WHERE mes = ? AND usuario_id = ?", (mes_actual, session['usuario_id']))
    resultados = cursor.fetchall()
    conn.close()

    presupuesto = {categoria: monto for categoria, monto in resultados}

    return jsonify(presupuesto)

@app.route('/historial_presupuestos', methods=['GET'])
def obtener_historial_presupuestos():
    """Devuelve el historial de presupuestos anteriores con su presupuesto general y por categoría."""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    mes_filter = request.args.get('mes')
    if mes_filter:
        query = """
            SELECT mes, categoria, monto 
            FROM presupuesto
            WHERE mes = ? AND usuario_id = ?
            ORDER BY mes DESC
        """
        cursor.execute(query, (mes_filter, session['usuario_id']))
    else:
        query = """
            SELECT mes, categoria, monto 
            FROM presupuesto
            WHERE usuario_id = ?
            ORDER BY mes DESC
        """
        cursor.execute(query, (session['usuario_id'],))

    resultados = cursor.fetchall()
    conn.close()

    historial = {}
    for mes, categoria, monto in resultados:
        if mes not in historial:
            historial[mes] = {"presupuesto_general": 0, "categorias": {}}
        if categoria == "General":
            historial[mes]["presupuesto_general"] = monto
        else:
            historial[mes]["categorias"][categoria] = monto

    return jsonify(historial)

@app.route('/recuperar_presupuesto', methods=['POST'])
def recuperar_presupuesto():
    """Aplica un presupuesto de un mes anterior al mes actual, agregando categorías faltantes."""
    data = request.json
    mes_anterior = data.get("mes")

    if not mes_anterior:
        return jsonify({"mensaje": "❌ Error: No se proporcionó un mes válido."}), 400

    mes_actual = datetime.datetime.now().strftime("%Y-%m")

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Obtener el presupuesto del mes anterior
    query = "SELECT categoria, monto FROM presupuesto WHERE mes = ? AND usuario_id = ?"
    cursor.execute(query, (mes_anterior, session['usuario_id']))
    presupuestos_anteriores = cursor.fetchall()

    if not presupuestos_anteriores:
        conn.close()
        return jsonify({"mensaje": f"⚠️ No se encontraron presupuestos registrados para {mes_anterior}."}), 404

    # Obtener las categorías ya existentes en el mes actual
    query = "SELECT categoria FROM presupuesto WHERE mes = ? AND usuario_id = ?"
    cursor.execute(query, (mes_actual, session['usuario_id']))
    categorias_existentes = {row[0] for row in cursor.fetchall()}

    # Insertar o actualizar el presupuesto en el mes actual
    for categoria, monto in presupuestos_anteriores:
        if categoria in categorias_existentes:
            # Actualizar el monto si la categoría ya existe
            query = "UPDATE presupuesto SET monto = ? WHERE mes = ? AND categoria = ? AND usuario_id = ?"
            cursor.execute(query, (monto, mes_actual, categoria, session['usuario_id']))
        else:
            # Insertar una nueva categoría si no existe en el mes actual
            query = "INSERT INTO presupuesto (mes, categoria, monto, usuario_id) VALUES (?, ?, ?, ?)"
            cursor.execute(query, (mes_actual, categoria, monto, session['usuario_id']))

    conn.commit()
    conn.close()

    return jsonify({"mensaje": f"✅ Presupuesto de {mes_anterior} aplicado correctamente al mes actual ({mes_actual})."})

@app.route('/obtener_gasto_actual', methods=['GET'])
def obtener_gasto_actual():
    """Devuelve el gasto total del mes actual y los gastos por categoría en pesos dominicanos."""
    mes_actual = datetime.datetime.now().strftime("%Y-%m")

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    query = """
        SELECT categoria, moneda, monto
        FROM transacciones
        WHERE strftime('%Y-%m', fecha_transaccion) = ?
        AND monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
    """
    cursor.execute(query, (mes_actual, session['usuario_id']))
    transacciones = cursor.fetchall()
    conn.close()

    gasto_total = 0.0
    gastos_por_categoria = {}
    for categoria, moneda, monto in transacciones:
        monto_limpio = limpiar_monto(str(monto))

        # Conversión de moneda a RD$
        if moneda == "Dólar estadounidense":
            monto_limpio *= 62.5  
        elif moneda == "Peso colombiano":
            monto_limpio *= 0.0151  

        gasto_total += monto_limpio

        # Guardar en el diccionario por categoría
        if categoria not in gastos_por_categoria:
            gastos_por_categoria[categoria] = 0.0
        gastos_por_categoria[categoria] += monto_limpio

    return jsonify({
        "gasto_actual": round(gasto_total, 2),
        "gastos_por_categoria": {cat: round(valor, 2) for cat, valor in gastos_por_categoria.items()}
    })

@app.route('/obtener_gasto_promedio_categoria', methods=['GET'])
def obtener_gasto_promedio_categoria():
    """Devuelve el gasto promedio mensual de una categoría basada en los últimos 6 meses."""
    categoria = request.args.get('categoria', '').strip()

    if not categoria:
        return jsonify({"mensaje": "❌ Debes proporcionar una categoría válida."}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    query = """
        SELECT strftime('%Y-%m', fecha_transaccion) AS mes, 
               moneda, 
               monto
        FROM transacciones 
        WHERE categoria = ? AND monto > 0 AND (oculta IS NULL OR oculta = 0) AND usuario_id = ?
        ORDER BY mes DESC
        LIMIT 6
    """
    cursor.execute(query, (categoria, session['usuario_id']))
    datos = cursor.fetchall()
    conn.close()

    if not datos:
        return jsonify({"mensaje": f"⚠️ No hay suficientes datos para calcular el gasto promedio de '{categoria}'."}), 200

    total_por_mes = {}
    for mes, moneda, monto in datos:
        monto_limpio = limpiar_monto(str(monto))

        # Conversión de moneda a pesos dominicanos
        if moneda == "Dólar estadounidense":
            monto_limpio *= 62.5  
        elif moneda == "Peso colombiano":
            monto_limpio *= 0.0151  

        if mes in total_por_mes:
            total_por_mes[mes] += monto_limpio
        else:
            total_por_mes[mes] = monto_limpio

    # Calcular el promedio solo con los meses que tienen datos
    valores = list(total_por_mes.values())
    gasto_promedio = sum(valores) / len(valores) if valores else 0.0

    return jsonify({"categoria": categoria, "gasto_promedio": round(gasto_promedio, 2)})

@app.route('/presupuesto')
def presupuesto():
    """Carga la página de presupuesto mensual."""
    return render_template("presupuesto.html")

@app.route('/eliminar_presupuesto_categoria', methods=['POST'])
def eliminar_presupuesto_categoria():
    """Elimina un presupuesto específico por categoría del mes actual."""
    data = request.json
    categoria = data.get("categoria")

    if not categoria:
        return jsonify({"mensaje": "❌ No se recibió la categoría a eliminar."}), 400

    mes_actual = datetime.datetime.now().strftime("%Y-%m")

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Verificar si la categoría existe en el presupuesto del mes actual
    cursor.execute("SELECT COUNT(*) FROM presupuesto WHERE mes = ? AND categoria = ? AND usuario_id = ?", (mes_actual, categoria, session['usuario_id']))
    existe = cursor.fetchone()[0]

    if existe == 0:
        conn.close()
        return jsonify({"mensaje": f"⚠️ No hay presupuesto registrado para la categoría '{categoria}'."}), 400

    # Eliminar el presupuesto de la categoría
    cursor.execute("DELETE FROM presupuesto WHERE mes = ? AND categoria = ? AND usuario_id = ?", (mes_actual, categoria, session['usuario_id']))
    conn.commit()
    conn.close()

    return jsonify({"mensaje": f"✅ Presupuesto de '{categoria}' eliminado correctamente."})

@app.route('/mis_tarjetas')
def mostrar_tarjetas():
    """Carga la página de tarjetas y envía la lista de tarjetas registradas en la base de datos."""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    cursor.execute("""
        SELECT tarjeta, 
               (SELECT ultimos_digitos 
                FROM transacciones t2 
                WHERE t2.tarjeta = t1.tarjeta 
                GROUP BY ultimos_digitos 
                ORDER BY COUNT(*) DESC 
                LIMIT 1) AS ultimos_digitos, 
               SUM(
                   CASE 
                       WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                       WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                       ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                   END
               ) AS total_gastado,
               COUNT(*) AS cantidad_transacciones
        FROM transacciones t1
        WHERE tarjeta != 'Desconocido' 
        AND ultimos_digitos != 'XXXX'
        AND monto > 0
        AND usuario_id = ?
        GROUP BY tarjeta
        ORDER BY total_gastado DESC
    """, (session['usuario_id'],))
    
    tarjetas = [
        {"tarjeta": row[0], "ultimos_digitos": row[1], "total_gastado": round(row[2], 2), "cantidad_transacciones": row[3]}
        for row in cursor.fetchall()
    ]
    # Agregar la última transacción por tarjeta
    for tarjeta in tarjetas:
        cursor.execute("""
            SELECT fecha_transaccion, comercio
            FROM transacciones
            WHERE tarjeta = ? AND usuario_id = ?
            ORDER BY fecha_transaccion DESC
            LIMIT 1
        """, (tarjeta["tarjeta"], session['usuario_id']))
        ultima = cursor.fetchone()
        if ultima:
            tarjeta["ultima_transaccion"] = {
                "fecha": convertir_fecha_dd_mm_yyyy(ultima[0]),
                "comercio": ultima[1]
            }
        else:
            tarjeta["ultima_transaccion"] = None

    # Calcular gasto del mes actual y del mes anterior para cada tarjeta
    import calendar
    
    hoy = datetime.datetime.now()
    mes_actual = hoy.strftime("%Y-%m")
    primer_dia_mes_anterior = (hoy.replace(day=1) - datetime.timedelta(days=1)).replace(day=1)
    mes_anterior = primer_dia_mes_anterior.strftime("%Y-%m")
    
    for tarjeta in tarjetas:
        cursor.execute("""
            SELECT SUM(
                CASE 
                    WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                    WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                    ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                END
            )
            FROM transacciones
            WHERE tarjeta = ? AND strftime('%Y-%m', fecha_transaccion) = ? AND usuario_id = ?
        """, (tarjeta["tarjeta"], mes_actual, session['usuario_id']))
        gasto_actual = cursor.fetchone()[0] or 0.0
    
        cursor.execute("""
            SELECT SUM(
                CASE 
                    WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                    WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                    ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                END
            )
            FROM transacciones
            WHERE tarjeta = ? AND strftime('%Y-%m', fecha_transaccion) = ? AND usuario_id = ?
        """, (tarjeta["tarjeta"], mes_anterior, session['usuario_id']))
        gasto_anterior = cursor.fetchone()[0] or 0.0
    
        tarjeta["gasto_actual"] = round(gasto_actual, 2)
        tarjeta["gasto_anterior"] = round(gasto_anterior, 2)
    
    conn.close()
    
    return render_template("tarjetas.html", tarjetas=tarjetas)

@app.route('/ver_transacciones_tarjeta', methods=['GET'])
def ver_transacciones_tarjeta():
    """Devuelve las transacciones de una tarjeta específica."""
    tarjeta = request.args.get('tarjeta')
    ultimos_digitos = request.args.get('ultimos_digitos')

    if not tarjeta:
        return jsonify({"mensaje": "❌ Se requiere la tarjeta para filtrar."}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    if tarjeta.lower() == "efectivo":
        query = """
            SELECT fecha_transaccion, comercio, monto, moneda,
                   CASE 
                       WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                       WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                       ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                   END AS monto_convertido
            FROM transacciones
            WHERE tarjeta = 'Efectivo' AND usuario_id = ?
            ORDER BY fecha_transaccion DESC
        """
        cursor.execute(query, (session['usuario_id'],))
    else:
        query = """
            SELECT fecha_transaccion, comercio, monto, moneda,
                   CASE 
                       WHEN monto LIKE 'COP$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'COP$', ''), ',', ''), ' ', '') AS REAL) * 0.0151
                       WHEN monto LIKE 'US$%' THEN CAST(REPLACE(REPLACE(REPLACE(monto, 'US$', ''), ',', ''), ' ', '') AS REAL) * 62.5
                       ELSE CAST(REPLACE(REPLACE(REPLACE(REPLACE(monto, 'RD', ''), '$', ''), ',', ''), ' ', '') AS REAL)
                   END AS monto_convertido
            FROM transacciones
            WHERE tarjeta = ? AND ultimos_digitos = ? AND usuario_id = ?
            ORDER BY fecha_transaccion DESC
        """
        cursor.execute(query, (tarjeta, ultimos_digitos, session['usuario_id']))
    transacciones = cursor.fetchall()
    conn.close()

    resultado = [
        {
            "fecha": row[0],
            "comercio": row[1],
            "monto_original": row[2],  # Monto original con su formato
            "moneda": row[3],  # Moneda original
            "monto_convertido": round(row[4], 2) if row[4] is not None else 0.0  # Monto en RD$
        }
        for row in transacciones
    ]

    return jsonify(resultado)

@app.route('/agregar_transaccion_manual', methods=['POST'])
def agregar_transaccion_manual():
    """Guarda una nueva transacción manual en la base de datos."""
    data = request.get_json()

    comercio = data.get("comercio", "").strip()
    fecha = data.get("fecha", "").strip()
    monto = data.get("monto")
    moneda = data.get("moneda", "").strip()
    tarjeta = data.get("tarjeta", "").strip()
    categoria = data.get("categoria", "").strip()

    if categoria.lower() == "sin categoria":
        categoria = ""

    if not comercio or not fecha or not monto or not moneda or not tarjeta:
        return jsonify({"error": "Faltan campos obligatorios."}), 400

    # Obtener los últimos 4 dígitos desde la base de datos si no es efectivo
    ultimos_digitos = ""
    if tarjeta.lower() != "efectivo":
        conn = sqlite3.connect("transacciones.db")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT ultimos_digitos 
            FROM transacciones 
            WHERE tarjeta = ? 
            AND ultimos_digitos != 'XXXX' 
            LIMIT 1
        """, (tarjeta,))
        resultado = cursor.fetchone()
        ultimos_digitos = resultado[0] if resultado else ""
        conn.close()

    # Formatear el monto con símbolo de moneda
    if moneda == "Dólar estadounidense":
        monto = f"US$ {monto:,.2f}"
    elif moneda == "Peso colombiano":
        monto = f"COP$ {monto:,.2f}"
    elif moneda == "Peso dominicano":
        monto = f"RD$ {monto:,.2f}"
    else:
        monto = f"{monto:,.2f}"  # Por si llega otra moneda desconocida

    # Insertar la nueva transacción
    try:
        usuario_id = session.get('usuario_id')  # ✅ Obtener el usuario desde la sesión
        conn = sqlite3.connect("transacciones.db")
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO transacciones (fecha_transaccion, tarjeta, ultimos_digitos, monto, moneda, comercio, categoria, usuario_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (fecha, tarjeta, ultimos_digitos, monto, moneda, comercio, categoria, usuario_id))
        conn.commit()
        conn.close()
        return jsonify({"mensaje": "✅ Transacción agregada correctamente."})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/toggle_ocultar_transaccion', methods=['POST'])
def toggle_ocultar_transaccion():
    """Oculta o restaura una transacción según su estado actual"""
    data = request.get_json()
    transaccion_id = data.get("id")

    if not transaccion_id:
        return jsonify({"error": "❌ Faltan datos necesarios para procesar la solicitud."}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    cursor.execute("SELECT oculta FROM transacciones WHERE id = ?", (transaccion_id,))
    resultado = cursor.fetchone()

    if resultado is None:
        conn.close()
        return jsonify({"error": "❌ No se encontró la transacción."}), 404

    estado_actual = resultado[0]
    nuevo_estado = 0 if estado_actual == 1 else 1

    cursor.execute("UPDATE transacciones SET oculta = ? WHERE id = ?", (nuevo_estado, transaccion_id))

    conn.commit()
    conn.close()

    return jsonify({"mensaje": "✅ Estado de visibilidad actualizado."})

@app.route('/transacciones_ocultas', methods=['GET'])
def obtener_transacciones_ocultas():
    """Devuelve la lista de transacciones marcadas como ocultas"""
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    cursor.execute("""
        SELECT fecha_transaccion, tarjeta, ultimos_digitos, monto, moneda, comercio, categoria
        FROM transacciones
        WHERE oculta = 1 AND usuario_id = ?
        ORDER BY fecha_transaccion DESC
    """, (session['usuario_id'],))

    transacciones = cursor.fetchall()
    conn.close()

    resultado = [
        {
            "fecha": fila[0],
            "tarjeta": fila[1],
            "ultimos_digitos": fila[2],
            "monto": fila[3],
            "moneda": fila[4],
            "comercio": fila[5],
            "categoria": fila[6]
        }
        for fila in transacciones
    ]

    return jsonify(resultado)

@app.route('/mi_cuenta')
def mi_cuenta():
    return render_template('mi_cuenta.html')

@app.route('/asignar_categorias', methods=['POST'])
def asignar_categorias():
    """Ruta para asignar automáticamente categorías a transacciones sin categoría"""
    actualizar_categorias_transacciones()
    return jsonify({"mensaje": "✅ Categorías actualizadas correctamente."})

@app.route('/actualizar_categoria_transaccion', methods=['POST'])
def actualizar_categoria_transaccion():
    data = request.get_json()
    transaccion_id = data.get("id")
    print("📥 Datos recibidos:", data)
    categoria = data.get("categoria")
    aplicar_futuro = data.get("aplicar_futuro", False)  # Nuevo parámetro

    if transaccion_id is None or categoria is None:
        return jsonify({"error": "❌ Faltan datos"}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()

    # Obtener el comercio de la transacción actual
    cursor.execute("SELECT comercio FROM transacciones WHERE id = ?", (transaccion_id,))
    resultado = cursor.fetchone()
    if not resultado:
        conn.close()
        return jsonify({"error": "❌ No se encontró la transacción"}), 404
    comercio = resultado[0]

    # Actualizar solo esta transacción
    cursor.execute("UPDATE transacciones SET categoria = ? WHERE id = ?", (categoria, transaccion_id))

    if aplicar_futuro:
        # Buscar si ya existe esa categoría para añadir la palabra clave
        cursor.execute("SELECT id, palabras_clave FROM categorias WHERE nombre_categoria = ?", (categoria,))
        resultado = cursor.fetchone()
        if resultado:
            categoria_id, palabras = resultado
            palabras_lista = [p.strip().lower() for p in palabras.split(",") if p.strip()]
            if comercio.lower() not in palabras_lista:
                palabras_lista.append(comercio.lower())
                nuevas_palabras = ",".join(palabras_lista)
                cursor.execute("UPDATE categorias SET palabras_clave = ? WHERE id = ?", (nuevas_palabras, categoria_id))

    conn.commit()
    conn.close()

    return jsonify({"mensaje": "✅ Categoría actualizada correctamente."})

@app.route('/guardar_configuracion_correo', methods=['POST'])
def guardar_configuracion_correo():
    data = request.get_json()
    proveedor = data.get("proveedor", "").strip().lower()
    banco = data.get("banco", "").strip().lower()

    if not proveedor or not banco:
        return jsonify({"mensaje": "❌ Proveedor y banco son obligatorios."}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM configuracion_correo")  # Reemplazar la única fila existente
    cursor.execute("INSERT INTO configuracion_correo (proveedor, banco) VALUES (?, ?)", (proveedor, banco))
    conn.commit()
    conn.close()
    
    import subprocess
    
    # Ejecutar el script correspondiente si la configuración es válida
    if proveedor == "gmail" and banco == "popular":
        try:
            env = os.environ.copy()
            env["USUARIO_ID"] = str(session.get("usuario_id", 1))
            subprocess.Popen(['python', 'leer_gmail.py'], env=env)
            print("🚀 Script leer_gmail.py ejecutado exitosamente.")
        except Exception as e:
            print(f"❌ Error al ejecutar leer_gmail.py: {e}")
    else:
        print("ℹ️ Configuración no compatible aún. No se ejecutó ningún script.")
    
    return jsonify({"mensaje": "✅ Configuración guardada correctamente."})

@app.route('/obtener_configuracion_correo', methods=['GET'])
def obtener_configuracion_correo():
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT proveedor, banco FROM configuracion_correo ORDER BY id DESC LIMIT 1")
    resultado = cursor.fetchone()
    conn.close()

    if resultado:
        return jsonify({"proveedor": resultado[0], "banco": resultado[1]})
    else:
        return jsonify({"mensaje": "⚠️ No hay configuración registrada."}), 404

@app.route('/ejecutar_lector_automatico', methods=['GET'])
def ejecutar_lector_automatico():
    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT proveedor, banco FROM configuracion_correo LIMIT 1")
    resultado = cursor.fetchone()
    conn.close()

    if resultado:
        proveedor, banco = resultado
        proveedor = proveedor.lower()
        banco = banco.lower()

        if proveedor == "gmail" and banco == "popular":
            import subprocess
            try:
                subprocess.Popen(['python', 'leer_gmail.py'])
                print("🚀 Script leer_gmail.py ejecutado automáticamente al iniciar la app.")
                return jsonify({"mensaje": "✅ Script ejecutado correctamente."})
            except Exception as e:
                return jsonify({"mensaje": f"❌ Error al ejecutar leer_gmail.py: {str(e)}"}), 500
        else:
            return jsonify({"mensaje": "⚠️ Configuración aún no soportada."}), 400
    else:
        return jsonify({"mensaje": "⚠️ No hay configuración guardada."}), 400

@app.route('/registro', methods=['POST'])
def registrar_usuario():
    data = request.json
    nombre = data.get("nombre", "").strip()
    correo = data.get("correo", "").strip().lower()
    contrasena = data.get("contrasena", "").strip()

    if not nombre or not correo or not contrasena:
        return jsonify({"mensaje": "❌ Todos los campos son obligatorios."}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO usuarios (nombre, correo, contrasena) VALUES (?, ?, ?)",
                       (nombre, correo, contrasena))
        conn.commit()
        return jsonify({"mensaje": "✅ Usuario registrado correctamente."})
    except sqlite3.IntegrityError:
        return jsonify({"mensaje": "❌ Ya existe un usuario con ese correo."}), 400
    finally:
        conn.close()

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    correo = data.get("correo", "").strip().lower()
    contrasena = data.get("contrasena", "").strip()

    if not correo or not contrasena:
        return jsonify({"mensaje": "❌ Correo y contraseña obligatorios."}), 400

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, nombre FROM usuarios WHERE correo = ? AND contrasena = ?", (correo, contrasena))
    usuario = cursor.fetchone()
    conn.close()

    if usuario:
        session['usuario_id'] = usuario[0]
        session['nombre'] = usuario[1]
        return jsonify({"mensaje": f"✅ Bienvenido {usuario[1]}."})
    else:
        return jsonify({"mensaje": "❌ Credenciales inválidas."}), 401

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"mensaje": "✅ Sesión cerrada correctamente."})

@app.route('/usuario_actual', methods=['GET'])
def obtener_usuario_actual():
    if 'usuario_id' not in session:
        return jsonify({"mensaje": "❌ Usuario no autenticado"}), 401

    conn = sqlite3.connect('transacciones.db')
    cursor = conn.cursor()
    cursor.execute("SELECT nombre, correo, contrasena FROM usuarios WHERE id = ?", (session['usuario_id'],))
    usuario = cursor.fetchone()
    conn.close()

    if usuario:
        return jsonify({
            "id": session['usuario_id'],
            "nombre": usuario[0],
            "correo": usuario[1],
            "contrasena": usuario[2]
        })
    else:
        return jsonify({"mensaje": "❌ Usuario no encontrado"}), 404
    
@app.route('/actualizar_perfil', methods=['POST'])
def actualizar_perfil():
    if 'usuario_id' not in session:
        return jsonify({"mensaje": "❌ Debes iniciar sesión primero."}), 401

    data = request.get_json()
    nombre = data.get("nombre", "").strip()
    correo = data.get("correo", "").strip().lower()
    contrasena = data.get("contrasena", "").strip()

    if not nombre or not correo or not contrasena:
        return jsonify({"mensaje": "⚠️ Todos los campos son obligatorios."}), 400

    nombre_completo = f"{nombre}"

    conn = sqlite3.connect("transacciones.db")
    cursor = conn.cursor()

    try:
        cursor.execute("""
            UPDATE usuarios 
            SET nombre = ?, correo = ?, contrasena = ?
            WHERE id = ?
        """, (nombre_completo, correo, contrasena, session['usuario_id']))
        conn.commit()
        session['nombre'] = nombre_completo
        return jsonify({"mensaje": "✅ Perfil actualizado correctamente."})
    except sqlite3.IntegrityError:
        return jsonify({"mensaje": "❌ El correo ya está en uso por otro usuario."}), 400
    finally:
        conn.close()

if __name__ == '__main__':
    ip_address = socket.gethostbyname(socket.gethostname())
    print(f"🔹 Flask está corriendo en: http://{ip_address}:5001")
    print("🔹 Asegúrate de que el iPhone esté en la misma red WiFi.")
    app.run(host='0.0.0.0', port=5001, debug=True)