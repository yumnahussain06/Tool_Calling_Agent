import os
import re
from urllib.parse import urlparse
from serpapi import GoogleSearch
from google import genai
from google.genai import types

TRANSCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transcripts")

# Domains we consider valid YouTube URLs.
ALLOWED_YOUTUBE_DOMAINS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be",
}


def video_search_tool(query: str) -> str:
    """Searches YouTube for a video based on a query and returns the URL of the top result.

    Args:
        query: The search term or topic (e.g., 'Python tool calling tutorial').

        Finds a single YouTube video URL for a given search topic.
         Use this FIRST when a user asks to find a video.
    """
    serpapi_key = os.getenv("SERPAPI_API_KEY")
    if not serpapi_key:
        return "ERROR: SerpApi key is missing from environment variables."

    params = {
        "engine": "youtube",
        "search_query": query,
        "api_key": serpapi_key
    }

    try:
        search = GoogleSearch(params)
        results = search.get_dict()

        # Check for API-level errors
        if "error" in results:
            return f"ERROR: SerpApi returned an error -> {results['error']}"

        video_results = results.get("video_results", [])
        if video_results:
            top_link = video_results[0].get("link")
            if top_link:
                return top_link
            return "ERROR: Top search result did not contain a valid URL."

        return "ERROR: No video results were found for this query."

    except Exception as e:
        return f"ERROR: Failed during video search -> {str(e)}"


def _is_valid_youtube_url(video_url: str) -> bool:
    try:
        parsed = urlparse(video_url)
    except Exception:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    return parsed.netloc.lower() in ALLOWED_YOUTUBE_DOMAINS


def _sanitize_filename(filename: str) -> str:
    # Drop any directory parts (../, /, \) — keep only the base name.
    base = os.path.basename(filename.strip().replace(" ", "_"))
    # Allow only a safe character set.
    base = re.sub(r"[^A-Za-z0-9_\-.]", "", base)
    if not base or base in (".", ".."):
        base = "transcript"
    if not base.endswith(".txt"):
        base += ".txt"
    return base


def transcription_tool(video_url: str, filename: str = "transcript.txt") -> str:
    """Transcribes a public YouTube video directly from its URL using Gemini's multimodal audio/video
    capability and saves the transcript into a text file.

    Args:
        video_url: The full YouTube video URL (e.g., 'https://www.youtube.com/watch?v=...').
        filename: The output filename to save the transcript. Defaults to 'transcript.txt'.
    """
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        return "ERROR: Gemini API key is missing from environment variables."

    if not _is_valid_youtube_url(video_url):
        return f"ERROR: Invalid or non-YouTube URL provided: '{video_url}'"

    client = genai.Client(api_key=gemini_key)
    prompt = "Provide a comprehensive and verbatim transcript of the spoken audio in this video, including section timestamps."

    try:
        # Pass YouTube URL directly to Gemini Flash
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=types.Content(
                parts=[
                    types.Part(file_data=types.FileData(file_uri=video_url)),
                    types.Part(text=prompt)
                ]
            )
        )

        if not response.text:
            return "ERROR: Gemini processed the request but returned no transcription text."

        # FIX: sanitize against path traversal and write into a dedicated,
        # confined directory instead of the current working directory.
        safe_filename = _sanitize_filename(filename)
        os.makedirs(TRANSCRIPTS_DIR, exist_ok=True)
        save_path = os.path.join(TRANSCRIPTS_DIR, safe_filename)

        # Belt-and-suspenders: confirm the resolved path really is inside
        # TRANSCRIPTS_DIR before writing.
        if os.path.commonpath([os.path.abspath(save_path), TRANSCRIPTS_DIR]) != TRANSCRIPTS_DIR:
            return "ERROR: Resolved file path escaped the transcripts directory."

        with open(save_path, "w", encoding="utf-8") as f:
            f.write(f"Source URL: {video_url}\n\n")
            f.write(response.text)

        return f"SUCCESS:{safe_filename}:{response.text}"

    except Exception as e:
        return f"ERROR: Failed during video transcription -> {str(e)}"

# Export list of available tools
TOOLS_LIST = [video_search_tool, transcription_tool]