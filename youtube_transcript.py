import re
from youtube_transcript_api import YouTubeTranscriptApi


def get_video_id(url_or_id):
    """Mengekstrak Video ID (11 karakter) dari berbagai format URL YouTube."""
    if "youtu.be/" in url_or_id:
        return url_or_id.split("youtu.be/")[1].split("?")[0]

    pattern = r"(?:v=|\/([0-9A-Za-z_-]{11})(?:\?|&|$)|^([0-9A-Za-z_-]{11})$)"
    match = re.search(pattern, url_or_id)
    if match:
        return match.group(1) or match.group(2)

    return url_or_id


def format_time(seconds):
    """Mengubah detik (float/int) menjadi format jam:menit:detik (HH:MM:SS atau MM:SS)."""
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def download_youtube_transcript(youtube_url_or_id,output_filename="transkrip_timestamp.txt",languages=["id", "en"],):
    video_id = get_video_id(youtube_url_or_id)

    try:
        print(f"Sedang mengambil transkrip untuk Video ID: {video_id}...")

        # Inisialisasi API
        ytt = YouTubeTranscriptApi()
        transcript = ytt.fetch(video_id, languages=languages)

        full_text = []
        for entry in transcript:
            # Ambil nilai teks dan waktu awal (start)
            if hasattr(entry, "text") and hasattr(entry, "start"):
                text = entry.text
                start_time = entry.start
            elif isinstance(entry, dict):
                text = entry["text"]
                start_time = entry["start"]
            else:
                continue

            # Format detik ke HH:MM:SS / MM:SS
            time_str = format_time(start_time)

            # Gabungkan timestamp dengan teks transkrip
            full_text.append(f"[{time_str}] {text}")

        transcript_text = "\n".join(full_text)

        # Simpan ke file txt
        with open(output_filename, "w", encoding="utf-8") as f:
            f.write(transcript_text)

        print(f"✅ Berhasil! Transkrip dengan timestamp disimpan ke '{output_filename}'.")

    except Exception as e:
        print(f"❌ Gagal mengambil transkrip: {e}")


# --- PENGGUNAAN ---
if __name__ == "__main__":
    url_youtube = "https://youtu.be/g-Xwvj3Z6ks?si=ioaR0bMKUuNMLhLL"
    download_youtube_transcript(url_youtube, output_filename="transkrip_youtube.txt")