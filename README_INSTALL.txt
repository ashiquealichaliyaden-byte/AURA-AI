AURA CLOUD-ONLY HANDS-FREE EDITION
Developed by Ashique Ali

WHAT CHANGED
- Removed Ollama completely from AI routing and document summaries.
- BRAIN selects AUTO, GROQ, GEMINI or OPENROUTER. AUTO tries configured cloud providers only.
- AI MODEL selects FAST (CLOUD) or ADVANCED (CLOUD); each provider can use separate model IDs.
- Hybrid and Voice modes automatically start the offline Hey Jarvis listener.
- After wake: AURA says “At your service, sir”, records until you stop speaking, transcribes, answers and speaks the reply.
- Groq Whisper transcription is used when GROQ_API_KEY is configured; Google Speech Recognition is the fallback.
- Closing the window minimises AURA to the system tray; the listener remains active.
- Tray menu can reopen AURA, pause/resume Hey Jarvis, enable/disable Windows startup, or exit.
- Text mode remains available and does not auto-start the wake listener.
- Existing memory database and existing .env API keys are not included in this update ZIP and must be kept.

INSTALL / REPLACE
1. Close the old AURA app completely (use Exit, not just the X).
2. Back up D:\AURA first.
3. Extract this ZIP into D:\AURA and overwrite the matching .py/.bat/.txt files.
4. IMPORTANT: Keep your existing .env and aura_memory.db. Do not replace them.
5. Run setup.bat once. It uses your existing aura_env when present and installs the tray dependency and project requirements. It also downloads/checks the Hey Jarvis model.
6. Run run_aura.bat.
7. In HYBRID or VOICE mode, wake listening starts automatically. Say “Hey Jarvis”.
8. Press the X to hide AURA to the system tray. Use the tray icon to reopen, pause listening, enable Windows startup, or exit.

EXISTING .ENV COMPATIBILITY
Your existing GROQ_API_KEY, GEMINI_API_KEY and OPENROUTER_API_KEY are read automatically.
Existing GROQ_MODEL / GEMINI_MODEL / OPENROUTER_MODEL values are accepted as fallbacks. Optional model-specific settings are GROQ_MODEL_FAST, GROQ_MODEL_ADVANCED, GEMINI_MODEL_FAST, GEMINI_MODEL_ADVANCED, OPENROUTER_MODEL_FAST and OPENROUTER_MODEL_ADVANCED.
The earlier placeholder GEMINI_MODEL=gemini-3.8-flash is ignored; the current default is gemini-2.5-flash unless a model-specific value is set.

VOICE / PRIVACY
- Hey Jarvis detection runs locally on this PC.
- The command audio is sent to Groq Whisper when a Groq key is configured, otherwise to Google Speech Recognition.
- Cloud AI providers receive the text prompt and relevant conversation context.
- To pause listening, use the JARVIS WAKE button or tray menu. To stop AURA entirely, choose Exit AURA in the tray menu.
- Neural voice playback requires internet; Windows SAPI5 fallback is retained.

PROVIDER NOTES
- AUTO only tries providers for which an API key is configured; it never calls a local model.
- Free-tier quotas, supported model names and availability are controlled by each provider and can change.
- If a model ID is unavailable for your account, set a supported model in .env. Keep API keys private.

TROUBLESHOOTING
- If the microphone is not detected, run: python mic_test.py (if you have kept that test file).
- To see a Python traceback, activate aura_env and run: python gui.py
- If the tray is unavailable, the window falls back to taskbar minimisation; install requirements with setup.bat.
