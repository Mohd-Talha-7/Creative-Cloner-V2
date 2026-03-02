"""
analyze_video.py — Analyze a video using the OpenAI API and the SEALCaM framework.

How it works:
  1. Extracts key frames from the video at regular intervals using OpenCV
  2. Sends those frames to GPT-4o's vision capabilities
  3. GPT-4o analyzes each scene using the SEALCaM framework

SEALCaM stands for:
  S - Subject (main focus of the scene)
  E - Environment / Setting
  A - Action (what motion or activity occurs)
  L - Lighting style
  Ca - Camera angle / movement
  M - Music / Sound description

Usage:
  python analyze_video.py <video_path> [--output <output.yaml>]

Requires:
  pip install openai python-dotenv pyyaml opencv-python
"""

import argparse
import base64
import os
import sys
import math

import cv2
import yaml
from dotenv import load_dotenv
from openai import OpenAI

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_api_key() -> str:
    """Load OPENAI_API_KEY from .agent/.env (relative to project root)."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    env_path = os.path.join(project_root, ".agent", ".env")

    if not os.path.exists(env_path):
        print(f"❌ .env file not found at: {env_path}")
        sys.exit(1)

    load_dotenv(env_path)
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        print("❌ OPENAI_API_KEY not set in .agent/.env")
        print("   Add this line to your .env file:  OPENAI_API_KEY=sk-your_key_here")
        sys.exit(1)

    return api_key


def extract_frames(video_path: str, max_frames: int = 30) -> list[dict]:
    """
    Extract evenly-spaced frames from a video and return them as
    base64-encoded JPEG strings along with their timestamps.

    Think of it like taking snapshots at regular intervals throughout
    the video — enough to cover every scene without overwhelming the API.
    """
    print(f"🎞️  Extracting frames from: {os.path.basename(video_path)} ...")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"❌ Could not open video: {video_path}")
        sys.exit(1)

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration = total_frames / fps if fps > 0 else 0

    print(f"   Duration: {duration:.1f}s | FPS: {fps:.1f} | Total frames: {total_frames}")

    # Decide how many frames to grab (1 per second, capped at max_frames)
    num_frames = min(max_frames, max(1, int(duration)))
    interval = total_frames / num_frames

    frames = []
    for i in range(num_frames):
        frame_idx = int(i * interval)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        success, frame = cap.read()
        if not success:
            continue

        # Resize if very large (keeps API costs down and speeds things up)
        h, w = frame.shape[:2]
        if w > 1280:
            scale = 1280 / w
            frame = cv2.resize(frame, (1280, int(h * scale)))

        # Encode as JPEG → base64
        _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        b64_str = base64.b64encode(buffer).decode("utf-8")

        timestamp = frame_idx / fps if fps > 0 else 0
        frames.append({
            "base64": b64_str,
            "timestamp": round(timestamp, 2),
        })

    cap.release()
    print(f"   ✅ Extracted {len(frames)} frames across {duration:.1f}s\n")
    return frames


ANALYSIS_PROMPT = """\
You are a professional video director and cinematographer. You are given a sequence of frames extracted from a video at regular time intervals. Each frame includes its timestamp.

Analyze the video using the **SEALCaM** framework.

Break the video into individual scenes (a "scene" is any distinct shot or sequence where the visuals change significantly). For **each scene**, extract:

1. **scene_number** — sequential integer starting at 1
2. **description** — one-sentence summary of what happens in this scene
3. **subject** — the main focus (person, product, object, character)
4. **environment** — the setting or background (e.g. "modern kitchen", "outdoor park at sunset")
5. **action** — what motion or activity occurs (e.g. "camera zooms in while subject walks forward")
6. **lighting** — the lighting style (e.g. "soft natural light", "dramatic side-lighting", "neon glow")
7. **camera** — camera angle and any movement (e.g. "low-angle tracking shot", "top-down static", "handheld shaky")
8. **duration_seconds** — your best estimate of how many seconds this scene lasts, based on the timestamps

After listing all scenes, add:

- **music_and_sound** — based on the visual style and mood, describe what kind of music/sound design would likely accompany this video (style, tempo, mood).
- **total_scenes** — the total number of scenes you identified
- **video_summary** — a 2-3 sentence summary of the entire video

Return your answer as **valid YAML only** (no markdown fences, no extra commentary). Use this exact structure:

video_summary: "..."
total_scenes: N
music_and_sound: "..."
scenes:
  - scene_number: 1
    description: "..."
    subject: "..."
    environment: "..."
    action: "..."
    lighting: "..."
    camera: "..."
    duration_seconds: N
  - scene_number: 2
    ...
"""

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def analyze_video(client: OpenAI, frames: list[dict], model: str = "gpt-4o") -> dict:
    """Send extracted frames + prompt to GPT-4o and parse the YAML response."""
    print(f"🔍 Analyzing {len(frames)} frames with {model} ...")

    # Build the message content: text prompt + all frames as images
    content = [{"type": "text", "text": ANALYSIS_PROMPT}]

    for i, frame in enumerate(frames):
        # Add a timestamp label before each image
        content.append({
            "type": "text",
            "text": f"[Frame {i+1} — timestamp {frame['timestamp']}s]"
        })
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{frame['base64']}",
                "detail": "low",  # Use "low" detail to save tokens/cost
            },
        })

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": content}],
        max_tokens=4096,
    )

    raw_text = response.choices[0].message.content.strip()

    # Strip markdown fences if the model wraps them
    if raw_text.startswith("```"):
        lines = raw_text.splitlines()
        lines = [l for l in lines if not l.strip().startswith("```")]
        raw_text = "\n".join(lines)

    try:
        analysis = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        print("⚠️  Could not parse YAML from GPT response. Saving raw text instead.")
        analysis = {"raw_response": raw_text, "parse_error": str(exc)}

    return analysis


def main():
    parser = argparse.ArgumentParser(
        description="Analyze a video using OpenAI GPT-4o + SEALCaM framework"
    )
    parser.add_argument("video", help="Path to the video file to analyze")
    parser.add_argument(
        "--output", "-o",
        help="Path to save the YAML analysis (default: prints to console)",
        default=None,
    )
    parser.add_argument(
        "--model", "-m",
        help="OpenAI model to use (default: gpt-4o)",
        default="gpt-4o",
    )
    parser.add_argument(
        "--max-frames", "-f",
        help="Maximum number of frames to extract (default: 30)",
        type=int,
        default=30,
    )
    args = parser.parse_args()

    # Validate video file
    if not os.path.isfile(args.video):
        print(f"❌ Video file not found: {args.video}")
        sys.exit(1)

    # Load API key & create client
    api_key = load_api_key()
    client = OpenAI(api_key=api_key)
    print(f"🔑 API key loaded. Client ready.\n")

    # Extract frames & analyze
    frames = extract_frames(args.video, max_frames=args.max_frames)
    analysis = analyze_video(client, frames, model=args.model)

    # Output results
    yaml_output = yaml.dump(analysis, default_flow_style=False, sort_keys=False, allow_unicode=True)

    if args.output:
        out_dir = os.path.dirname(args.output)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(yaml_output)
        print(f"\n💾 Analysis saved to: {args.output}")
    else:
        print("\n" + "=" * 60)
        print("📋 VIDEO ANALYSIS (SEALCaM)")
        print("=" * 60)
        print(yaml_output)

    # Summary
    if isinstance(analysis, dict) and "total_scenes" in analysis:
        print(f"🎬 Total scenes detected: {analysis['total_scenes']}")

    print("✅ Done!")


if __name__ == "__main__":
    main()
