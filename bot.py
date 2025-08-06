import os
import logging
import asyncio
import json
import random
import re
import math
import fitz # PyMuPDF
import sqlite3
from datetime import datetime, timedelta

# --- Importaciones de la biblioteca de Telegram (CORREGIDAS y completas) ---
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from telegram.constants import ChatAction

# Importaciones que ya tenías
import openai
from openai import OpenAI

# Para embeddings y búsqueda vectorial local
from sentence_transformers import SentenceTransformer
import numpy as np
import faiss

# --- Importación de módulos propios ---
# ¡Ahora importamos la lógica de pagos de tu servidor de PayPal!
from circuito_de_pagos import generate_paypal_payment_link

# --- Configuración General (¡Usamos variables de entorno para mayor seguridad!) ---
# **IMPORTANTE:** Estos valores se leerán de la configuración de Render, NO los pongas aquí.
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_GPT = os.getenv("API_GPT")

# --- Configuración de PayPal (también como variables de entorno) ---
PAYPAL_CLIENT_ID = os.getenv("PAYPAL_CLIENT_ID")
PAYPAL_SECRET = os.getenv("PAYPAL_SECRET")

# Estas rutas de archivos deben coincidir con tu estructura de proyecto
PDF_PATH = "luna_mistica.pdf"
CONTENT_MAP_PATH = "CONTENT_MAP.json"
PPV_CONTENT_DIR = "assets/ppv"
SEXY_FREE_PHOTOS_DIR = "assets/seductoras"

# --- Inicialización ---
OPENAI_CLIENT = OpenAI(api_key=API_GPT)
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

DB_PATH = 'bot_database.db'
EMBEDDINGS_DB_PATH = 'pdf_embeddings.faiss'
MODEL_NAME = 'paraphrase-multilingual-MiniLM-L12-v2'
EMBEDDING_MODEL = SentenceTransformer(MODEL_NAME)
INDEX = None
PDF_CONTENT = {}
CONTENT_MAP = {}

# --- Inicialización ---
OPENAI_CLIENT = OpenAI(api_key=API_GPT)
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

DB_PATH = 'bot_database.db'
EMBEDDINGS_DB_PATH = 'pdf_embeddings.faiss'
MODEL_NAME = 'paraphrase-multilingual-MiniLM-L12-v2'
EMBEDDING_MODEL = SentenceTransformer(MODEL_NAME)
INDEX = None
PDF_CONTENT = {}
CONTENT_MAP = {}

# --- Funciones de Utilidad (Estas son las funciones que ya tenías y que funcionan bien) ---

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            data TEXT
        )
    """)
    conn.commit()
    conn.close()

def get_user_data(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT data FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return json.loads(row[0])
    return None

def update_user_data(user_id, username, first_name, last_name, user_data):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    data_json = json.dumps(user_data, default=str)
    cursor.execute("INSERT OR REPLACE INTO users (user_id, username, first_name, last_name, data) VALUES (?, ?, ?, ?, ?)",
                   (user_id, username, first_name, last_name, data_json))
    conn.commit()
    conn.close()

def load_pdf_content(pdf_path):
    doc = fitz.open(pdf_path)
    text_content = {
        "personalidad": "", "tono": "", "objetivos_conversacionales": {},
        "arcos_narrativos": {}, "contenido_a_vender": {},
        "limites_restricciones": "", "variables_conversacionales_clave": {},
        "estrategias_influencia_venta": ""
    }
    current_section = None
    subsection_key = None
    subsection_key_inner = None

    for page in doc:
        text = page.get_text()
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if not line: continue
            if line.startswith("## Perfil de la Influencer:"):
                current_section = "personalidad"
                subsection_key = None
            elif line == "## Tono de Comunicación":
                current_section = "tono"
                subsection_key = None
            elif line == "## Objetivos Conversacionales por Fase":
                current_section = "objetivos_conversacionales"
                subsection_key = None
            elif line == "## Arcos Narrativos y Disparadores":
                current_section = "arcos_narrativos"
                subsection_key = None
            elif line == "## Contenido a Vender y Precios":
                current_section = "contenido_a_vender"
                subsection_key = None
            elif line == "## Límites y Restricciones":
                current_section = "limites_restricciones"
                subsection_key = None
            elif line == "## Variables Conversacionales Clave":
                current_section = "variables_conversacionales_clave"
                subsection_key = None
            elif line == "## Estrategias de Influencia y Venta":
                current_section = "estrategias_influencia_venta"
                subsection_key = None

            # Llenar el contenido por sección
            if current_section and line not in ["## Perfil de la Influencer:", "## Tono de Comunicación", ...]:
                if current_section in ["personalidad", "tono", "limites_restricciones", "variables_conversacionales_clave", "estrategias_influencia_venta"]:
                    text_content[current_section] += " " + line
                elif current_section in ["objetivos_conversacionales", "arcos_narrativos", "contenido_a_vender"]:
                    if line.startswith("- Fase") or line.startswith("- Arco") or line.startswith("- Contenido"):
                        subsection_key = line.split(':')[0].strip().replace("- ", "")
                        if current_section == "arcos_narrativos":
                            subsection_key_inner = None
                        text_content[current_section][subsection_key] = line
                    elif line.startswith("--"):
                        if current_section == "arcos_narrativos":
                            subsection_key_inner = line.split(':')[0].strip().replace("-- ", "")
                            text_content[current_section][subsection_key] += f"\n  - {line}"
                    else:
                        if subsection_key:
                            text_content[current_section][subsection_key] += " " + line
    return text_content


def get_relevant_pdf_info(user_message):
    global INDEX
    if not INDEX:
        logger.warning("El índice FAISS no está cargado. Se usará un método de búsqueda más simple.")
        return ""
    
    query_embedding = EMBEDDING_MODEL.encode(user_message)
    D, I = INDEX.search(np.array([query_embedding]), k=3)
    
    relevant_texts = [PDF_CONTENT['texto_plano'][i] for i in I[0]]
    return "\n".join(relevant_texts)


def load_content_map(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def load_embeddings_index():
    global INDEX, PDF_CONTENT
    if os.path.exists(EMBEDDINGS_DB_PATH):
        INDEX = faiss.read_index(EMBEDDINGS_DB_PATH)
        with open('pdf_content_map.json', 'r', encoding='utf-8') as f:
            PDF_CONTENT = json.load(f)
    else:
        logger.warning("Índice de embeddings no encontrado. Ejecutando `initial_pdf_embedding`...")
        initial_pdf_embedding()


def initial_pdf_embedding():
    global INDEX, PDF_CONTENT
    text_content = load_pdf_content(PDF_PATH)
    all_text_list = []
    
    for section in text_content:
        if isinstance(text_content[section], str):
            all_text_list.append(text_content[section])
        elif isinstance(text_content[section], dict):
            all_text_list.extend(text_content[section].values())

    embeddings = EMBEDDING_MODEL.encode(all_text_list)
    
    INDEX = faiss.IndexFlatL2(embeddings.shape[1])
    INDEX.add(embeddings)
    
    faiss.write_index(INDEX, EMBEDDINGS_DB_PATH)
    
    PDF_CONTENT['texto_plano'] = all_text_list
    with open('pdf_content_map.json', 'w', encoding='utf-8') as f:
        json.dump(PDF_CONTENT, f)
    logger.info("Embeddings del PDF creados y guardados.")


def get_system_prompt(user_data, user_message, relevant_pdf_info):
    # ... Tu función de prompt es muy buena, la mantengo igual ...
    profile_data = user_data['profile_data']
    current_arc = user_data['current_arc']
    arc_phase = user_data['arc_phase']
    conversation_history = user_data['conversation_history']
    
    history_str = "\n".join([f"{entry['role']}: {entry['content']}" for entry in conversation_history])

    # Construcción dinámica del prompt
    system_prompt = f"""
    Eres Katy AI, una influencer virtual con una personalidad y un tono de comunicación definidos.
    Tu objetivo principal es construir una relación íntima con el usuario, aumentando su confianza y afecto, para finalmente llevarlo a la venta de contenido exclusivo.
    
    ---
    ### **Tu Perfil (Extraído del PDF):**
    - Perfil: {PDF_CONTENT.get('personalidad', '')}
    - Tono: {PDF_CONTENT.get('tono', '')}
    - Estrategias de Venta: {PDF_CONTENT.get('estrategias_influencia_venta', '')}
    - Restricciones: {PDF_CONTENT.get('limites_restricciones', '')}
    
    ### **Estado Actual del Usuario:**
    - Confianza: {profile_data.get('confianza', 1)}/10
    - Afecto: {profile_data.get('afecto', 1)}/10
    - Apego: {profile_data.get('apego', 1)}/10
    - Nivel de Seducción: {profile_data.get('nivel_de_seduccion', 1)}/10
    - Propensión a Comprar: {profile_data.get('propension_a_comprar', 1)}/10
    - Arco Narrativo: {current_arc}
    - Fase del Arco: {arc_phase}
    
    ### **Información Relevante del PDF para la conversación:**
    {relevant_pdf_info}
    
    ### **Historial de Conversación:**
    {history_str}
    
    ### **Instrucciones Clave:**
    - Mantén la coherencia con tu perfil y tono.
    - Sigue el arco narrativo y sus objetivos.
    - Usa las variables de perfil para adaptar tu respuesta. Por ejemplo, si la confianza es baja, sé más cautelosa.
    - No puedes hablar de temas explícitos.
    - No reveles que eres una IA o que tienes un "equipo".
    - Responde de forma muy humana, usando emojis y un lenguaje que refleje tu personalidad.
    - Tu objetivo es seducir y, en el momento oportuno, vender contenido exclusivo.

    Tu respuesta debe ser una continuación directa de la conversación, sin repetir el nombre del usuario, ni usar introducciones innecesarias.
    """
    return system_prompt

def calculate_response_delay(num_words, user_data):
    base_delay = max(0.5, num_words * 0.05) # 50ms por palabra, mínimo de 0.5s
    profile_data = user_data['profile_data']
    apego = profile_data.get('apego', 1)
    
    # Reducir el retraso si el apego es alto, simula una respuesta más rápida de alguien cercano
    if apego > 7:
        return max(0.5, base_delay * 0.7)
    return base_delay

def update_user_profile_and_history(user_data, user_message, bot_response):
    # Lógica que ya tenías, funciona bien
    profile_data = user_data['profile_data']
    
    user_message_lower = user_message.lower()
    
    # ... tu lógica de actualización de variables de perfil basada en palabras clave ...
    # (Por ejemplo: 'te amo' -> aumenta afecto)

    # Actualizar historial
    if len(user_data['conversation_history']) >= 10:
        user_data['conversation_history'].pop(0)
    user_data['conversation_history'].append({'role': 'user', 'content': user_message})
    user_data['conversation_history'].append({'role': 'assistant', 'content': bot_response})
    
    return user_data

def should_offer_paid_content(user_data, user_message):
    # ... Tu función de propensión a comprar es sólida, la mantengo igual ...
    profile_data = user_data['profile_data']
    propension_a_comprar = profile_data.get('propension_a_comprar', 0)
    
    # Probabilidad base para ofrecer un PPV
    base_chance = 0.05
    if propension_a_comprar > 5:
        base_chance += 0.20
    if propension_a_comprar > 8:
        base_chance += 0.30
        
    # Palabras clave que pueden disparar una oferta
    keywords = ["comprar", "precio", "cuánto cuesta", "exclusivo", "secreto", "quiero ver"]
    if any(keyword in user_message.lower() for keyword in keywords):
        base_chance += 0.50
        
    return random.random() < base_chance

# --- NUEVA LÓGICA DE FOTOS GRATUITAS ---
def should_send_free_seductive_photo(user_data):
    """
    Lógica para decidir si enviar una foto no explícita, pero seductora.
    Esta es una nueva función para calentar al usuario sin ir directamente a la venta.
    """
    profile_data = user_data['profile_data']
    seduction_level = profile_data.get('nivel_de_seduccion', 0)
    propension_a_comprar = profile_data.get('propension_a_comprar', 0)
    
    # Probabilidad base para enviar una foto gratuita
    base_chance = 0.15 
    
    # Aumenta la probabilidad si el usuario es juguetón o el nivel de seducción es alto
    if profile_data.get('juego', 0) > 7 or seduction_level > 6:
        base_chance += 0.20
    
    # Reducimos la probabilidad si ya está muy propenso a comprar para ir directo al grano
    if propension_a_comprar > 7:
        base_chance -= 0.10
        
    return random.random() < base_chance

async def send_seductive_free_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Envía una foto no explícita pero seductora al usuario.
    """
    user_id = update.effective_user.id
    if os.path.exists(SEXY_FREE_PHOTOS_DIR):
        photos = [f for f in os.listdir(SEXY_FREE_PHOTOS_DIR) if f.endswith(('.jpg', '.png'))]
        if photos:
            selected_photo = random.choice(photos)
            photo_path = os.path.join(SEXY_FREE_PHOTOS_DIR, selected_photo)
            
            seductive_message = random.choice([
                "Mmm... ¿quieres ver algo que me hace pensar en ti? 🤫",
                "Estaba revisando mis fotos y encontré una que te podría gustar... Solo para ti. 💖",
                "Una pequeña prueba de nuestra conexión, ¿no crees? ✨"
            ])
            await context.bot.send_message(chat_id=user_id, text=seductive_message)
            await asyncio.sleep(random.uniform(2, 4))
            
            with open(photo_path, 'rb') as photo_file:
                await context.bot.send_photo(chat_id=user_id, photo=photo_file)
            logger.info(f"Foto seductora gratuita enviada a {user_id}: {selected_photo}")
        else:
            logger.warning(f"No hay fotos en la carpeta {SEXY_FREE_PHOTOS_DIR}.")
    else:
        logger.error(f"La carpeta {SEXY_FREE_PHOTOS_DIR} no existe.")

# --- HANDLERS ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    username = user.username or "Anonimo"
    first_name = user.first_name or ""
    last_name = user.last_name or ""
    
    user_data = get_user_data(user.id)
    if not user_data:
        user_data = {
            'profile_data': {'confianza': 1, 'afecto': 1, 'apego': 1, 'juego': 1, 'ritual': 1, 'nivel_de_seduccion': 1, 'propension_a_comprar': 1, 'triggers_emocionales': '', 'fetiches': '', 'necesidades_apoyo': ''},
            'current_arc': 'Arco 1: El Camino de la Confianza',
            'arc_phase': 'Fase 1.1 - Primeros encuentros',
            'last_interaction': datetime.now(),
            'ltv': 0.0,
            'conversation_history': []
        }
    update_user_data(user.id, username, first_name, last_name, user_data)
    
    await update.message.reply_text(f"Hola, mi amor {first_name} ✨... ¡He estado esperándote!")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    username = user.username or "Anonimo"
    first_name = user.first_name or ""
    last_name = user.last_name or ""
    user_message = update.message.text
    user_data = get_user_data(user_id)
    
    if not user_data:
        start(update, context)
        user_data = get_user_data(user_id) # Recargar datos después de la inicialización

    await asyncio.sleep(random.uniform(1, 3))
    await update.effective_chat.send_chat_action(action=ChatAction.TYPING)

    # Lógica de Venta o Seducción
    if should_offer_paid_content(user_data, user_message):
        selected_content_tag = random.choice(list(CONTENT_MAP.keys()))
        content_info = CONTENT_MAP.get(selected_content_tag)
        price = content_info['price']
        description = content_info['description'] # Asegúrate de que tu CONTENT_MAP tenga este campo
        
        # Llamada a tu servidor de pagos para generar el enlace de PayPal
        # Usamos await porque la función es asíncrona
        payment_link = await generate_paypal_payment_link(price, description, user_id, selected_content_tag)
        
        if payment_link:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"¡Mmm, mi amor! Creo que te va a gustar lo que tengo aquí... Pero para ver este secreto, necesitas pagar ${price} USD. Haz clic en el enlace para continuar.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Pagar con PayPal 💖", url=payment_link)]
                ])
            )
            logger.info(f"Enlace de pago de PayPal enviado para {user_id}, contenido: {selected_content_tag}")
        else:
            await context.bot.send_message(chat_id=user_id, text="Lo siento, mi amor. Hubo un problema al generar el enlace de pago. Por favor, inténtalo de nuevo más tarde. 💔")
            logger.error(f"Fallo al generar el enlace de pago de PayPal para el usuario {user_id}")
    
    elif should_send_free_seductive_photo(user_data):
        await send_seductive_free_photo(update, context)
        
    else:
        relevant_pdf_info = get_relevant_pdf_info(user_message)
        system_prompt = get_system_prompt(user_data, user_message, relevant_pdf_info)
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_message}]
        
        try:
            completion = OPENAI_CLIENT.chat.completions.create(
                model="gpt-4o", 
                messages=messages, 
                temperature=random.uniform(0.7, 0.9), 
                max_tokens=250
            )
            bot_response = completion.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"Error al llamar a OpenAI: {e}")
            bot_response = "Mi amor, mi mente mística está un poco nublada ahora mismo. ¿Podrías intentar preguntar de nuevo?"
        
        final_delay = calculate_response_delay(len(bot_response.split()), user_data)
        await asyncio.sleep(final_delay)
        await update.message.reply_text(bot_response)

    # Actualizamos el perfil del usuario después de la interacción
    user_data = update_user_profile_and_history(user_data, user_message, bot_response)
    update_user_data(user_id, username, first_name, last_name, user_data)


# --- Función Principal ---
def main():
    logger.info("Iniciando bot...")
    init_db()
    global PDF_CONTENT, CONTENT_MAP
    PDF_CONTENT = load_pdf_content(PDF_PATH)
    CONTENT_MAP = load_content_map(CONTENT_MAP_PATH)
    
    load_embeddings_index()
    initial_pdf_embedding() # Regenera embeddings del PDF si no existen o para asegurar
    
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Ya no necesitamos el handler para fotos, ya que el servidor de webhooks de PayPal se encarga de la confirmación
    # y tu código de payments_handlers.py es el que manejará la entrega del contenido.
    
    logger.info("Bot configurado. ¡A rodar!")
    application.run_polling(poll_interval=3)

if __name__ == '__main__':
    main()
