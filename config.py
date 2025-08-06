import os
import os.path
from datetime import datetime
import json
import logging

# --- General Configuration ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_GPT = os.getenv("API_GPT")

# --- File Paths and Directories ---
# Ruta al archivo PDF que contiene la personalidad y el perfil de Katy AI
# Nombre consistente con el resto del proyecto
PDF_PATH = os.getenv("PDF_PATH", 'luna_mistica.pdf')
CONTENT_MAP_PATH = os.getenv("CONTENT_MAP_PATH", 'content_map.json')
# Directorio donde se almacenan las imágenes/videos de pago por visión
# Nombre consistente con el resto del proyecto
PPV_CONTENT_DIR = os.getenv("PPV_CONTENT_DIR", 'assets/ppv')
SEXY_FREE_PHOTOS_DIR = os.getenv("SEXY_FREE_PHOTOS_DIR", 'assets/seductoras')

# Rutas para los archivos de embeddings de FAISS y su mapeo
EMBEDDINGS_FAISS_PATH = 'data/embeddings.faiss'
EMBEDDINGS_MAPPING_PATH = 'data/embeddings_mapping.json'
# Ruta para la base de datos de usuarios
USER_DATA_DB = 'data/user_data.db'

# Asegurar que los directorios de datos y contenido existan
os.makedirs(os.path.dirname(EMBEDDINGS_FAISS_PATH), exist_ok=True)
os.makedirs(PPV_CONTENT_DIR, exist_ok=True)
os.makedirs(SEXY_FREE_PHOTOS_DIR, exist_ok=True)
os.makedirs(os.path.dirname(USER_DATA_DB), exist_ok=True)