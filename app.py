import os
import re
from flask import Flask, render_template, request, jsonify, send_file
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound

app = Flask(__name__)

def get_video_id(url_or_id):
    """Mengekstrak Video ID (11 karakter) dari berbagai format URL YouTube."""
    if not url_or_id:
        return None
    if "youtu.be/" in url_or_id:
        return url_or_id.split("youtu.be/")[1].split("?")[0]
    
    pattern = r"(?:v=|\/([0-9A-Za-z_-]{11})(?:\?|&|$)|^([0-9A-Za-z_-]{11})$)"
    match = re.search(pattern, url_or_id)
    if match:
        return match.group(1) or match.group(2)
    return url_or_id

def format_time(seconds):
    """Mengubah detik menjadi format HH:MM:SS atau MM:SS."""
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/get-transcript", methods=["POST"])
def get_transcript():
    data = request.get_json()
    url_or_id = data.get("url", "")
    languages = data.get("languages", ["id", "en"])

    video_id = get_video_id(url_or_id)
    if not video_id:
        return jsonify({"success": False, "error": "URL/ID Video YouTube tidak valid."}), 400

    try:
        ytt = YouTubeTranscriptApi()
        transcript = ytt.fetch(video_id, languages=languages)
        
        formatted_list = []
        raw_text_lines = []

        for entry in transcript:
            if hasattr(entry, "text") and hasattr(entry, "start"):
                text = entry.text
                start_time = entry.start
            elif isinstance(entry, dict):
                text = entry["text"]
                start_time = entry["start"]
            else:
                continue

            time_str = format_time(start_time)
            line = f"[{time_str}] {text}"
            
            formatted_list.append({"time": time_str, "text": text})
            raw_text_lines.append(line)

        full_transcript_text = "\n".join(raw_text_lines)

        return jsonify({
            "success": True,
            "video_id": video_id,
            "items": formatted_list,
            "full_text": full_transcript_text
        })

    except TranscriptsDisabled:
        return jsonify({"success": False, "error": "Transkrip dimatikan pada video ini."}), 400
    except NoTranscriptFound:
        return jsonify({"success": False, "error": "Tidak ditemukan transkrip dalam bahasa yang dipilih."}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, port=5000)