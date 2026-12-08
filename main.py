"""
AURA PERSONAL AI ASSISTANT
Developed by Ashique Ali.

Cloud model modes: Fast and Advanced.
Text, voice and hybrid modes; cloud AI; SQLite memory, notes, tasks,
conversation history; safe calculator; approved website/application launching;
computer information; neural Edge TTS with SAPI5 fallback.

Voice preference is persisted in aura_memory.db. JARVIS is the first-launch
default; the last selected profile is restored automatically.
"""

import os
import re
import ast
import operator
import sqlite3
import platform
import datetime
import threading
import webbrowser
import subprocess
import time
import asyncio
import tempfile
from pathlib import Path
from urllib.parse import quote_plus

BASE_DIR = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except Exception:
    pass

DATABASE_PATH = BASE_DIR / "aura_memory.db"
MODEL = "cloud"
MODEL_MODE = os.getenv("AURA_MODEL_MODE", "fast").strip().lower()
if MODEL_MODE not in ("fast", "advanced"):
    MODEL_MODE = "fast"
MODE = "hybrid"
MAX_HISTORY = 8

VOICE_PROFILES = {
    "luffy": {
        "voice": "en-US-GuyNeural", "rate": "+16%", "pitch": "+10Hz",
        "volume": "+0%", "description": "Energetic, youthful, adventurous male voice",
    },
    "jarvis": {
        "voice": "en-GB-RyanNeural", "rate": "-3%", "pitch": "+0Hz",
        "volume": "+0%", "description": "Calm, polished British male assistant voice",
    },
    "male": {
        "voice": "en-US-GuyNeural", "rate": "+0%", "pitch": "+0Hz",
        "volume": "+0%", "description": "Natural male voice",
    },
    "female": {
        "voice": "en-US-AriaNeural", "rate": "+0%", "pitch": "+0Hz",
        "volume": "+0%", "description": "Natural female voice",
    },
    "indian-male": {
        "voice": "en-IN-PrabhatNeural", "rate": "+0%", "pitch": "+0Hz",
        "volume": "+0%", "description": "Indian English male voice",
    },
    "indian-female": {
        "voice": "en-IN-NeerjaNeural", "rate": "+0%", "pitch": "+0Hz",
        "volume": "+0%", "description": "Indian English female voice",
    },
}

# JARVIS is the default only when no saved preference exists.
DEFAULT_VOICE_PROFILE = "jarvis"
ACTIVE_VOICE_PROFILE = DEFAULT_VOICE_PROFILE
TTS_MODE = os.environ.get("AURA_TTS", "neural").strip().lower()

conversation_history = []
db_lock = threading.RLock()
speech_lock = threading.RLock()
SPEECH_STOP_EVENT = threading.Event()
SPEECH_ACTIVE = threading.Event()

SYSTEM_PROMPT = """You are AURA, a personal AI assistant developed by Ashique Ali.
Help with everyday questions, research, documents, productivity and computer
assistance. Be friendly, intelligent, clear and practical. Do not pretend to
have performed actions you have not performed. Do not invent facts or sources.
Keep ordinary answers concise unless more detail is requested.
"""


def get_db():
    connection = sqlite3.connect(
        str(DATABASE_PATH), timeout=20, check_same_thread=False
    )
    connection.row_factory = sqlite3.Row
    return connection


def database_time():
    return datetime.datetime.now().isoformat(timespec="seconds")


def initialise_database():
    global ACTIVE_VOICE_PROFILE
    with db_lock:
        connection = get_db()
        try:
            connection.execute("""CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fact TEXT NOT NULL, created_at TEXT NOT NULL)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL, created_at TEXT NOT NULL)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL, completed INTEGER DEFAULT 0,
                created_at TEXT NOT NULL)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL, content TEXT NOT NULL,
                created_at TEXT NOT NULL)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS aura_settings (
                setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL,
                updated_at TEXT NOT NULL)""")
            row = connection.execute(
                "SELECT setting_value FROM aura_settings WHERE setting_key=?",
                ("voice_profile",),
            ).fetchone()
            if row and row["setting_value"] in VOICE_PROFILES:
                ACTIVE_VOICE_PROFILE = row["setting_value"]
            else:
                ACTIVE_VOICE_PROFILE = DEFAULT_VOICE_PROFILE
                connection.execute(
                    """INSERT OR REPLACE INTO aura_settings
                    (setting_key, setting_value, updated_at) VALUES (?, ?, ?)""",
                    ("voice_profile", ACTIVE_VOICE_PROFILE, database_time()),
                )
            connection.commit()
        finally:
            connection.close()


def save_setting(key, value):
    with db_lock:
        connection = get_db()
        try:
            connection.execute(
                """INSERT OR REPLACE INTO aura_settings
                (setting_key, setting_value, updated_at) VALUES (?, ?, ?)""",
                (str(key), str(value), database_time()),
            )
            connection.commit()
        finally:
            connection.close()


def get_setting(key, default=None):
    with db_lock:
        connection = get_db()
        try:
            row = connection.execute(
                "SELECT setting_value FROM aura_settings WHERE setting_key=?",
                (str(key),),
            ).fetchone()
            return row["setting_value"] if row else default
        finally:
            connection.close()


def save_conversation(role, content):
    if role not in ("user", "assistant"):
        return
    content = str(content or "").strip()
    if not content:
        return
    with db_lock:
        connection = get_db()
        try:
            connection.execute(
                "INSERT INTO conversations (role, content, created_at) VALUES (?, ?, ?)",
                (role, content[:10000], database_time()),
            )
            connection.commit()
        finally:
            connection.close()


def load_history(limit=MAX_HISTORY):
    connection = get_db()
    try:
        rows = connection.execute(
            "SELECT role, content FROM conversations ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]
    finally:
        connection.close()


def remember(fact):
    fact = str(fact or "").strip()
    if not fact:
        return "Please tell me what you want me to remember."
    with db_lock:
        connection = get_db()
        try:
            connection.execute(
                "INSERT INTO memories (fact, created_at) VALUES (?, ?)",
                (fact[:3000], database_time()),
            )
            connection.commit()
            return "I've saved that to my memory."
        finally:
            connection.close()


def recall_memories():
    connection = get_db()
    try:
        rows = connection.execute(
            "SELECT id, fact FROM memories ORDER BY id DESC LIMIT 50"
        ).fetchall()
        return "\n".join(f"{r['id']}. {r['fact']}" for r in rows) if rows else \
            "I don't have any saved memories yet."
    finally:
        connection.close()


def forget_memories():
    with db_lock:
        connection = get_db()
        try:
            connection.execute("DELETE FROM memories")
            connection.commit()
            return "All saved AURA memories have been cleared."
        finally:
            connection.close()


def add_note(content):
    content = str(content or "").strip()
    if not content:
        return "Please provide the note."
    with db_lock:
        connection = get_db()
        try:
            connection.execute(
                "INSERT INTO notes (content, created_at) VALUES (?, ?)",
                (content[:5000], database_time()),
            )
            connection.commit()
            return "Note saved successfully."
        finally:
            connection.close()


def show_notes():
    connection = get_db()
    try:
        rows = connection.execute(
            "SELECT id, content FROM notes ORDER BY id DESC LIMIT 50"
        ).fetchall()
        return "\n".join(f"{r['id']}. {r['content']}" for r in rows) if rows else \
            "You don't have any saved notes."
    finally:
        connection.close()


def add_task(content):
    content = str(content or "").strip()
    if not content:
        return "Please provide a task."
    with db_lock:
        connection = get_db()
        try:
            connection.execute(
                "INSERT INTO tasks (content, completed, created_at) VALUES (?, 0, ?)",
                (content[:2000], database_time()),
            )
            connection.commit()
            return "Task added successfully."
        finally:
            connection.close()


def show_tasks():
    connection = get_db()
    try:
        rows = connection.execute(
            "SELECT id, content, completed FROM tasks ORDER BY completed ASC, id DESC LIMIT 100"
        ).fetchall()
        return "\n".join(
            f"{r['id']}. [{'Completed' if r['completed'] else 'Pending'}] {r['content']}"
            for r in rows
        ) if rows else "You don't have any tasks."
    finally:
        connection.close()


def complete_task(task_id):
    try:
        task_id = int(task_id)
    except (ValueError, TypeError):
        return "Please provide a valid task ID."
    with db_lock:
        connection = get_db()
        try:
            cursor = connection.execute(
                "UPDATE tasks SET completed=1 WHERE id=?", (task_id,)
            )
            connection.commit()
            return f"Task {task_id} marked as completed." if cursor.rowcount else \
                "I couldn't find that task."
        finally:
            connection.close()


_ALLOWED_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _evaluate_math(node):
    if isinstance(node, ast.Expression):
        return _evaluate_math(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise ValueError("Only numbers are allowed.")
    if isinstance(node, ast.BinOp):
        kind = type(node.op)
        if kind not in _ALLOWED_OPERATORS:
            raise ValueError("Unsupported mathematical operator.")
        left, right = _evaluate_math(node.left), _evaluate_math(node.right)
        if kind is ast.Pow and abs(right) > 100:
            raise ValueError("Exponent is too large.")
        result = _ALLOWED_OPERATORS[kind](left, right)
        if isinstance(result, (int, float)) and abs(result) > 1e100:
            raise ValueError("Result is too large.")
        return result
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_evaluate_math(node.operand))
    raise ValueError("Invalid calculation.")


def safe_calculate(expression):
    try:
        return f"Result: {_evaluate_math(ast.parse(str(expression), mode='eval'))}"
    except Exception as error:
        return f"Calculation error: {error}"


def computer_info():
    info = [
        f"Operating system: {platform.system()} {platform.release()}",
        f"Computer: {platform.node()}",
        f"Processor: {platform.processor() or 'Unknown'}",
        f"Python: {platform.python_version()}",
    ]
    try:
        import psutil
        mem = psutil.virtual_memory()
        info += [
            f"Total RAM: {mem.total / (1024 ** 3):.2f} GB",
            f"Available RAM: {mem.available / (1024 ** 3):.2f} GB",
            f"CPU usage: {psutil.cpu_percent(interval=0.2)}%",
        ]
    except ImportError:
        pass
    return "\n".join(info)


WEBSITES = {
    "google": "https://www.google.com", "youtube": "https://www.youtube.com",
    "instagram": "https://www.instagram.com", "facebook": "https://www.facebook.com",
    "github": "https://github.com", "gmail": "https://mail.google.com",
    "chatgpt": "https://chatgpt.com", "wikipedia": "https://www.wikipedia.org",
    "reddit": "https://www.reddit.com",
}
APPLICATIONS = {
    "notepad": ["notepad.exe"], "calculator": ["calc.exe"],
    "paint": ["mspaint.exe"], "file explorer": ["explorer.exe"],
    "explorer": ["explorer.exe"], "command prompt": ["cmd.exe"],
    "powershell": ["powershell.exe"],
}


def open_website(name):
    name = str(name or "").strip().lower()
    if name in WEBSITES:
        webbrowser.open(WEBSITES[name])
        return f"Opening {name}."
    if name.startswith(("http://", "https://")):
        webbrowser.open(name)
        return "Opening website."
    return "Website not in the approved list. Available websites: " + ", ".join(WEBSITES)


def open_application(name):
    name = str(name or "").strip().lower()
    if name not in APPLICATIONS:
        return "Application not in the approved list. Available applications: " + ", ".join(APPLICATIONS)
    try:
        subprocess.Popen(APPLICATIONS[name], shell=False)
        return f"Opening {name}."
    except Exception as error:
        return f"Could not open {name}: {error}"


def search_web(query):
    query = str(query or "").strip()
    if not query:
        return "Please provide something to search for."
    webbrowser.open("https://www.google.com/search?q=" + quote_plus(query))
    return f"Opened a web search for: {query}"


def get_female_voice(engine):
    try:
        preferred = ("zira", "female", "heera", "hazel", "susan", "aria", "jenny", "samantha", "eva")
        for voice in engine.getProperty("voices"):
            identity = (str(getattr(voice, "id", "")) + " " +
                        str(getattr(voice, "name", ""))).lower()
            if any(name in identity for name in preferred):
                return voice.id
    except Exception:
        pass
    return None


def _speak_offline(message):
    import pyttsx3
    engine = pyttsx3.init("sapi5")
    # Try to choose a Windows voice that broadly matches the selected profile.
    profile = VOICE_PROFILES.get(ACTIVE_VOICE_PROFILE, VOICE_PROFILES[DEFAULT_VOICE_PROFILE])
    voice_text = profile["voice"].lower()
    preferred = ("male",) if ("guy" in voice_text or "ryan" in voice_text or "prabhat" in voice_text) \
        else ("zira", "female", "heera", "hazel", "susan", "aria", "jenny", "samantha", "eva")
    try:
        for voice in engine.getProperty("voices"):
            identity = (str(getattr(voice, "id", "")) + " " +
                        str(getattr(voice, "name", ""))).lower()
            if any(token in identity for token in preferred):
                engine.setProperty("voice", voice.id)
                break
    except Exception:
        pass
    engine.setProperty("rate", 178)
    engine.setProperty("volume", 1.0)
    engine.say(message)
    engine.runAndWait()
    engine.stop()
    del engine


def _speak_neural(message):
    import edge_tts
    import pygame
    profile = VOICE_PROFILES.get(ACTIVE_VOICE_PROFILE, VOICE_PROFILES[DEFAULT_VOICE_PROFILE])

    async def generate(output_path):
        communicate = edge_tts.Communicate(
            text=message, voice=profile["voice"], rate=profile["rate"],
            pitch=profile["pitch"], volume=profile["volume"],
        )
        await communicate.save(str(output_path))

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="aura_voice_", suffix=".mp3", delete=False) as f:
            temp_path = Path(f.name)
        asyncio.run(generate(temp_path))
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(str(temp_path))
        SPEECH_ACTIVE.set()
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy() and not SPEECH_STOP_EVENT.is_set():
            time.sleep(0.035)
        if SPEECH_STOP_EVENT.is_set():
            pygame.mixer.music.stop()
        pygame.mixer.music.unload()
    finally:
        try:
            if temp_path and temp_path.exists():
                temp_path.unlink()
        except Exception:
            pass


def stop_speaking():
    """Request immediate cancellation of current neural speech playback."""
    SPEECH_STOP_EVENT.set()
    try:
        import pygame
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
    except Exception:
        pass
    return "Speech interruption requested."


def _prepare_speech_text(message):
    """Convert assistant Markdown into clean, natural text for speech."""
    text = str(message or "")
    # Do not read fenced code blocks aloud; they are useful on screen, not in speech.
    text = re.sub(r"```[\s\S]*?```", " code omitted. ", text)
    # Keep link labels, discard raw URLs and image syntax.
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\((?:https?://)?[^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    # Remove heading, quote, list and table decoration.
    text = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", text)
    text = re.sub(r"(?m)^\s*>\s?", "", text)
    text = re.sub(r"(?m)^\s*[-*+]\s+", "", text)
    text = re.sub(r"(?m)^\s*\d+[.)]\s+", "", text)
    text = re.sub(r"(?m)^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$", "", text)
    text = text.replace("|", ", ")
    # Strip emphasis, strike-through, inline-code and HTML formatting markers.
    text = re.sub(r"(\*\*|__)(.*?)\1", r"\2", text, flags=re.S)
    text = re.sub(r"(\*|_|~~|`)(.*?)\1", r"\2", text, flags=re.S)
    text = re.sub(r"<[^>]+>", "", text)
    # Remove leftover Markdown punctuation without damaging normal words.
    text = re.sub(r"[*_`#~]", "", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"([.!?]){2,}", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def speak(message):
    message = _prepare_speech_text(message)[:6000]
    if not message:
        return
    # A new utterance clears any previous cancellation request.
    SPEECH_STOP_EVENT.clear()
    with speech_lock:
        SPEECH_ACTIVE.set()
        try:
            if TTS_MODE != "offline":
                try:
                    _speak_neural(message)
                    return
                except Exception as error:
                    if SPEECH_STOP_EVENT.is_set():
                        return
                    print(f"[AURA NEURAL VOICE ERROR] {error}")
                    print("[AURA] Switching to installed Windows voice.")
            if not SPEECH_STOP_EVENT.is_set():
                try:
                    _speak_offline(message)
                except Exception as error:
                    print(f"[AURA OFFLINE VOICE ERROR] {error}")
        finally:
            SPEECH_ACTIVE.clear()


def list_voices():
    try:
        import pyttsx3
        engine = pyttsx3.init("sapi5")
        result = [f"{v.name} | {v.id}" for v in engine.getProperty("voices")]
        engine.stop()
        return "\n".join(result) or "No installed Windows voices found."
    except Exception as error:
        return f"Voice error: {error}"


def set_voice(voice_name):
    global ACTIVE_VOICE_PROFILE
    key = str(voice_name or "").strip().lower()
    aliases = {
        "luffy-inspired": "luffy", "anime": "luffy", "anime-male": "luffy",
        "jarvis-inspired": "jarvis", "assistant": "jarvis", "british": "jarvis",
        "woman": "female", "man": "male", "indian woman": "indian-female",
        "indian man": "indian-male",
    }
    key = aliases.get(key, key)
    if key in ("list", "show", "profiles"):
        return list_voice_profiles()
    if key not in VOICE_PROFILES:
        return "Choose a voice: luffy, jarvis, male, female, indian-male or indian-female."
    ACTIVE_VOICE_PROFILE = key
    # Persist immediately so the selection survives closing/restarting AURA.
    save_setting("voice_profile", key)
    profile = VOICE_PROFILES[key]
    return (
        f"AURA voice changed to {key}: {profile['description']}. "
        f"This voice is saved and will be restored next time AURA starts. "
        f"Neural voice: {profile['voice']}."
    )


def list_voice_profiles():
    lines = ["AURA NEURAL VOICE PROFILES"]
    for name, profile in VOICE_PROFILES.items():
        active = " (ACTIVE)" if name == ACTIVE_VOICE_PROFILE else ""
        lines.append(f"{name}{active} — {profile['description']} [{profile['voice']}]")
    lines.append("\nUse /voice <profile> to switch.")
    return "\n".join(lines)


def listen():
    try:
        import sounddevice as sd
        import numpy as np
        import speech_recognition as sr
        import io
        import wave
    except ImportError as error:
        return f"Voice dependencies are missing. Install them with pip. Details: {error}"

    sample_rate, block_size = 16000, 1024
    frames, speech_started, silence_seconds = [], False, 0.0
    started_at = time.monotonic()
    try:
        print("[AURA] Listening for your question...")
        with sd.InputStream(samplerate=sample_rate, channels=1, dtype="int16",
                            blocksize=block_size) as stream:
            noise_samples = []
            for _ in range(4):
                data, overflowed = stream.read(block_size)
                if not overflowed:
                    sample = np.asarray(data, dtype=np.int16).reshape(-1)
                    noise_samples.append(float(np.sqrt(np.mean(sample.astype(np.float32) ** 2))))
            noise_floor = float(np.median(noise_samples)) if noise_samples else 100.0
            # More sensitive adaptive gate for built-in laptop microphone arrays.
            threshold = max(180.0, min(noise_floor * 1.55, 900.0))
            while time.monotonic() - started_at < 22.0:
                data, overflowed = stream.read(block_size)
                if overflowed:
                    continue
                sample = np.asarray(data, dtype=np.int16).reshape(-1)
                rms = float(np.sqrt(np.mean(sample.astype(np.float32) ** 2)))
                duration = len(sample) / sample_rate
                if rms >= threshold:
                    speech_started, silence_seconds = True, 0.0
                    frames.append(sample.copy())
                elif speech_started:
                    frames.append(sample.copy())
                    silence_seconds += duration
                    if silence_seconds >= 0.85:
                        break
                elif time.monotonic() - started_at > 14.0:
                    return 
        if not speech_started or not frames:
            return ""

        audio = np.concatenate(frames).astype(np.int16).tobytes()
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(audio)
        wav_bytes = wav_buffer.getvalue()

        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        if groq_key:
            try:
                from openai import OpenAI
                client = OpenAI(
                    api_key=groq_key, base_url="https://api.groq.com/openai/v1",
                    timeout=20.0, max_retries=0,
                )
                transcript = client.audio.transcriptions.create(
                    model=os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo"),
                    file=("aura_command.wav", wav_bytes, "audio/wav"),
                    language=os.getenv("AURA_SPEECH_LANGUAGE", "en"),
                )
                recognised = str(getattr(transcript, "text", "") or "").strip()
                if recognised:
                    print("You:", recognised)
                    return recognised
            except Exception as error:
                print(f"[AURA GROQ TRANSCRIPTION FALLBACK] {type(error).__name__}: {error}")

        recognizer = sr.Recognizer()
        audio_data = sr.AudioData(audio, sample_rate, 2)
        recognised = recognizer.recognize_google(
            audio_data, language=os.getenv("AURA_GOOGLE_LANGUAGE", "en-IN")
        )
        print("You:", recognised)
        return recognised
    except sr.UnknownValueError:
        # Unclear audio is silence for the conversation loop, not user text.
        return 
    except sr.RequestError as error:
        return f"Speech recognition service error: {error}"
    except Exception as error:
        return f"Microphone error: {error}"


def change_model(model_name):
    import ai_router
    result = ai_router.set_model_mode(model_name)
    global MODEL_MODE
    if str(model_name or "").strip().lower() in ("fast", "advanced"):
        MODEL_MODE = str(model_name).strip().lower()
    return result


def change_mode(new_mode):
    global MODE
    new_mode = str(new_mode or "").strip().lower()
    if new_mode not in ("text", "voice", "hybrid"):
        return "Choose text, voice or hybrid mode."
    MODE = new_mode
    return f"AURA interaction mode changed to {MODE}."


def set_provider(provider_name):
    import ai_router
    return ai_router.set_provider(provider_name)


def get_provider_status():
    import ai_router
    return ai_router.provider_status()


def handle_command(user_text):
    text = str(user_text or "").strip()
    lower = text.lower()
    if not text:
        return ""
    if lower in ("/help", "help", "commands"):
        return """AURA COMMANDS
/provider auto | gemini | groq | openrouter
/providers
/model fast | advanced
/mode text | voice | hybrid
/voices
/voice jarvis | luffy | male | female | indian-male | indian-female
/time | /date | /computer
remember <fact> | memories | forget memories
note <text> | notes
task <text> | tasks | complete <id>
calculate <math>
search <query>
open <website> | app <name>
/help | /exit
"""
    if lower.startswith("/provider "):
        return set_provider(text[10:].strip())
    if lower == "/providers":
        return get_provider_status()
    if lower.startswith("/model "):
        return change_model(text[7:].strip())
    if lower.startswith("/mode "):
        return change_mode(text[6:].strip())
    if lower == "/voices":
        return list_voice_profiles()
    if lower.startswith("/voice "):
        return set_voice(text[7:].strip())
    if lower in ("/time", "time", "what time is it"):
        return datetime.datetime.now().strftime("The time is %I:%M %p.")
    if lower in ("/date", "date", "what is the date"):
        return datetime.datetime.now().strftime("Today is %A, %d %B %Y.")
    if lower in ("/computer", "computer info", "system information"):
        return computer_info()
    if lower.startswith("remember that "):
        return remember(text[14:].strip())
    if lower.startswith("remember "):
        return remember(text[9:].strip())
    if lower in ("memories", "recall memories", "show memories"):
        return recall_memories()
    if lower == "forget memories":
        return forget_memories()
    if lower.startswith("note "):
        return add_note(text[5:].strip())
    if lower.startswith("add note "):
        return add_note(text[9:].strip())
    if lower in ("notes", "show notes", "list notes"):
        return show_notes()
    if lower.startswith("task "):
        return add_task(text[5:].strip())
    if lower.startswith("add task "):
        return add_task(text[9:].strip())
    if lower in ("tasks", "show tasks", "list tasks"):
        return show_tasks()
    match = re.match(r"^(?:complete task|complete)\s+(\d+)$", lower)
    if match:
        return complete_task(match.group(1))
    if lower.startswith("calculate "):
        return safe_calculate(text[10:].strip())
    if lower.startswith("what is "):
        possible_math = text[8:].strip()
        if re.fullmatch(r"[0-9\s.+*/()%\-]+", possible_math):
            return safe_calculate(possible_math)
    if lower.startswith("search for "):
        return search_web(text[11:].strip())
    if lower.startswith("search "):
        return search_web(text[7:].strip())
    if lower.startswith("open website "):
        return open_website(text[13:].strip())
    if lower.startswith("open "):
        target = text[5:].strip()
        if target.lower() in WEBSITES:
            return open_website(target)
        if target.lower() in APPLICATIONS:
            return open_application(target)
    if lower.startswith("app "):
        return open_application(text[4:].strip())
    return None


def ask_aura(question):
    question = str(question or "").strip()
    if not question:
        return "Please tell me what you need."
    try:
        from agent import run_agent
        return str(run_agent(question, conversation_history[-MAX_HISTORY:]))
    except Exception as error:
        print("[AURA AGENT ERROR]", type(error).__name__, error)
        return f"AURA agent error: {type(error).__name__}: {error}"


def process_command(user_text, speak_response=None):
    user_text = str(user_text or "").strip()
    if not user_text:
        return ""
    if user_text.lower() in ("bye", "goodbye", "/exit", "exit"):
        answer = "Goodbye! AURA is shutting down."
        if MODE in ("voice", "hybrid") if speak_response is None else bool(speak_response):
            speak(answer)
        return answer

    save_conversation("user", user_text)
    conversation_history.append({"role": "user", "content": user_text})
    command_result = handle_command(user_text)
    answer = str(command_result) if command_result is not None else ask_aura(user_text)
    conversation_history.append({"role": "assistant", "content": answer})
    del conversation_history[:-MAX_HISTORY]
    save_conversation("assistant", answer)
    print("\nAURA:", answer)
    should_speak = (MODE in ("voice", "hybrid")) if speak_response is None else bool(speak_response)
    if should_speak:
        speak(answer)
    return answer


def main():
    initialise_database()
    print("=" * 55)
    print("AURA PERSONAL AI ASSISTANT")
    print("DEVELOPED BY ASHIQUE ALI")
    print("FOUNDER & CREATOR OF AURA")
    print("=" * 55)
    print("AURA is online.")
    print("AI model tier:", MODEL_MODE, "(cloud)")
    print("Mode:", MODE)
    print("Voice:", ACTIVE_VOICE_PROFILE, "(saved preference)")
    print("Type /help for commands.\n")
    while True:
        try:
            if MODE == "voice":
                user_message = listen()
                if not user_message or user_message.lower().startswith(
                    ("microphone error", "speech recognition", "i couldn't")
                ):
                    print("AURA:", user_message)
                    continue
            else:
                user_message = input("You: ").strip()
            if user_message.lower() in ("bye", "goodbye", "/exit", "exit"):
                print("AURA: Goodbye!")
                break
            if user_message:
                process_command(user_message)
        except KeyboardInterrupt:
            print("\nAURA: Goodbye!")
            break
        except Exception as error:
            print("[AURA ERROR]", type(error).__name__, error)


# Initialise database and restore the saved voice when imported by the GUI.
initialise_database()

if __name__ == "__main__":
    main()
