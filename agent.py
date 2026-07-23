import os
from google import genai
from google.genai import types
from tools import video_search_tool, transcription_tool, TOOLS_LIST

TOOL_MAP = {
    "video_search_tool": video_search_tool,
    "transcription_tool": transcription_tool
}

def run_agent(prompt: str, chat_history: list = None, status_callback=None) -> str:
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        return "ERROR: GEMINI_API_KEY is missing from environment variables."

    client = genai.Client(api_key=gemini_key)

    # 1. Initialize message list with previous conversation history
    messages = []
    if chat_history:
        for msg in chat_history:
            role = "user" if msg["role"] == "user" else "model"
            messages.append(types.Content(
                role=role,
                parts=[types.Part(text=msg["content"])]
            ))

    # 2. Append the current user input
    messages.append(types.Content(role="user", parts=[types.Part(text=prompt)]))

    # Guard counters...
    MAX_TURNS = 6  
    turn_count = 0

    executed_calls = set()

    while turn_count < MAX_TURNS:
        turn_count += 1

        try:
            response = client.models.generate_content(
                model="gemini-3.6-flash",
                contents=messages,
                config=types.GenerateContentConfig(
                    tools=TOOLS_LIST,
                    temperature=0.2,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(
                        disable=True
                    )
                )
            )
        except Exception as e:
            print(f"[DEBUG] generate_content failed on turn {turn_count}: {repr(e)}")
            error_str = str(e)
            if "RESOURCE_EXHAUSTED" in error_str or "429" in error_str:
                return (
                    "I've hit the daily free-tier quota for the Gemini API "
                    "(20 requests/day per model). Please try again later, "
                    "or use a Gemini API key with billing enabled for higher limits."
                )
            return f"Sorry, I hit an error talking to Gemini: {e}"

        if not response.candidates:
            return "ERROR: Gemini returned no candidates (the response may have been blocked)."

        if response.function_calls:
            messages.append(response.candidates[0].content)

            for call in response.function_calls:
                func_name = call.name
                func_args = call.args or {}

                # Check for duplicate function calls 
                call_signature = f"{func_name}:{str(sorted(func_args.items()))}"
                if call_signature in executed_calls:
                    print(f"Blocked duplicate tool call: {call_signature}")
                    return "I already searched for this query with these parameters and couldn't process further. Stopping to save API usage."

                executed_calls.add(call_signature)

                if status_callback:
                    status_callback("started", func_name, func_args)

                # Execute tool
                if func_name in TOOL_MAP:
                    try:
                        result = TOOL_MAP[func_name](**func_args)
                    except Exception as e:
                        result = f"ERROR: Tool '{func_name}' raised an exception -> {e}"
                else:
                    result = f"ERROR: Tool '{func_name}' not found."

                if str(result).startswith("ERROR:"):
                    if status_callback:
                        status_callback("failed", func_name, result)
                    return f"Stopped agent due to error: {result}"

                if status_callback:
                    status_callback("completed", func_name, result)

                messages.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_function_response(
                                name=func_name,
                                response={"result": result}
                            )
                        ]
                    )
                )
        else:
            # Model finished naturally
            return response.text or "Completed without text response."

    return "Safety Limit Reached: Stopped agent to prevent infinite loops and credit drain."