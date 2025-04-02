import sqlite3

def ver_contenido_correo():
    """Muestra el contenido del último correo en la base de datos"""
    conn = sqlite3.connect('correos.db')
    cursor = conn.cursor()

    # Obtener el correo más reciente
    cursor.execute("SELECT fecha, remitente, asunto, contenido FROM correos ORDER BY fecha DESC LIMIT 1")
    correo = cursor.fetchone()
    
    if not correo:
        print("❌ No hay correos en la base de datos.")
        return
    
    fecha_correo, remitente, asunto, contenido = correo

    print(f"📅 Fecha del Correo: {fecha_correo}")
    print(f"📩 Remitente: {remitente}")
    print(f"📝 Asunto: {asunto}")
    print("\n📜 **Contenido del Correo (RAW):**")
    print(contenido)  # Imprimir el contenido en bruto

    conn.close()

# Ejecutar la función para ver el contenido del correo
ver_contenido_correo()