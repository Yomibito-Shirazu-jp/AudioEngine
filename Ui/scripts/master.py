#!/usr/bin/env python3
"""
指定ディレクトリ(またはファイル)のWAVをConcertmasterでマスタリング

Usage:
  python scripts/master.py ./input_dir                    # ディレクトリ内の全WAVを処理
  python scripts/master.py ./input_dir -o ./output_dir    # 出力先指定
  python scripts/master.py track.wav                      # 単一ファイル
  python scripts/master.py track.wav --lufs -11 --peak -0.5
"""
import argparse, glob, json, mimetypes, os, sys, time, uuid
import requests

# ── Config ──────────────────────────────────────────────
CONCERTMASTER_URL = "https://concertmaster.aimastering.tech/api/v1/jobs/master"
CONCERTMASTER_KEY = "sk_live_concertmaster_admin_2026"
SUPABASE_URL      = "https://aytbujigrvjwdmgxzlyk.supabase.co"
SUPABASE_ANON_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImF5dGJ1amlncnZqd2RtZ3h6bHlrIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzIyMTY4NjQsImV4cCI6MjA4Nzc5Mjg2NH0.kbXnOQoas7yD8jdmgLStHRixgZczL7wv-ILElD1xfwo"
BUCKET            = "audio-uploads"
TIMEOUT           = 600
AUDIO_EXTS        = {".wav", ".flac", ".aiff", ".aif", ".mp3"}
# ────────────────────────────────────────────────────────


def upload_to_storage(file_path: str) -> str:
    """ローカルファイルをSupabase Storageにアップし、公開URLを返す"""
    ext = os.path.splitext(file_path)[1].lower()
    object_path = f"cli/{uuid.uuid4().hex[:12]}{ext}"
    ct = mimetypes.guess_type(file_path)[0] or "audio/wav"

    with open(file_path, "rb") as f:
        data = f.read()

    resp = requests.post(
        f"{SUPABASE_URL}/storage/v1/object/{BUCKET}/{object_path}",
        headers={
            "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
            "apikey": SUPABASE_ANON_KEY,
            "Content-Type": ct,
        },
        data=data,
        timeout=120,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Storage upload failed ({resp.status_code}): {resp.text[:300]}")

    return f"{SUPABASE_URL}/storage/v1/object/public/{BUCKET}/{object_path}"


def run_mastering(audio_url: str, target_lufs: float, target_true_peak: float) -> bytes | dict:
    """ConcertmasterにPOSTしてマスタリング結果を返す"""
    resp = requests.post(
        CONCERTMASTER_URL,
        headers={
            "Content-Type": "application/json",
            "X-Api-Key": CONCERTMASTER_KEY,
        },
        json={
            "audio_url": audio_url,
            "route": "full",
            "target_lufs": target_lufs,
            "target_true_peak": target_true_peak,
        },
        timeout=TIMEOUT,
        stream=True,
    )

    ct = resp.headers.get("content-type", "")

    if not resp.ok:
        try:
            err = resp.json()
            detail = err.get("detail") or err.get("error") or str(err)
        except Exception:
            detail = resp.text[:500]
        raise RuntimeError(f"Mastering failed ({resp.status_code}): {detail}")

    # Audio binary
    if "audio/" in ct:
        metrics_raw = resp.headers.get("X-Metrics", "{}")
        try:
            metrics = json.loads(metrics_raw)
        except Exception:
            metrics = {}
        return resp.content, metrics

    # JSON with download_url
    data = resp.json()
    if "download_url" in data:
        dl = requests.get(data["download_url"], timeout=120)
        dl.raise_for_status()
        return dl.content, data.get("metrics", {})

    return data, {}


def process_file(file_path: str, output_path: str, target_lufs: float, target_true_peak: float):
    name = os.path.basename(file_path)
    size_mb = round(os.path.getsize(file_path) / 1024 / 1024, 1)
    print(f"\n{'='*60}")
    print(f"[*] {name} ({size_mb} MB)")
    print(f"[*] Target: {target_lufs} LUFS / {target_true_peak} dBTP")

    # 1) Upload
    print(f"[1/2] Uploading to storage...")
    t0 = time.time()
    url = upload_to_storage(file_path)
    print(f"      Done ({time.time()-t0:.1f}s) → {url[:80]}...")

    # 2) Master
    print(f"[2/2] Mastering via Concertmaster...")
    t0 = time.time()
    result, metrics = run_mastering(url, target_lufs, target_true_peak)
    elapsed = time.time() - t0

    if isinstance(result, bytes):
        with open(output_path, "wb") as f:
            f.write(result)
        out_mb = round(len(result) / 1024 / 1024, 1)
        print(f"      Done ({elapsed:.1f}s)")
        if metrics:
            lufs_b = metrics.get("lufs_before", "?")
            lufs_a = metrics.get("lufs_after", "?")
            peak_a = metrics.get("true_peak_after", "?")
            loops  = metrics.get("convergence_loops", "?")
            print(f"      LUFS: {lufs_b} → {lufs_a} | Peak: {peak_a} dBTP | Loops: {loops}")
        print(f"[OK] → {output_path} ({out_mb} MB)")
    else:
        print(f"[!] Unexpected response: {json.dumps(result, indent=2, ensure_ascii=False)[:500]}")


def main():
    p = argparse.ArgumentParser(description="Concertmaster batch mastering CLI")
    p.add_argument("input", help="WAVファイル or ディレクトリ")
    p.add_argument("-o", "--output", default=None, help="出力先ディレクトリ (default: {input}_mastered/)")
    p.add_argument("--lufs", type=float, default=-14.0, help="Target LUFS (default: -14.0)")
    p.add_argument("--peak", type=float, default=-1.0, help="Target true peak dBTP (default: -1.0)")
    args = p.parse_args()

    # Collect files
    if os.path.isdir(args.input):
        files = sorted(
            f for f in glob.glob(os.path.join(args.input, "*"))
            if os.path.splitext(f)[1].lower() in AUDIO_EXTS
        )
        out_dir = args.output or f"{args.input.rstrip('/\\')}_mastered"
    elif os.path.isfile(args.input):
        files = [args.input]
        out_dir = args.output or os.path.dirname(args.input) or "."
    else:
        print(f"[!] Not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    if not files:
        print(f"[!] No audio files found in {args.input}", file=sys.stderr)
        sys.exit(1)

    os.makedirs(out_dir, exist_ok=True)
    print(f"[*] {len(files)} file(s) → {out_dir}/")

    ok, fail = 0, 0
    for fp in files:
        base = os.path.splitext(os.path.basename(fp))[0]
        ext = os.path.splitext(fp)[1]
        out_path = os.path.join(out_dir, f"{base}_mastered{ext}")
        try:
            process_file(fp, out_path, args.lufs, args.peak)
            ok += 1
        except Exception as e:
            print(f"[FAIL] {os.path.basename(fp)}: {e}", file=sys.stderr)
            fail += 1

    print(f"\n{'='*60}")
    print(f"[DONE] {ok} succeeded, {fail} failed")


if __name__ == "__main__":
    main()
