# FinaSmart - App de Finanzas Personales 💰

## 🧾 Estado del Proyecto - Abril 2025

### ✅ Estado actual

#### 🔐 Sistema Multiusuario
- Login, registro y logout funcionales.
- Edición de nombre y correo desde la sección "Mi Cuenta".
- Se almacena correctamente el `usuario_id` en:
  - Transacciones
  - Presupuesto
  - Estadísticas
  - Configuración de correo

#### 💳 Transacciones y Tarjetas
- Visualización personalizada por usuario.
- Agregado, edición, ocultación y visualización de transacciones.
- Análisis por tarjeta, categoría, moneda y por mes.

#### 📊 Análisis y Presupuesto
- Análisis completo: promedio, mediana, evolución del gasto, y gastos extraordinarios.
- Presupuesto mensual general y por categoría.
- Funcionalidad para recuperar presupuestos anteriores.

#### ⚙️ Backend `app.py`
- Todas las rutas ya están protegidas con `usuario_id`.
- Consultas, filtros y estadísticas 100% personalizadas por usuario.
- Módulos verificados y sin errores.

---

### 🔁 Pendientes para mañana

#### 📌 Personalización de Categorías por Usuario
1. Verificar que la tabla `categorias` tenga el campo `usuario_id` (la migración está lista).
2. Aplicar el filtro `usuario_id = session['usuario_id']` en todas las rutas:
   - `/categorias`
   - `/obtener_categorias`
   - `/obtener_nombres_categorias`
   - `/agregar_categoria`
   - `/actualizar_categoria`
   - `/eliminar_categoria`
   - `/eliminar_palabra_clave`
3. Confirmar que cada usuario vea y edite **solo sus categorías**.
4. Modificar `actualizar_categorias_transacciones()` para que asigne categorías del usuario activo.

---

### ✨ Próximos pasos
- Soporte para más bancos y correos.
- Finalizar integración de lectura automática de Gmail por usuario.
- Publicación como app nativa usando Capacitor.

---

_Desarrollado por Jose Danilo Guerra 💙_
