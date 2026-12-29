# SpeakSmart

SpeakSmart is a responsive English-practice app built with Flask, SQLite, Bootstrap, and the Gemini API. It includes a context-aware tutor, grammar feedback, sentence rewrites, AI-generated vocabulary, role-play scenarios, daily challenges, progress tracking, and optional browser speech recognition and playback.

## Requirements

- Python 3.10 or later
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey)
- A current browser (Chrome or Edge is recommended for speech recognition)

## Set up on Windows

Open this folder in VS Code, then run these commands in the integrated terminal:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set `GEMINI_API_KEY` to your own key. Do not put the key in frontend code or commit `.env`. The default model is `gemini-3.6-flash`; set `GEMINI_MODEL` in `.env` if you want to use another model available to your API key.

Start the app:

```powershell
python app.py
```

Open the local address printed in the terminal (normally `http://127.0.0.1:5000`). The SQLite database is created automatically at `database/speaksmart.db` on first run. Practice history and preferences remain on this computer.

To run the automated checks:

```powershell
python -m unittest discover -s tests -v
```

## Features

- **AI conversation:** Natural tutor responses, conversation context, gentle corrections, level-aware explanations, and persistent chat history.
- **Grammar coach and sentence studio:** Ask Gemini to correct, explain, and rephrase a sentence.
- **Vocabulary builder:** Generate topical words with definitions, examples, synonyms, antonyms, and optional Tamil meanings; save useful words.
- **Role-play:** Start a conversation in one of ten everyday, study, or workplace scenarios.
- **Daily challenges and progress:** See today's challenge checklist, practice totals, saved vocabulary, current level, and streak.
- **Voice practice:** Use browser speech-to-text to draft a message, then send it when ready. Use the speaker controls to read tutor responses aloud. Speech features depend on browser support and microphone permission.

## API overview

- `POST /api/chat` and `POST /api/conversation`
- `POST /api/grammar`
- `POST /api/vocabulary` to generate words; `GET /api/vocabulary` to list saved words
- `POST /api/improve-sentence`
- `GET /api/progress` and `GET /api/history`
- `POST /api/save-word`
- `GET /api/challenges` and `POST /api/challenges/<id>/complete`
- `GET /api/settings` and `POST /api/settings`

AI endpoints return a clear service error if Gemini is not configured or unavailable. The application does not fall back to canned AI responses.

## Production notes

Set a strong random `SECRET_KEY`, keep `FLASK_DEBUG=false`, use HTTPS, and run Flask behind a production WSGI server and reverse proxy before exposing the app to a network. The included development server is intended for local practice.
