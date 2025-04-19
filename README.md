# FinaSmart - App de Finanzas Personales 💰

## 🧾 Estado del Proyecto - Abril 2025

### ✅ Estado actual

#### 🔐 Sistema Multiusuario
- Login, registro y logout funcionales.
- Edición de nombre y correo desde la sección "Mi Cuenta".
- Se almacena correctamente el `usuario_id` en:
  - Transacciones
  - Categorías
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

### ✨ Próximos pasos
- Soporte para más bancos y correos.
- Finalizar integración de lectura automática de Gmail por usuario.
- Publicación como app nativa usando Capacitor.

---

_Desarrollado por Jose Danilo Guerra_
