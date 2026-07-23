# AI Video Agent Chatbot

A Streamlit chatbot that searches YouTube, transcribes videos, and saves transcripts locally — powered by Gemini and SerpApi.

## Features
- **Search YouTube** for a video based on a text query
- **Transcribe** a video's spoken audio into English text with timestamps
- **Save & download** transcripts as `.txt` files
- Chat history persists during your session

## Requirements
- Python 3.10+
- A [Gemini API key](https://aistudio.google.com/apikey)
- A [SerpApi key](https://serpapi.com/)

## Setup

1. Clone the repo and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Create a `.env` file in the project root:
   ```
   GEMINI_API_KEY=your_gemini_api_key_here
   SERPAPI_API_KEY=your_serpapi_key_here
   ```

3. Run the app:
   ```bash
   streamlit run app.py
   ```

4. Open the local URL Streamlit prints (usually `http://localhost:8501`).

## Usage
Type a request in the chat box, for example:
- "Find a video about tool calling with Gemini"
- "Transcribe this video: https://youtube.com/watch?v=..."

Saved transcripts appear in an expandable preview with a download button.

## Project Structure
```
.
├── app.py           # Streamlit UI
├── agent.py         # Agent loop (calls Gemini, routes tool calls)
├── tools.py         # Tool implementations (search, transcription)
├── requirements.txt
└── transcripts/     # Saved transcript files (created automatically)
```

## Deployment (Streamlit Cloud)
1. Push this repo to GitHub.
2. Create a new app on [Streamlit Cloud](https://streamlit.io/cloud) pointing to `app.py`.
3. Add `GEMINI_API_KEY` and `SERPAPI_API_KEY` as **Secrets** in the app settings (instead of a `.env` file).

## Notes
- Server-side storage is ephemeral on most hosting platforms — use the download button to keep a permanent copy of a transcript.
- Transcription can take a few minutes for longer videos.
- **Free-tier Gemini API keys are limited to 20 requests/day per model.** If you see a `429 RESOURCE_EXHAUSTED` error, it means that daily quota has been hit — this is a Google-imposed limit, not an app bug. It resets after 24 hours, or you can enable billing on your Google AI Studio project for higher limits.