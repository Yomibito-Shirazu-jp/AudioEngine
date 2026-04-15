import os
import requests
import json
import uuid
import sys
import time

AUDIO_DIR = r"c:\Users\ishij\Music"
SUPABASE_URL = "https://aytbujigrvjwdmgxzlyk.supabase.co"
ANON_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImF5dGJ1amlncnZqd2RtZ3h6bHlrIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzIyMTY4NjQsImV4cCI6MjA4Nzc5Mjg2NH0.kbXnOQoas7yD8jdmgLStHRixgZczL7wv-ILElD1xfwo"
CONCERTMASTER_URL = "https://concertmaster.aimastering.tech"
# We use the production url since local services like audition/deliberation aren't running locally!
CONCERTMASTER_API_KEY = "sk_live_concertmaster_admin_2026"

def master_file(filename):
    file_path = os.path.join(AUDIO_DIR, filename)
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return

    print(f"Uploading {filename} to Supabase storage...")
    unique_name = f"{uuid.uuid4()}.wav"
    upload_url = f"{SUPABASE_URL}/storage/v1/object/audio-uploads/{unique_name}"
    
    with open(file_path, "rb") as f:
        upload_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"Bearer {ANON_KEY}",
                "apikey": ANON_KEY,
                "Content-Type": "audio/wav"
            },
            data=f
        )
    
    if upload_resp.status_code not in (200, 201):
        print(f"Upload failed: {upload_resp.text}")
        return

    # Get public URL
    audio_url = f"{SUPABASE_URL}/storage/v1/object/public/audio-uploads/{unique_name}"
    print(f"Uploaded successfully. Public URL: {audio_url}")

    print("Hitting Concertmaster Full Pipeline...")
    t0 = time.time()
    
    cm_req = {
        "audio_url": audio_url,
        "route": "full",
        "target_lufs": -14.0,
        "target_true_peak": -1.0
    }
    
    cm_resp = requests.post(
        f"{CONCERTMASTER_URL}/api/v1/jobs/master",
        json=cm_req,
        headers={"X-Api-Key": CONCERTMASTER_API_KEY},
        timeout=900
    )
    
    if cm_resp.status_code != 200:
        print(f"Concertmaster failed: {cm_resp.status_code}")
        print(cm_resp.text)
        return
        
    mastered_filename = filename.replace(".wav", "_mastered_v2.wav")
    mastered_filepath = os.path.join(AUDIO_DIR, mastered_filename)
    
    with open(mastered_filepath, "wb") as f:
        f.write(cm_resp.content)
        
    print(f"Done! Saved mastered file to {mastered_filepath}")
    print(f"Elapsed: {time.time() - t0:.2f}s")
    
    print("\n--- Headers from AI Consensus ---")
    headers = cm_resp.headers
    if "X-Analysis" in headers:
        print("Analysis Keys:", set(json.loads(headers["X-Analysis"]).keys()))
    if "X-Deliberation" in headers:
        print("Deliberation Values adopted:", json.loads(headers["X-Deliberation"]).get("adopted_params", {}))

if __name__ == "__main__":
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
        master_file(target_file)
    else:
        master_file("よのなかよきざみ.wav")
