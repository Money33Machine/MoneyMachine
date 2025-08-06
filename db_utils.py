import sqlite3
import json
import os
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Ruta de la base de datos de usuarios
# Se recomienda que esta variable se defina en un archivo de configuración (config.py)
# y se importe aquí, pero por la estructura actual se mantiene.
USER_DATA_DB = 'data/user_data.db'

def init_db():
    """
    Inicializa o verifica la existencia y estructura de la base de datos SQLite para los datos del usuario.
    Crea la tabla 'users' si no existe.
    """
    # Asegura que el directorio para la base de datos exista
    os.makedirs(os.path.dirname(USER_DATA_DB), exist_ok=True)
    conn = None
    try:
        conn = sqlite3.connect(USER_DATA_DB)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                profile_data TEXT, -- JSON para perfil factico y emocional
                current_arc TEXT,
                arc_phase TEXT,
                last_interaction TEXT,
                ltv REAL DEFAULT 0.0,
                conversation_history TEXT -- JSON para historial resumido
            )
        ''')
        conn.commit()
        logger.info(f"Base de datos '{USER_DATA_DB}' inicializada o verificada.")
    except sqlite3.Error as e:
        logger.error(f"Error al inicializar la base de datos: {e}")
    finally:
        if conn:
            conn.close()

def get_user_data(user_id):
    """
    Recupera los datos de un usuario de la base de datos.

    Args:
        user_id (int): El ID de Telegram del usuario.

    Returns:
        dict or None: Un diccionario con los datos del usuario si se encuentra, de lo contrario None.
                      Los campos 'profile_data' y 'conversation_history' son des-serializados de JSON.
    """
    conn = None
    try:
        conn = sqlite3.connect(USER_DATA_DB)
        cursor = conn.cursor()
        cursor.execute(
            'SELECT profile_data, current_arc, arc_phase, last_interaction, ltv, conversation_history '
            'FROM users WHERE user_id = ?', (user_id,)
        )
        row = cursor.fetchone()
        
        if row:
            profile_data = json.loads(row[0]) if row[0] else {}
            conversation_history = json.loads(row[5]) if row[5] else []
            
            last_interaction_dt = None
            if row[3]:
                try:
                    last_interaction_dt = datetime.strptime(row[3], '%Y-%m-%d %H:%M:%S.%f')
                except ValueError:
                    # Manejar casos donde el formato puede ser inconsistente o faltar milisegundos
                    last_interaction_dt = datetime.strptime(row[3].split('.')[0], '%Y-%m-%d %H:%M:%S')
            else:
                last_interaction_dt = datetime.now() # Si no hay registro, inicializar con tiempo actual

            return {
                'profile_data': profile_data,
                'current_arc': row[1],
                'arc_phase': row[2],
                'last_interaction': last_interaction_dt,
                'ltv': row[4],
                'conversation_history': conversation_history
            }
        return None
    except sqlite3.Error as e:
        logger.error(f"Error al obtener datos del usuario {user_id}: {e}")
        return None
    finally:
        if conn:
            conn.close()

def update_user_data(user_id, username, first_name, last_name, data):
    """
    Actualiza o inserta los datos de un usuario en la base de datos.
    Si el usuario ya existe, sus datos son actualizados; de lo contrario, se inserta un nuevo registro.

    Args:
        user_id (int): El ID de Telegram del usuario.
        username (str): El nombre de usuario de Telegram.
        first_name (str): El primer nombre del usuario.
        last_name (str): El apellido del usuario.
        data (dict): Un diccionario que contiene los datos a guardar (profile_data, current_arc, etc.).
                     'profile_data' y 'conversation_history' deben ser diccionarios/listas Python que se serializarán a JSON.
    """
    conn = None
    try:
        conn = sqlite3.connect(USER_DATA_DB)
        cursor = conn.cursor()
        profile_data_json = json.dumps(data.get('profile_data', {}))
        conversation_history_json = json.dumps(data.get('conversation_history', []))
        
        # Asegurarse de que last_interaction sea un objeto datetime antes de formatear
        last_interaction_dt = data.get('last_interaction', datetime.now())
        if not isinstance(last_interaction_dt, datetime):
            last_interaction_dt = datetime.now() # Fallback si no es datetime
        last_interaction_str = last_interaction_dt.strftime('%Y-%m-%d %H:%M:%S.%f')

        cursor.execute('''
            INSERT OR REPLACE INTO users (user_id, username, first_name, last_name, profile_data, current_arc, arc_phase, last_interaction, ltv, conversation_history)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, username, first_name, last_name, profile_data_json,
              data.get('current_arc'), data.get('arc_phase'), last_interaction_str,
              data.get('ltv', 0.0), conversation_history_json))
        conn.commit()
    except sqlite3.Error as e:
        logger.error(f"Error al actualizar datos del usuario {user_id}: {e}")
    except Exception as e:
        logger.error(f"Error inesperado al actualizar datos del usuario {user_id}: {e}")
    finally:
        if conn:
            conn.close()
