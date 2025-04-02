import sqlite3

# Conectar a la base de datos
conn = sqlite3.connect('correos.db')
cursor = conn.cursor()

# Obtener un solo correo (el más reciente)
cursor.execute("SELECT fecha, remitente, asunto, contenido FROM correos ORDER BY fecha DESC LIMIT 1")
correo = cursor.fetchone()

# Mostrar los datos del correo
if correo:
    print(f"📅 Fecha: {correo[0]}")
    print(f"📩 Remitente: {correo[1]}")
    print(f"📝 Asunto: {correo[2]}")
    print(f"📜 Contenido:\n{correo[3][:500]}...")  # Muestra solo los primeros 500 caracteres
else:
    print("❌ No hay correos en la base de datos.")

# Cerrar la conexión
conn.close()