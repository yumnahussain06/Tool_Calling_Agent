import os
import streamlit as st
from dotenv import load_dotenv
from agent import run_agent
from pathlib import Path

# Load environment variables from .env file
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path = env_path)

st.set_page_config(
    page_title="AI Video Agent Chat", 
    layout="wide"
)

# ==========================================
# 1. INITIALIZE CHAT HISTORY IN SESSION STATE
# ==========================================
if "messages" not in st.session_state:
    st.session_state.messages = []

# ==========================================
# 2. SIDEBAR: DETAILS & CLEAR CHAT
# ==========================================
with st.sidebar:
    st.title("AI Video Agent")
    st.markdown("This chatbot automates video searching, transcription, and local knowledge base storage.")
    
    st.markdown("---")
    st.markdown("### Capabilities")
    st.markdown("""
    - **Search YouTube:** Finds top video links via SerpApi.
    - **Multimodal Transcription:** Extracts full transcripts with timestamps via Gemini.
    - **Local Storage:** Saves transcripts directly to `.txt` files on your disk.
    """)
    
    st.markdown("---")
    if st.button("🗑️ Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# ==========================================
# 3. DISPLAY PAST CHAT HISTORY
# ==========================================
st.title("AI Video Agent Chatbot")

for i, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        if "transcript" in message:
            filename = message["transcript"]["filename"]
            text = message["transcript"]["text"]
            with st.expander(f"Preview Saved Transcript (`{filename}`)", expanded=False):
                # FIX: keys were based on filename alone, which collides if the
                # same video/filename is transcribed more than once in a session.
                # Including the message index guarantees uniqueness.
                st.text_area("Transcript Output", text, height=200, key=f"hist_{i}_{filename}")
                st.download_button(
                    label="Download File",
                    data=text,
                    file_name=filename,
                    mime="text/plain",
                    key=f"dl_{i}_{filename}"
                )

# ==========================================
# 4. CHAT INPUT & AGENT EXECUTION
# ==========================================
if prompt := st.chat_input("Ask me to search, transcribe, or save a YouTube video..."):
    
    # 4a. Display User Message
    st.chat_message("user").markdown(prompt)

    # 4b. Prepare Assistant Container
    with st.chat_message("assistant"):
        status_placeholder = st.empty()
        transcript_data = {}

        def ui_status_callback(event_type, func_name, data):
            if event_type == "started":
                status_placeholder.info(f"Running tool: `{func_name}`...")
            elif event_type == "completed":
                if func_name == "transcription_tool" and str(data).startswith("SUCCESS:"):
                    _, filename, text = data.split(":", 2)
                    transcript_data["filename"] = filename
                    transcript_data["text"] = text
                    status_placeholder.success(f" Saved transcript to `{filename}`")
                else:
                    status_placeholder.success(f" Completed `{func_name}` -> Found: `{data}`")
            elif event_type == "failed":
                status_placeholder.error(f" Tool `{func_name}` failed: {data}")

        
        with st.spinner("Agent is working..."):
            final_response = run_agent(
                prompt=prompt,
                chat_history=st.session_state.messages,  # <--- HISTORY PASSED HERE
                status_callback=ui_status_callback
            )

        status_placeholder.empty()
        st.markdown(final_response)

        if transcript_data:
            with st.expander(f"Preview Saved Transcript (`{transcript_data['filename']}`)", expanded=True):
                st.text_area("Transcript Output", transcript_data["text"], height=200)
                st.download_button(
                    label="Download File",
                    data=transcript_data["text"],
                    file_name=transcript_data["filename"],
                    mime="text/plain"
                )

        # 4c. Save message history AFTER getting the response
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        msg_payload = {"role": "assistant", "content": final_response}
        if transcript_data:
            msg_payload["transcript"] = transcript_data
            
        st.session_state.messages.append(msg_payload)