# Cómo publicar Proformas PAICA y usarla desde el celular

La aplicación ya está preparada. Para tener un enlace web permanente, siga
estos pasos.

## Parte 1: crear una cuenta de GitHub

1. Abra https://github.com
2. Pulse **Sign up**.
3. Cree una cuenta e inicie sesión.
4. En la esquina superior derecha, pulse el símbolo **+**.
5. Seleccione **New repository**.
6. Escriba como nombre: `proformas-paica`.
7. Puede elegir **Public** para usar gratuitamente el despliegue más sencillo.
8. Pulse **Create repository**.

## Parte 2: subir la aplicación

1. Descomprima `paica_web.zip` en su computadora.
2. En el repositorio de GitHub, pulse **uploading an existing file**. También
   puede usar **Add file > Upload files**.
3. Arrastre estos elementos a la página:
   - `app.py`
   - `logo.png`
   - `requirements.txt`
   - La carpeta `.streamlit`
4. En la parte inferior pulse **Commit changes**.

> Si GitHub no permite arrastrar la carpeta `.streamlit`, créela desde
> **Add file > Create new file**, escribiendo `.streamlit/config.toml` como
> nombre, y copie el contenido del archivo local.

## Parte 3: crear el enlace web

1. Abra https://share.streamlit.io
2. Pulse **Sign in with GitHub**.
3. Autorice el acceso a su cuenta.
4. Pulse **Create app**.
5. Elija:
   - Repository: `SU_USUARIO/proformas-paica`
   - Branch: `main`
   - Main file path: `app.py`
6. Pulse **Deploy**.
7. Espere unos minutos mientras se instala la aplicación.
8. Al terminar verá un enlace parecido a:
   `https://proformas-paica.streamlit.app`

Ese enlace se puede abrir desde Android, iPhone o computadora.

## Parte 4: ponerla como aplicación en el celular

### Android con Chrome

1. Abra el enlace de la aplicación.
2. Pulse el menú de tres puntos.
3. Seleccione **Agregar a pantalla principal**.
4. Confirme con **Agregar**.

### iPhone con Safari

1. Abra el enlace de la aplicación.
2. Pulse el botón **Compartir**.
3. Seleccione **Añadir a pantalla de inicio**.
4. Pulse **Añadir**.

Ahora aparecerá un icono que abre la página como una aplicación.

## Cómo generar una proforma

1. Ingrese el nombre y los datos del cliente.
2. Abra cada sección de producto.
3. Ingrese precios y cantidades.
4. Configure descuentos, IVA, ICE y transporte.
5. Pulse **GENERAR PROFORMA PDF**.
6. Revise el total.
7. Pulse **DESCARGAR PROFORMA PDF**.
8. Desde el celular puede abrir, guardar o compartir el PDF por WhatsApp.

## Importante

- La aplicación no guarda los datos de los clientes en una base de datos.
- Cada PDF se genera en memoria y se descarga directamente.
- El número de proforma incluye la fecha y la hora para evitar duplicados
  cuando se utiliza desde varios celulares.
- Si la aplicación gratuita permanece un tiempo sin uso, puede tardar unos
  segundos en despertar la siguiente vez que se abra.
- Para cambiar el logo más adelante, sustituya `logo.png` en GitHub por otra
  imagen con el mismo nombre.

## Probarla primero en la computadora

Abra una terminal dentro de la carpeta y ejecute:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Después abra la dirección que muestra la terminal, normalmente
`http://localhost:8501`.
