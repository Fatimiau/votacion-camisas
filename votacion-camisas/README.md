# Votación de camisas

Una página para votar entre imágenes de camisas. Cada participante recibe un enlace personal que puede usarse **una sola vez**. Las imágenes, los enlaces y los votos se almacenan en una base de datos.

## Archivos
- `app.py`: servidor y reglas de la votación.
- `templates/index.html`: página pública.
- `templates/admin.html`: panel del organizador.
- `static/style.css`: apariencia.
- `requirements.txt`: dependencias.
- `Procfile`: inicio en Railway.

## Probar en tu ordenador (Visual Studio Code)
1. Instala Python 3.11 o superior y abre esta carpeta en Visual Studio Code.
2. Abre **Terminal > Nuevo terminal** y ejecuta:
   ```bash
   python -m venv .venv
   ```
3. Activa el entorno: Windows PowerShell: `.venv\Scripts\Activate.ps1` (si la política de PowerShell lo bloquea, usa en CMD `.venv\Scripts\activate.bat`). macOS/Linux: `source .venv/bin/activate`.
4. Instala las dependencias: `pip install -r requirements.txt`.
5. Configura la contraseña:
   - Windows PowerShell: `$env:ADMIN_PASSWORD="una-clave-larga-y-segura"`
   - macOS/Linux: `export ADMIN_PASSWORD="una-clave-larga-y-segura"`
6. Inicia el sitio: `python app.py`. Abre `http://127.0.0.1:5000/admin`.

En local usa SQLite: guarda los datos en `instance/votos.db`. **Railway debe usar PostgreSQL** para conservar la información de forma fiable entre despliegues.

## Publicar en Railway
1. Sube **todos los archivos** a un repositorio privado de GitHub, conservando las carpetas. No subas `.env` ni tu contraseña.
2. En Railway crea un proyecto y despliega el repositorio con **Deploy from GitHub repo**.
3. Dentro del mismo proyecto añade un servicio **PostgreSQL** con **+ New > Database > PostgreSQL**.
4. Dentro del servicio **web**, abre **Variables** y crea:
   - `ADMIN_PASSWORD` = una contraseña larga y privada que tú elijas.
   - `DATABASE_URL` = `${{Postgres.DATABASE_URL}}` (si tu servicio de base de datos se llama `Postgres`; ajusta el nombre si es distinto). **Usa la referencia de variable de Railway**, no escribas literalmente una URL inventada.
5. En **Settings > Networking**, genera un dominio público. Railway instalará las dependencias e iniciará Gunicorn según el `Procfile`.
6. Abre `https://TU-DOMINIO/admin`, introduce tu contraseña y pulsa Entrar.
7. Sube las imágenes, genera los enlaces y comparte **uno diferente con cada votante**. Los votos se ven en el panel de administración.

### Atención
- El dominio principal `/` pide un enlace personal; la votación se realiza en `/v/TOKEN`.
- **Una vez por enlace, no necesariamente por persona**: alguien que consiga dos enlaces diferentes podría votar dos veces. Para garantizar identidad real necesitarías autenticación individual o una lista verificada de participantes.
- No difundas la lista completa de enlaces; comparte cada uno por privado.
- Si pierdes un enlace puedes volver a copiarlo desde el panel.
- Los votos no se pueden modificar después de confirmar.
- No recrees o borres el servicio de base de datos cuando quieras conservar resultados.
- Recomendado: habilita copias de seguridad de PostgreSQL y protege el repositorio.
- El panel muestra todos los enlaces. Solo las personas con la contraseña de administrador pueden acceder a ellos.
