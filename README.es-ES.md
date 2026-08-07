

# django-online-shopping

Un backend de comercio electrónico listo para producción construido con Django. Este proyecto ofrece un backend completo para tiendas (catálogo de productos, carrito, proceso de pago, autenticación de usuarios, admin) y se distribuye con los activos del frontend incluidos en el repositorio. Las imágenes y otros activos del repositorio se conservan tal como están.

---

Tabla de contenidos
- Descripción general
- Características
- Capturas de pantalla
- Pila tecnológica y requisitos
- Dependencias
- Instalación (sin Docker)
- Instalación (con Docker)
- Configuración (ejemplo de .env)
- Celery y Redis (tareas en segundo plano)
- Base de datos y datos de ejemplo
- Ejecución de pruebas
- Últimos cambios / Registro de cambios
- Contribuciones
- Licencia
- Mantenedor / Contacto

---

Descripción general
Este repositorio contiene la implementación del backend de una plataforma de compras en línea utilizando Django. Está diseñado como un punto de partida para pequeñas tiendas, demostraciones y desarrollo adicional. El backend expone el admin de Django para la gestión y sirve los activos del frontend incluidos.

Características
- Catálogo de productos con categorías y páginas de detalle de producto
- Carrito de compras y gestión de pedidos
- Flujo de pago básico
- Registro, autenticación y perfiles de usuario
- Panel de administración para productos, pedidos y usuarios
- Soporte para tareas en segundo plano mediante Celery + Redis
- Fijaciones/datos de ejemplo para un inicio rápido (si se incluyen)

Capturas de pantalla
<details>
<summary>Vista previa</summary>

<table>
  <tr>
    <td rowspan="3"><img src="Github/assets/admin_page.png" alt="página de administración" height="400px"></td>
    <td rowspan="3"><img src="Github/assets/abzarkade_wholesite.png" alt="página principal completa" height="700px"></td>
  </tr>
</table>

</details>

Pila tecnológica y requisitos
- Python 3.12
- Django 5.2
- Pipenv (Pipfile, Pipfile.lock) para gestión de dependencias
- Django REST framework (endpoints de API)
- Bootstrap + JavaScript personalizado para activos del frontend
- Celery para tareas en segundo plano
- Redis como broker/cache de Celery
- Base de datos: SQLite (desarrollo) / PostgreSQL (recomendado para producción)
- Docker & docker-compose (opcional, recomendado para entornos reproducibles)

Dependencias
Las dependencias se gestionan con Pipenv (Pipfile / Pipfile.lock). Paquetes clave utilizados en el proyecto:
- Django==5.2
- djangorestframework
- celery
- redis (cliente de Python)
- Pillow (manejo de imágenes)
- psycopg2-binary (PostgreSQL)
- gunicorn (servidor WSGI para producción)
- cualquier biblioteca de frontend incluida en el repositorio (Bootstrap, JS personalizado)

Consulta el Pipfile para la lista autorizada y las versiones exactas fijadas.

Instalación (sin Docker)
1. Clonar el repositorio
   git clone https://github.com/Amirhoseindzh/django-online-shopping.git
   cd django-online-shopping

2. Instalar y activar el entorno de pipenv
   - Instalar Pipenv si no lo tienes:
     pip install pipenv

   - Instalar dependencias y generar un shell:
     pipenv install --dev
     pipenv shell
   (Si prefieres instalar exactamente desde Pipfile.lock en CI o producción:)
     pipenv install --deploy --ignore-pipfile

3. Configurar el entorno
   cp .env.example .env
   Edita .env y configura SECRET_KEY, DEBUG, DATABASE_URL, ALLOWED_HOSTS y las variables de Celery/Redis.

4. Aplicar migraciones de base de datos
   python manage.py migrate

5. (Opcional) Cargar datos de ejemplo
   python manage.py loaddata initial_data.json  # si existe

6. Crear un superusuario
   python manage.py createsuperuser

7. Ejecutar el servidor de desarrollo
   python manage.py runserver
   Abre http://127.0.0.1:8000/

Instalación (con Docker)
1. Asegúrate de que Docker y docker-compose están instalados.

2. Construir e iniciar servicios
   docker-compose up --build -d

3. Ejecutar migraciones y crear superusuario (ejemplo)
   docker-compose exec web python manage.py migrate
   docker-compose exec web python manage.py createsuperuser

4. (Opcional) Cargar fijaciones:
   docker-compose exec web python manage.py loaddata initial_data.json

5. Acceder a la aplicación en http://localhost:8000 (o el puerto configurado en docker-compose.yml)

Configuración (ejemplo de .env)
Copia .env.example a .env y establece los valores. Variables típicas:
- SECRET_KEY=remplazar-esto
- DEBUG=True
- ALLOWED_HOSTS=localhost,127.0.0.1
- DATABASE_URL=sqlite:///db.sqlite3   # o postgres://user:pass@db:5432/dbname
- DJANGO_SETTINGS_MODULE=your_project.settings
- CELERY_BROKER_URL=redis://redis:6379/0
- REDIS_URL=redis://redis:6379/0
- EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD (si se usa correo electrónico)

Importante: No comprometas un SECRET_KEY real ni credenciales. Usa gestión de entorno para producción.

Celery y Redis (tareas en segundo plano)
Este proyecto usa Celery para trabajos en segundo plano con Redis como broker. Ejemplo de pasos locales:

- Si ejecutas sin Docker, inicia Redis (instálalo o ejecútalo vía Docker):
  docker run -d --name redis -p 6379:6379 redis:7

- Establece CELERY_BROKER_URL y REDIS_URL en .env (ejemplo: redis://localhost:6379/0)

- Inicia un worker de Celery:
  pipenv run celery -A <project_name> worker --loglevel=info
  (Reemplaza <project_name> con el nombre del módulo de tu proyecto Django — el directorio que contiene settings.py.)

- En Docker:
  docker-compose up -d  # asegura que los servicios redis y celery estén definidos
  docker-compose exec web celery -A <project_name> worker --loglevel=info

Base de datos y datos de ejemplo
- Para producción, usa PostgreSQL y configura DATABASE_URL en consecuencia.
- Aplicar migraciones: python manage.py migrate
- Cargar fijaciones (si existen): python manage.py loaddata initial_data.json

Ejecución de pruebas
- Localmente (con pipenv):
  pipenv run python manage.py test

- Con Docker:
  docker-compose exec web python manage.py test

Si usas CI (GitHub Actions, etc.), agrega los pasos adecuados de pruebas y cobertura.

Credenciales de Admin / Demo
Si el repositorio incluye credenciales de demostración por comodidad, documenta las claramente y márcalas solo como de demostración. No incluyas credenciales de producción. Ejemplo (elimínalas o ruétalas para despliegues públicos):
- Usuario de demostración: admin
- Contraseña de demostración: admin123456


Últimos cambios / Registro de cambios
Por favor, proporciona las entradas del registro de cambios que deseas incluir. Ejemplo de marcador de posición:

Sin publicar
- Mejoras continuas y correcciones de errores

v0.2.0 — 2026-08-02
- Actualizado a Django 5.2
- Soporte añadido para Celery + Redis
- Cambio a Pipenv (Pipfile & Pipfile.lock)
- Otras mejoras...


Contribuciones
Damos la bienvenida a contribuciones. Flujo de trabajo sugerido:

1. Abre un issue para discutir cambios grandes o que rompan compatibilidad antes de implementar.

2. Haz un fork del repositorio y crea una rama de función descriptiva:
   git checkout -b feat/short-description

3. Escribe cambios enfocados e incluye pruebas para correcciones de errores o nuevas funciones.

4. Sigue PEP 8 y cualquier linter/formateador configurado en el repositorio (black, flake8).

5. Convención de mensajes de commit (ejemplo):
   feat(cart): add coupon support

6. Envía un Pull Request a la rama main e incluye:
   - Resumen del cambio y motivación
   - Migraciones o cambios de entorno requeridos
   - Cómo probar el cambio localmente

7. Proceso de revisión:
   - Se requiere al menos una revisión aprobatoria antes de fusionar (ajusta según la política del repositorio)
   - Los mantenedores pueden solicitar rebase/apilado de commits

8. Problemas de seguridad:
   - No abras issues públicos para vulnerabilidades de seguridad. Contacta a los mantenedores en privado o sigue la política SECURITY del repositorio.


Licencia
Este proyecto está licenciado bajo la Licencia Apache 2.0 — consulta el archivo LICENSE para obtener detalles.
