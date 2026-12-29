import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta

import requests
from flask import Flask, jsonify, render_template, request

from config import Config

app = Flask(__name__)
app.config.from_object(Config)

LEVELS = {"Beginner", "Intermediate", "Advanced"}
SCENARIOS = {
    "Introducing yourself",
    "Talking with friends",
    "Job interviews",
    "College conversations",
    "Shopping",
    "Travelling",
    "Ordering food at a restaurant",
    "Talking with strangers",
    "Workplace communication",
    "Group discussions",
}
SYSTEM_PROMPT = """You are SpeakSmart, a friendly and professional English-speaking tutor.
Help students improve real-world English communication with simple, kind, concise guidance.
Never embarrass the learner. Adapt to their selected level. Encourage longer answers and ask a relevant follow-up question.
For every student message, respond as valid JSON only, with these keys:
{"reply":"natural conversational response and a follow-up question","corrected":"corrected sentence, or the original if already correct","improved":"a natural alternative if useful, otherwise empty","explanation":"short, kind explanation of the main correction, or a brief positive note if correct","rule":"grammar rule, or empty if not needed","example":"one practical example, or empty if not needed","vocabulary":{"word":"one useful word","meaning":"simple definition","example":"example sentence"}}
Do not include markdown fences. Do not translate to Tamil unless requested. Keep explanations brief."""

CHALLENGES = [
    ("five-sentences", "Write five sentences", "Write five original sentences about a topic you enjoy."),
    ("five-words", "Learn five new words", "Explore a vocabulary set and save five useful words."),
    ("conversation", "Complete a conversation", "Send at least three messages in an AI conversation."),
    ("grammar", "Correct five grammar mistakes", "Practice improving five sentences with the grammar coach."),
    ("describe-day", "Describe your day", "Write a short paragraph describing your day in English."),
]


def get_db():
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE_PATH"])), exist_ok=True)
    connection = sqlite3.connect(app.config["DATABASE_PATH"])
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def db_connection():
    connection = get_db()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    with db_connection() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                level TEXT NOT NULL DEFAULT 'Beginner'
            );
            INSERT OR IGNORE INTO settings (id, level) VALUES (1, 'Beginner');
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT 'New conversation',
                scenario TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                feedback TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS saved_words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT NOT NULL UNIQUE COLLATE NOCASE,
                meaning TEXT NOT NULL,
                tamil_meaning TEXT NOT NULL DEFAULT '',
                example TEXT NOT NULL DEFAULT '',
                synonyms TEXT NOT NULL DEFAULT '[]',
                antonyms TEXT NOT NULL DEFAULT '[]',
                difficulty TEXT NOT NULL DEFAULT 'Intermediate',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS practice_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS challenge_completions (
                challenge_id TEXT NOT NULL,
                day TEXT NOT NULL,
                completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (challenge_id, day)
            );
            """
        )


def api_error(message, status=400):
    return jsonify({"error": message}), status


def request_json():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None
    return payload


def get_level(db):
    row = db.execute("SELECT level FROM settings WHERE id = 1").fetchone()
    return row["level"] if row else "Beginner"


def record_event(kind):
    with db_connection() as db:
        db.execute("INSERT INTO practice_events (kind) VALUES (?)", (kind,))


def call_gemini(
    prompt,
    history=None,
    expect_json=True,
    system_prompt=SYSTEM_PROMPT,
    max_output_tokens=1200,
):
    api_key = app.config["GEMINI_API_KEY"]
    if not api_key:
        raise RuntimeError("AI is not configured. Add GEMINI_API_KEY to your .env file and restart the app.")

    contents = []
    for item in history or []:
        role = "model" if item["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": item["content"]}]})
    contents.append({"role": "user", "parts": [{"text": prompt}]})
    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": max_output_tokens,
        },
    }
    if expect_json:
        body["generationConfig"]["responseMimeType"] = "application/json"
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{app.config['GEMINI_MODEL']}:generateContent"
    )
    try:
        response = requests.post(
            url,
            headers={"x-goog-api-key": api_key},
            json=body,
            timeout=65,
        )
        response.raise_for_status()
    except requests.Timeout as exc:
        raise RuntimeError("The AI service took too long to respond. Please try again.") from exc
    except requests.RequestException as exc:
        detail = "The AI service is temporarily unavailable."
        if exc.response is not None and exc.response.status_code in (400, 401, 403):
            detail = "The AI request was rejected. Check your Gemini API key and model configuration."
        elif exc.response is not None and exc.response.status_code == 404:
            detail = "The configured Gemini model is unavailable. Update GEMINI_MODEL in your .env file."
        elif exc.response is not None and exc.response.status_code == 429:
            detail = "The Gemini API quota or rate limit was reached. Please try again later."
        raise RuntimeError(detail) from exc
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError("The AI returned an unreadable response. Please try again.") from exc

    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("The AI returned an empty response. Please try again.") from exc
    if not expect_json:
        return text
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeError("The AI response could not be read. Please try again.") from exc


def validate_text(value, field="message"):
    if not isinstance(value, str) or not value.strip():
        return None, f"Please enter a {field}."
    value = value.strip()
    if len(value) > app.config["MAX_MESSAGE_LENGTH"]:
        return None, f"Please keep your {field} under {app.config['MAX_MESSAGE_LENGTH']} characters."
    return value, None


def create_conversation(db, scenario=""):
    cursor = db.execute(
        "INSERT INTO conversations (title, scenario) VALUES (?, ?)",
        ("New conversation", scenario),
    )
    return cursor.lastrowid


def parse_ai_feedback(result, original):
    if not isinstance(result, dict):
        raise RuntimeError("The AI response had an unexpected format. Please try again.")
    feedback = {
        "reply": str(result.get("reply", "")).strip(),
        "corrected": str(result.get("corrected", original)).strip(),
        "improved": str(result.get("improved", "")).strip(),
        "explanation": str(result.get("explanation", "")).strip(),
        "rule": str(result.get("rule", "")).strip(),
        "example": str(result.get("example", "")).strip(),
        "vocabulary": result.get("vocabulary", {}),
    }
    if not feedback["reply"]:
        raise RuntimeError("The AI returned an incomplete response. Please try again.")
    return feedback


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/progress")
def progress():
    with db_connection() as db:
        conversations = db.execute("SELECT COUNT(*) AS n FROM conversations").fetchone()["n"]
        messages = db.execute(
            "SELECT COUNT(*) AS n FROM messages WHERE role = 'user'"
        ).fetchone()["n"]
        chat_corrections = db.execute(
            "SELECT COUNT(*) AS n FROM messages WHERE role = 'assistant' AND json_extract(feedback, '$.corrected') != json_extract(feedback, '$.original')"
        ).fetchone()["n"]
        grammar_corrections = db.execute(
            "SELECT COUNT(*) AS n FROM practice_events WHERE kind = 'grammar_correction'"
        ).fetchone()["n"]
        words = db.execute("SELECT COUNT(*) AS n FROM saved_words").fetchone()["n"]
        active_days = db.execute(
            "SELECT DISTINCT date(created_at) AS day FROM practice_events ORDER BY day DESC LIMIT 60"
        ).fetchall()
        day_set = {row["day"] for row in active_days}
        streak, cursor_day = 0, date.today()
        if cursor_day.isoformat() not in day_set:
            cursor_day -= timedelta(days=1)
        while cursor_day.isoformat() in day_set:
            streak += 1
            cursor_day -= timedelta(days=1)
        completed = db.execute(
            "SELECT COUNT(*) AS n FROM challenge_completions WHERE day = ?",
            (date.today().isoformat(),),
        ).fetchone()["n"]
        level = get_level(db)
    return jsonify(
        {
            "conversations": conversations,
            "messages": messages,
            "corrections": chat_corrections + grammar_corrections,
            "words": words,
            "streak": streak,
            "completion": round(completed / len(CHALLENGES) * 100),
            "level": level,
        }
    )


@app.get("/api/history")
def history():
    with db_connection() as db:
        conversations = db.execute(
            "SELECT id, title, scenario, created_at FROM conversations ORDER BY id DESC LIMIT 30"
        ).fetchall()
        selected_id = request.args.get("conversation_id", type=int)
        if selected_id is None and conversations:
            selected_id = conversations[0]["id"]
        items = []
        if selected_id:
            items = db.execute(
                "SELECT role, content, feedback, created_at FROM messages WHERE conversation_id = ? ORDER BY id",
                (selected_id,),
            ).fetchall()
    return jsonify(
        {
            "conversations": [dict(row) for row in conversations],
            "conversation_id": selected_id,
            "messages": [
                {
                    "role": row["role"],
                    "content": row["content"],
                    "feedback": json.loads(row["feedback"]),
                    "created_at": row["created_at"],
                }
                for row in items
            ],
        }
    )


@app.post("/api/chat")
@app.post("/api/conversation")
def chat():
    payload = request_json()
    if payload is None:
        return api_error("Send a valid JSON request.")
    message, error = validate_text(payload.get("message"))
    if error:
        return api_error(error)
    conversation_id = payload.get("conversation_id")
    if conversation_id is not None and (type(conversation_id) is not int or conversation_id < 1):
        return api_error("Invalid conversation ID.")
    scenario = str(payload.get("scenario", "")).strip()
    if scenario and scenario not in SCENARIOS:
        return api_error("Choose a valid conversation scenario.")
    with db_connection() as db:
        if conversation_id:
            exists = db.execute(
                "SELECT id FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if not exists:
                return api_error("Conversation not found.", 404)
        history_items = db.execute(
            "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT 12",
            (conversation_id,),
        ).fetchall() if conversation_id else []
        level = get_level(db)
    prompt = (
        f"Student English level: {level}. "
        f"Scenario: {scenario or 'open conversation'}. "
        "Respond naturally in character for the scenario, and include the requested feedback in your JSON. "
        f"Student message: {message}"
    )
    try:
        result = call_gemini(prompt, list(reversed(history_items)))
        feedback = parse_ai_feedback(result, message)
    except RuntimeError as exc:
        return api_error(str(exc), 503)
    with db_connection() as db:
        if not conversation_id:
            conversation_id = create_conversation(db, scenario)
        db.execute(
            "INSERT INTO messages (conversation_id, role, content, feedback) VALUES (?, 'user', ?, ?)",
            (conversation_id, message, json.dumps({"original": message})),
        )
        db.execute(
            "INSERT INTO messages (conversation_id, role, content, feedback) VALUES (?, 'assistant', ?, ?)",
            (conversation_id, feedback["reply"], json.dumps({**feedback, "original": message})),
        )
        if db.execute(
            "SELECT COUNT(*) AS n FROM messages WHERE conversation_id = ?", (conversation_id,)
        ).fetchone()["n"] == 2:
            title = " ".join(message.split()[:6])
            db.execute("UPDATE conversations SET title = ? WHERE id = ?", (title, conversation_id))
        db.execute("UPDATE conversations SET scenario = ? WHERE id = ?", (scenario, conversation_id))
    record_event("chat")
    return jsonify({"conversation_id": conversation_id, "feedback": feedback})


@app.post("/api/grammar")
def grammar():
    return structured_tool(
        "Analyze the learner's sentence. Return JSON with keys corrected, explanation, rule, example, improved. Be kind and concise.",
        "grammar",
    )


@app.post("/api/improve-sentence")
def improve_sentence():
    return structured_tool(
        "Improve the learner's sentence. Return JSON with keys corrected, natural, professional, explanation. Preserve the intended meaning and be concise.",
        "improve",
    )


def structured_tool(instruction, event_kind):
    payload = request_json()
    if payload is None:
        return api_error("Send a valid JSON request.")
    text, error = validate_text(payload.get("sentence"), "sentence")
    if error:
        return api_error(error)
    with db_connection() as db:
        level = get_level(db)
    try:
        result = call_gemini(
            f"Student level: {level}. {instruction}\nSentence: {text}",
            system_prompt=instruction,
        )
    except RuntimeError as exc:
        return api_error(str(exc), 503)
    if not isinstance(result, dict):
        return api_error("The AI response had an unexpected format.", 503)
    result["original"] = text
    if event_kind == "grammar" and str(result.get("corrected", text)).strip() != text:
        record_event("grammar_correction")
    record_event(event_kind)
    return jsonify(result)


@app.post("/api/vocabulary")
def vocabulary():
    payload = request_json()
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return api_error("Send a valid JSON request.")
    topic = str(payload.get("topic", "everyday communication")).strip()[:100]
    with db_connection() as db:
        level = get_level(db)
    try:
        result = call_gemini(
            f"Create today's word of the day plus 4 related useful English vocabulary words "
            f"for {level} learners about {topic}. Put the word of the day first. "
            "Return JSON with key words, an array of objects each containing word, meaning, tamil_meaning "
            "(optional; leave empty), example, synonyms (array), antonyms (array), and difficulty.",
            system_prompt=(
                "You are a friendly English vocabulary tutor. Return valid JSON only, with one top-level "
                '"words" array of vocabulary objects. Each object must include string fields word, meaning, '
                "tamil_meaning, example, difficulty and arrays synonyms and antonyms. "
                "Use concise, learner-friendly definitions and practical examples."
            ),
            max_output_tokens=3000,
        )
    except RuntimeError as exc:
        return api_error(str(exc), 503)
    if not isinstance(result, dict) or not isinstance(result.get("words"), list):
        return api_error("The AI vocabulary response had an unexpected format.", 503)
    words = result["words"][:8]
    if any(
        not isinstance(item, dict)
        or not isinstance(item.get("word"), str)
        or not isinstance(item.get("meaning"), str)
        for item in words
    ):
        return api_error("The AI vocabulary response had an unexpected format.", 503)
    return jsonify({"words": words})


@app.post("/api/save-word")
def save_word():
    payload = request_json()
    if payload is None:
        return api_error("Send a valid JSON request.")
    word, error = validate_text(payload.get("word"), "word")
    if error:
        return api_error(error)
    meaning, error = validate_text(payload.get("meaning"), "meaning")
    if error:
        return api_error(error)
    if len(word) > 100 or len(meaning) > 500:
        return api_error("The word must be under 100 characters and its meaning under 500.")
    for field, limit in (("tamil_meaning", 200), ("example", 500), ("difficulty", 30)):
        value = payload.get(field, "")
        if not isinstance(value, str) or len(value) > limit:
            return api_error(f"{field.replace('_', ' ').capitalize()} must be text under {limit} characters.")
    for field in ("synonyms", "antonyms"):
        value = payload.get(field, [])
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            return api_error(f"{field.capitalize()} must be a list of words.")
    with db_connection() as db:
        db.execute(
            """INSERT INTO saved_words (word, meaning, tamil_meaning, example, synonyms, antonyms, difficulty)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(word) DO UPDATE SET meaning=excluded.meaning,
               tamil_meaning=excluded.tamil_meaning, example=excluded.example,
               synonyms=excluded.synonyms, antonyms=excluded.antonyms, difficulty=excluded.difficulty""",
            (
                word[:100],
                meaning[:500],
                str(payload.get("tamil_meaning", ""))[:200],
                str(payload.get("example", ""))[:500],
                json.dumps(payload.get("synonyms", [])[:10]),
                json.dumps(payload.get("antonyms", [])[:10]),
                str(payload.get("difficulty", "Intermediate"))[:30],
            ),
        )
    record_event("vocabulary")
    return jsonify({"saved": True})


@app.get("/api/vocabulary")
def saved_vocabulary():
    with db_connection() as db:
        words = db.execute("SELECT * FROM saved_words ORDER BY id DESC LIMIT 100").fetchall()
    return jsonify(
        {
            "words": [
                {
                    **dict(row),
                    "synonyms": json.loads(row["synonyms"]),
                    "antonyms": json.loads(row["antonyms"]),
                }
                for row in words
            ]
        }
    )


@app.get("/api/challenges")
def challenges():
    today = date.today().isoformat()
    with db_connection() as db:
        completed = {
            row["challenge_id"]
            for row in db.execute(
                "SELECT challenge_id FROM challenge_completions WHERE day = ?", (today,)
            )
        }
    return jsonify(
        {
            "challenges": [
                {
                    "id": challenge_id,
                    "title": title,
                    "description": description,
                    "completed": challenge_id in completed,
                }
                for challenge_id, title, description in CHALLENGES
            ]
        }
    )


@app.post("/api/challenges/<challenge_id>/complete")
def complete_challenge(challenge_id):
    if challenge_id not in {item[0] for item in CHALLENGES}:
        return api_error("Challenge not found.", 404)
    with db_connection() as db:
        db.execute(
            "INSERT OR IGNORE INTO challenge_completions (challenge_id, day) VALUES (?, ?)",
            (challenge_id, date.today().isoformat()),
        )
    record_event("challenge")
    return jsonify({"completed": True})


@app.get("/api/settings")
def settings():
    with db_connection() as db:
        return jsonify({"level": get_level(db)})


@app.post("/api/settings")
def update_settings():
    payload = request_json()
    if payload is None or payload.get("level") not in LEVELS:
        return api_error("Choose Beginner, Intermediate, or Advanced.")
    with db_connection() as db:
        db.execute("UPDATE settings SET level = ? WHERE id = 1", (payload["level"],))
    return jsonify({"level": payload["level"]})


with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
