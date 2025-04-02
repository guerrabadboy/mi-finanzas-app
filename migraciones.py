import sqlite3

# Conectar a la base de datos
conn = sqlite3.connect("transacciones.db")
cursor = conn.cursor()

# Agregar la columna 'categoria' a la tabla de transacciones si no existe
cursor.execute("""
    ALTER TABLE transacciones ADD COLUMN categoria TEXT DEFAULT ''
""")

# Crear la tabla 'categorias' si no existe
cursor.execute("""
    CREATE TABLE IF NOT EXISTS categorias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre_categoria TEXT UNIQUE NOT NULL,
        emoticono TEXT NOT NULL,
        palabras_clave TEXT
    )
""")

# Guardar cambios y cerrar conexión
conn.commit()
conn.close()

print("Migración completada. Base de datos actualizada.")