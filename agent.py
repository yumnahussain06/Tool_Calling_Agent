import os
from google import genai
from google.genai import types
from tools import video_search_tool, transcription_tool


MAX_SUMMARY_CHARS = 4000  # keep the transcript sent for summarization reasonable


def _summarize_transcript(client: "genai.Client", transcript_text: str, prior_context: str = "") -> str:
    """Makes one plain (tool-free) Gemini call to summarize the transcript.
    This step has no tools attached, so there's no AFC ambiguity here either -
    it's a single, simple text-in/text-out call.

    prior_context, if given, must only ever contain PAST SUMMARIES (never raw
    transcript text) - see how it's built in run_agent below."""
    context_block = f"For context, here is a summary of what was discussed earlier in this conversation:\n{prior_context}\n\n" if prior_context else ""
    prompt = (
        f"{context_block}"
        "Summarize the following video transcript in 3-5 concise sentences, "
        "in English, focusing on the main points:\n\n"
        f"{transcript_text[:MAX_SUMMARY_CHARS]}"
    )
    try:
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt,
        )
        return response.text or "(Could not generate a summary.)"
    except Exception as e:
        print(f"[DEBUG] Summarization failed: {repr(e)}")
        return "(Summary unavailable due to an error, but the full transcript was saved below.)"


def run_agent(prompt: str, chat_history: list = None, status_callback=None) -> str:
    query = (prompt or "").strip()
    if not query:
        return "Please tell me a topic, and I'll find, transcribe, and summarize a related YouTube video."

    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        return "ERROR: GEMINI_API_KEY is missing from environment variables."

    # --- STEP 1: Search YouTube. Every input is treated as a search topic. ---
    if status_callback:
        status_callback("started", "video_search_tool", {"query": query})

    video_url = video_search_tool(query=query)

    if str(video_url).startswith("ERROR:"):
        if status_callback:
            status_callback("failed", "video_search_tool", video_url)
        return f"I couldn't find a video for that topic: {video_url}"

    if status_callback:
        status_callback("completed", "video_search_tool", video_url)

    # --- STEP 2: Transcribe the found video 
    if status_callback:
        status_callback("started", "transcription_tool", {"video_url": video_url})

    tool_result = transcription_tool(video_url=video_url)

    if str(tool_result).startswith("ERROR:"):
        if status_callback:
            status_callback("failed", "transcription_tool", tool_result)
        return (
            f"I found a video ({video_url}) but couldn't transcribe it: {tool_result}"
        )

    if status_callback:
        status_callback("completed", "transcription_tool", tool_result)

    try:
        _, filename, transcript_text = tool_result.split(":", 2)
    except ValueError:
        # Defensive fallback in case the format is ever unexpected 
        filename = "transcript.txt"
        transcript_text = tool_result

    prior_context = ""
    if chat_history:
        past_summaries = [
            msg["content"] for msg in chat_history
            if msg.get("role") == "assistant"
        ]
        if past_summaries:
            prior_context = "\n---\n".join(past_summaries[-3:])  # last 3 replies is plenty

    # --- STEP 3: Summarize the transcript (plain LLM call, no tools). ---
    client = genai.Client(api_key=gemini_key)
    summary = _summarize_transcript(client, transcript_text, prior_context=prior_context)

    # --- STEP 4: Build the final, strictly-formatted reply. ---
    return (
        f"**Video URL:** {video_url}\n\n"
        f"**Summary:**\n{summary}\n\n"
        f"_Full English transcript saved to `{filename}` (see download below)._"
    )