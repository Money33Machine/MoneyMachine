# Bot de Telegram "Katy, Tu Secreto Compartido"

Este es un bot de Telegram diseñado para simular una influencer sensual que monetiza su contenido exclusivo. El bot se adapta dinámicamente al usuario, utilizando una personalidad definida en un PDF, y guía las conversaciones hacia la venta de contenido Pay-Per-View (PPV).

## Requisitos

* Python 3.9 o superior
* Una API Key de OpenAI
* Un Token de Bot de Telegram
* Credenciales de la API de PayPal (Client ID, Secret)
* Un Webhook ID de PayPal (obtenido después de la configuración)

## Configuración del Entorno de Despliegue

**IMPORTANTE:** Para la seguridad de tus credenciales, no las escribas directamente en el código. Utiliza variables de entorno en tu plataforma de despliegue (como Render).

1.  **Clona o descarga este repositorio/estructura de carpetas.**

2.  **Instala las dependencias de Python:**
    Abre tu terminal en la carpeta raíz del proyecto y ejecuta:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configura las Variables de Entorno en Render:**
    En el panel de Render, navega a la sección "Environment" de tu aplicación y añade las siguientes variables:
    * `TELEGRAM_BOT_TOKEN`: Tu token del bot de Telegram.
    * `API_GPT`: Tu clave de la API de OpenAI.
    * `PAYPAL_CLIENT_ID`: Tu Client ID de la API de PayPal.
    * `PAYPAL_SECRET`: Tu Secret de la API de PayPal.
    * `PAYPAL_WEBHOOK_ID`: **(Temporalmente)** Coloca un valor de marcador de posición como "TEMPORARY_ID_PLACEHOLDER". Lo actualizarás con el ID real de PayPal después de crear el webhook.
    * `PAYPAL_API_BASE`: Para pruebas, usa "https://api-m.sandbox.paypal.com". Para producción, usa "https://api-m.paypal.com".

4.  **Personaliza `luna_mistica.pdf`:**
    Este archivo PDF define la personalidad, tono, arcos narrativos, objetivos de monetización y límites de Katy. **Es crucial que edites este PDF para reflejar la personalidad y el contenido que deseas ofrecer.** Asegúrate de que el formato sea de texto plano o un PDF simple.

5.  **Prepara tu Contenido PPV y de Seducción:**
    * Crea la carpeta `assets/` y, dentro de ella, las subcarpetas `ppv/` (para contenido de pago) y `seductoras/` (para fotos gratuitas).
    * Coloca tus fotos y videos en las carpetas correspondientes.
    * **Nombra tus archivos de forma descriptiva y que se alinee con las "etiquetas" que definas en tu `content_map.json`**.

6.  **Actualiza `content_map.json`:**
    Este archivo mapea las etiquetas de contenido a las rutas reales de tus archivos multimedia y sus precios. **Deberás editar este archivo para que cada entrada coincida con tus archivos cargados y sus respectivos detalles.**

    Ejemplo de una entrada:
    ```json
    {
      "foto_intima_01": {
        "path": "fotos/foto_intima_01.jpg",
        "description": "una mirada a mi lado más atrevido",
        "price": 9.99,
        "category": "Deseo Desatado",
        "media_type": "jpg"
      }
    }
    ```
    Asegúrate de que `path` apunte correctamente a tu archivo dentro de `assets/ppv/`. `media_type` puede ser `jpg`, `png`, `mp4`, `ogg`, `mp3`, etc.

## Ejecución del Bot

**En tu máquina local (para desarrollo):**
Una vez que todo esté configurado, puedes ejecutar el bot desde tu terminal en la carpeta raíz del proyecto.
```bash
python3 bot.py