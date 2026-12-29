GAMA BARBER — versión conectada a Supabase

Archivos:
- app.py: aplicación web
- requirements.txt: dependencias
- supabase_setup.sql: tabla adicional para bloquear horarios
- README.txt: instrucciones generales

IMPORTANTE:
1. No publiques ni compartas la clave service_role.
2. Configura SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, SECRET_KEY y ADMIN_PASSWORD como variables secretas del servidor de alojamiento.
3. La clave service_role solo debe existir en el servidor, nunca en HTML, JavaScript del navegador ni en un repositorio público.
4. El proyecto aún no está publicado. Estos archivos por sí solos no crean un enlace público.

Para instalar dependencias: pip install -r requirements.txt
Para ejecutar localmente: python app.py
Para servidor: gunicorn app:app

El archivo SQL agrega la tabla horarios_bloqueados. Las tablas citas y fechas_bloqueadas existentes deben conservar las columnas que ya se crearon.
