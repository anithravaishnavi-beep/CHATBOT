import os
import tempfile
import unittest
from unittest.mock import patch

import app as app_module


class SpeakSmartApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_path = app_module.app.config["DATABASE_PATH"]
        self.original_key = app_module.app.config["GEMINI_API_KEY"]
        app_module.app.config["DATABASE_PATH"] = os.path.join(self.temp_dir.name, "test.db")
        app_module.app.config["GEMINI_API_KEY"] = ""
        app_module.init_db()
        app_module.app.config["TESTING"] = True
        self.client = app_module.app.test_client()

    def tearDown(self):
        app_module.app.config["DATABASE_PATH"] = self.original_path
        app_module.app.config["GEMINI_API_KEY"] = self.original_key
        self.temp_dir.cleanup()

    def test_dashboard_and_empty_progress_load(self):
        page = self.client.get("/")
        progress = self.client.get("/api/progress")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"SpeakSmart", page.data)
        self.assertEqual(progress.status_code, 200)
        self.assertEqual(progress.json["messages"], 0)
        self.assertEqual(progress.json["completion"], 0)

    def test_chat_persists_context_and_feedback(self):
        generated = {
            "reply": "That sounds lovely! What did you enjoy most?",
            "corrected": "She goes to school every day.",
            "improved": "She heads to school every day.",
            "explanation": "Use goes with she.",
            "rule": "Add s or es to most verbs after he, she, or it.",
            "example": "He reads every night.",
            "vocabulary": {"word": "routine", "meaning": "a regular way of doing things", "example": "Reading is part of her routine."},
        }
        with patch.object(app_module, "call_gemini", return_value=generated) as mocked:
            response = self.client.post("/api/chat", json={"message": "She go to school everyday."})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["feedback"]["corrected"], generated["corrected"])
        self.assertEqual(response.json["conversation_id"], 1)
        self.assertEqual(mocked.call_count, 1)
        history = self.client.get("/api/history").json
        self.assertEqual(len(history["messages"]), 2)
        self.assertEqual(history["messages"][1]["feedback"]["original"], "She go to school everyday.")
        self.assertEqual(self.client.get("/api/progress").json["corrections"], 1)

    def test_invalid_chat_is_rejected_without_calling_ai(self):
        with patch.object(app_module, "call_gemini") as mocked:
            response = self.client.post("/api/chat", json={"message": " "})
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json)
        mocked.assert_not_called()

    def test_grammar_tool_records_a_real_correction(self):
        result = {
            "corrected": "She goes to school every day.",
            "explanation": "Use goes with she.",
            "rule": "Use an s or es ending with she.",
            "example": "He reads every day.",
            "improved": "",
        }
        with patch.object(app_module, "call_gemini", return_value=result):
            response = self.client.post(
                "/api/grammar", json={"sentence": "She go to school everyday."}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/progress").json["corrections"], 1)

    def test_missing_api_key_is_reported_without_creating_a_conversation(self):
        response = self.client.post("/api/chat", json={"message": "Hello there"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("GEMINI_API_KEY", response.json["error"])
        self.assertEqual(self.client.get("/api/progress").json["conversations"], 0)

    def test_settings_saved_word_and_challenge_are_persistent(self):
        settings = self.client.post("/api/settings", json={"level": "Intermediate"})
        saved = self.client.post(
            "/api/save-word",
            json={"word": "curious", "meaning": "eager to learn", "example": "I'm curious about the new class."},
        )
        challenge = self.client.post("/api/challenges/five-sentences/complete", json={})
        self.assertEqual(settings.status_code, 200)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(challenge.status_code, 200)
        self.assertEqual(self.client.get("/api/settings").json["level"], "Intermediate")
        self.assertEqual(self.client.get("/api/vocabulary").json["words"][0]["word"], "curious")
        self.assertTrue(self.client.get("/api/challenges").json["challenges"][0]["completed"])


if __name__ == "__main__":
    unittest.main()
