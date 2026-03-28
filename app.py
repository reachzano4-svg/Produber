import streamlit as st
import whisper
import asyncio
import edge_tts
import os
import re
import json
import datetime
from moviepy.editor import AudioFileClip, CompositeAudioClip

# --- Configuration ---
st.set_page_config(page_title="AI Dubber Pro", layout="wide")

# --- Model Loading (Cache ទុកកុំឱ្យ Load ច្រើនដង) ---
@st.cache_resource
def load_model():
    return whisper.load_model("base")

model = load_model()

# --- Functions ---
def format_time(seconds):
    td = datetime.timedelta(seconds=seconds)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{str(td).split('.')[0]},{ms:03d}"

def clean_srt(srt_text):
    content = re.sub(r'\[M\]|\[F\]|\[m\]|\[f\]', '', srt_text)
    return "\n".join([line.strip() for line in content.split('\n')])

async def generate_voice(text, voice, path):
    communicate = edge_tts.Communicate(text, voice, rate="+15%")
    await communicate.save(path)

# --- UI Layout ---
st.title("🎬 AI DUBBER PRO (Streamlit Version)")

tab1, tab2 = st.tabs(["🎙️ ១. ចាប់សំឡេង (STT)", "🚀 ២. ផលិត SRT & MP3"])

with tab1:
    audio_file = st.file_uploader("Upload Audio (MP3/WAV)", type=["mp3", "wav"])
    if st.button("🤖 ចាប់ផ្ដើម STT", type="primary"):
        if audio_file:
            with st.spinner("AI កំពុងស្ដាប់... សូមរង់ចាំ"):
                with open("temp_audio.mp3", "wb") as f:
                    f.write(audio_file.read())
                result = model.transcribe("temp_audio.mp3")
                srt_out = ""
                for i, seg in enumerate(result['segments'], 1):
                    srt_out += f"{i}\n{format_time(seg['start'])} --> {format_time(seg['end'])}\n{seg['text'].strip()}\n\n"
                st.session_state['orig_srt'] = srt_out
        else:
            st.error("សូម Upload File សិន!")

    orig_text = st.text_area("អត្ថបទដើម", value=st.session_state.get('orig_srt', ""), height=300)
    if orig_text:
        prompt = f"បកប្រែ Subtitle នេះជាខ្មែរ (រក្សា Timestamp, ប្រើ [M]/[F])៖\n\n{orig_text}"
        st.code(prompt, language="text")
        st.info("💡 Copy Prompt ខាងលើទៅដាក់ក្នុង Gemini")

with tab2:
    col1, col2 = st.columns([2, 1])
    
    with col1:
        kh_srt = st.text_area("Paste SRT ពី Gemini នៅទីនេះ (Scroll/កែបានសេរី)", 
                              value=st.session_state.get('kh_srt', ""), height=400)
        st.session_state['kh_srt'] = kh_srt

    with col2:
        st.markdown("### 🛠 ការកំណត់")
        v_mode = st.radio("ជ្រើសរើសសំឡេង", ["Mix [M]/[F]", "Sreymom (ស្រី)", "Piseth (ប្រុស)"])
        
        if st.button("📄 ផលិត SRT ស្អាត", use_container_width=True):
            clean_content = clean_srt(kh_srt)
            st.download_button("📥 ទាញយក SRT", clean_content, file_name="capcut.srt")

        if st.button("🎙️ ផលិត MP3 រួម", type="primary", use_container_width=True):
            if kh_srt:
                progress_bar = st.progress(0)
                temp_dir = "temp_wavs"
                if not os.path.exists(temp_dir): os.makedirs(temp_dir)
                
                pattern = r'(\d+)\n *(\d{1,2}:\d{2}:\d{2}[.,]\d{3}) *--> *(\d{1,2}:\d{2}:\d{2}[.,]\d{3}) *\n(.*?)(?=\n\n|\n\d|\Z)'
                matches = re.findall(pattern, kh_srt, re.DOTALL)
                
                audio_clips = []
                v_m, v_f = "km-KH-PisethNeural", "km-KH-SreymomNeural"
                
                for i, m in enumerate(matches):
                    t = m[1].replace(',', '.').split(':')
                    start_sec = int(t[0])*3600 + int(t[1])*60 + float(t[2])
                    text = re.sub(r'\[.*?\]', '', m[3]).strip()
                    if not text: continue
                    
                    voice = v_m if "[M]" in m[3].upper() or v_mode=="Piseth (ប្រុស)" else v_f
                    path = f"{temp_dir}/{i}.mp3"
                    asyncio.run(generate_voice(text, voice, path))
                    audio_clips.append(AudioFileClip(path).set_start(start_sec))
                    progress_bar.progress((i + 1) / len(matches))
                
                final_audio = CompositeAudioClip(audio_clips)
                final_audio.write_audiofile("final.mp3", fps=44100, logger=None)
                
                with open("final.mp3", "rb") as f:
                    st.audio(f.read())
                    st.download_button("📥 ទាញយក MP3", f, file_name="dubbed.mp3")
            else:
                st.warning("សូមបញ្ចូលអត្ថបទបកប្រែសិន!")
