import os
import re

# Otomatis menambahkan binary FFmpeg portabel ke environment Python
import static_ffmpeg
static_ffmpeg.add_paths()

from flask import Flask, render_template, request, jsonify, send_file, after_this_request
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
import yt_dlp

app = Flask(__name__)

DOWNLOAD_FOLDER = os.path.join(os.getcwd(), 'downloads')
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

def get_video_id(url_or_id):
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

        yt_url = f"https://www.youtube.com/watch?v={video_id}"
        video_resolutions = []
        
        # Pengaturan yt-dlp yang aman dengan impersonate browser
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'nocheckcertificate': True
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(yt_url, download=False)
            formats = info.get('formats', [])
            
            res_set = set()
            for f in formats:
                height = f.get('height')
                if height and f.get('vcodec') != 'none' and height not in res_set:
                    res_set.add(height)
            
            sorted_res = sorted(list(res_set))
            for r in sorted_res:
                video_resolutions.append(f"{r}p")

        return jsonify({
            "success": True,
            "video_id": video_id,
            "items": formatted_list,
            "full_text": full_transcript_text,
            "resolutions": video_resolutions
        })

    except TranscriptsDisabled:
        return jsonify({"success": False, "error": "Transkrip dimatikan pada video ini."}), 400
    except NoTranscriptFound:
        return jsonify({"success": False, "error": "Tidak ditemukan transkrip dalam bahasa yang dipilih."}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/download-media", methods=["POST"])
def download_media():
    data = request.get_json()
    video_id = data.get("video_id")
    media_type = data.get("type")
    quality = data.get("quality")

    if not video_id or not media_type or not quality:
        return jsonify({"success": False, "error": "Parameter tidak lengkap."}), 400

    yt_url = f"https://www.youtube.com/watch?v={video_id}"
    out_template = os.path.join(DOWNLOAD_FOLDER, f'%(title)s_%(id)s.%(ext)s')

    try:
        if media_type == 'mp4':
            height = quality.replace('p', '')
            # Opsi format: coba gabung format terbaik, jika gagal fallback ke progressive format (1 file video+audio murni)
            format_spec = f'bestvideo[height<={height}]+bestaudio/best[height<={height}]/best'
            
            ydl_opts = {
                'format': format_spec,
                'outtmpl': out_template,
                'merge_output_format': 'mp4',
                'quiet': True,
                'nocheckcertificate': True
            }
        elif media_type == 'mp3':
            bitrate = quality.replace('k', '')
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': out_template,
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': bitrate,
                }],
                'quiet': True,
                'nocheckcertificate': True
            }
        else:
            return jsonify({"success": False, "error": "Tipe media tidak valid."}), 400

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(yt_url, download=True)
            filename = ydl.prepare_filename(info)
            
            if media_type == 'mp3':
                filename = os.path.splitext(filename)[0] + '.mp3'

        base_name = os.path.basename(filename)
        return jsonify({"success": True, "download_url": f"/get-file/{base_name}"})

    except Exception as e:
        return jsonify({"success": False, "error": f"Gagal mengunduh media: {str(e)}"}), 500

@app.route("/get-file/<filename>")
def get_file(filename):
    file_path = os.path.join(DOWNLOAD_FOLDER, filename)
    
    @after_this_request
    def remove_file(response):
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            app.logger.error(f"Gagal menghapus file temporary: {e}")
        return response

    return send_file(file_path, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True, port=5000)