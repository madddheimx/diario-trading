# Diario de trading
1. Supabase: crea un proyecto, abre SQL Editor y ejecuta `schema.sql`.
2. GitHub: sube todos estos archivos (incluida la carpeta `.streamlit`).
3. Streamlit Community Cloud: crea la app desde el repositorio, archivo `app.py`.
4. En los Secrets de la app pega:

```
SUPABASE_URL = "https://TU-PROYECTO.supabase.co"
SUPABASE_KEY = "tu clave secret o service_role"
APP_PASSWORD = "opcional: borra esta línea si no la quieres"
```

Nunca subas esa clave a GitHub.
