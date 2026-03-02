"""
Creative Cloner — Backend API

FastAPI server that:
1. Accepts video + reference image uploads
2. Analyzes the video scene-by-scene using GPT-4o (SEALCaM framework)
3. Describes the reference product/character from the image
4. Generates tailored image + video prompts for each scene
5. Returns everything as JSON to the React frontend
"""

import argparse
import base64
import os
import sys
import time
import tempfile

import cv2
import yaml
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI

# ---------------------------------------------------------------------------
# Load env
# ---------------------------------------------------------------------------
script_dir = os.path.dirname(os.path.abspath(__file__))
env_path = os.path.join(script_dir, ".agent", ".env")
load_dotenv(env_path)

api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    print("⚠️  OPENAI_API_KEY not set in .agent/.env — server will start but analysis will fail.")

app = FastAPI(title="Creative Cloner API")

# Allow React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Video frame extraction
# ---------------------------------------------------------------------------
def extract_frames(video_path: str, max_frames: int = 30) -> list[dict]:
    """Extract evenly-spaced frames from a video as base64 JPEGs."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise HTTPException(status_code=400, detail=f"Could not open video: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration = total_frames / fps if fps > 0 else 0

    num_frames = min(max_frames, max(1, int(duration)))
    interval = total_frames / num_frames if num_frames > 0 else 1

    frames = []
    for i in range(num_frames):
        frame_idx = int(i * interval)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        success, frame = cap.read()
        if not success:
            continue

        h, w = frame.shape[:2]
        if w > 1280:
            scale = 1280 / w
            frame = cv2.resize(frame, (1280, int(h * scale)))

        _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        b64_str = base64.b64encode(buffer).decode("utf-8")
        timestamp = frame_idx / fps if fps > 0 else 0
        frames.append({"base64": b64_str, "timestamp": round(timestamp, 2)})

    cap.release()
    return frames, round(duration, 1)


# ---------------------------------------------------------------------------
# Image to base64
# ---------------------------------------------------------------------------
def image_to_base64(image_bytes: bytes) -> str:
    import io
    from PIL import Image
    img = Image.open(io.BytesIO(image_bytes))
    if img.mode == "RGBA":
        img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


# ---------------------------------------------------------------------------
# GPT-4o: Analyze video scenes (SEALCaM)
# ---------------------------------------------------------------------------
SEALCAM_PROMPT = """\
You are a professional video director and cinematographer. You are given a sequence of frames extracted from a video at regular time intervals.

Analyze the video using the **SEALCaM** framework. Break it into individual scenes. 

CRITICAL: Each scene MUST be between 5 to 10 seconds long. If a continuous activity lasts longer than 10 seconds, break it into logical sub-scenes (e.g., "Presenter picks up case", "Presenter opens case", "Presenter shows interior"). DO NOT generate scenes longer than 10 seconds.

For each scene extract:
1. scene_number (starting at 1)
2. description — one-sentence summary
3. subject — the main product/object being showcased
4. environment — setting/background
5. action — what specific motion occurs (human and product)
6. lighting — lighting style
7. camera — camera angle/movement
8. duration_seconds — MUST be 5 to 10 seconds
9. human_description — DETAILED description of the human/presenter: gender, appearance, clothing (color/type), hair, and exactly how they are positioned/interacting with the product. Consistency of these details is vital for AI generation.

Also provide:
- video_summary (2-3 sentences)
- total_scenes
- music_and_sound (style, tempo, mood, sound effects)
- presenter_summary — overall description of the presenter (gender, appearance, hair, clothing style)

Return VALID YAML ONLY. Structure:
video_summary: "..."
total_scenes: N
music_and_sound: "..."
presenter_summary: "..."
scenes:
  - scene_number: 1
    description: "..."
    subject: "..."
    environment: "..."
    action: "..."
    lighting: "..."
    camera: "..."
    duration_seconds: N
    human_description: "..."
  - scene_number: 2
    ...
"""


def analyze_video_scenes(client: OpenAI, frames: list[dict]) -> dict:
    content = [{"type": "text", "text": SEALCAM_PROMPT}]
    for i, frame in enumerate(frames):
        content.append({"type": "text", "text": f"[Frame {i+1} — {frame['timestamp']}s]"})
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{frame['base64']}", "detail": "low"},
        })

    resp = client.chat.completions.create(
        model="gpt-4o", messages=[{"role": "user", "content": content}], max_tokens=4096,
    )
    raw = resp.choices[0].message.content.strip()
    if raw.startswith("```"):
        lines = [l for l in raw.splitlines() if not l.strip().startswith("```")]
        raw = "\n".join(lines)
    try:
        return yaml.safe_load(raw)
    except yaml.YAMLError:
        return {"raw_response": raw}


# ---------------------------------------------------------------------------
# GPT-4o: Describe the reference product/character
# ---------------------------------------------------------------------------
DESCRIBE_PROMPT = """\
Look at this product/character image. Provide a concise but detailed visual description covering:
- What the product/character is
- Shape, size, color, materials/texture
- Distinctive features
- Any text or branding visible

Return ONLY the description as plain text, 3-5 sentences. No YAML, no markdown.
"""


def describe_reference_image(client: OpenAI, image_b64: str) -> str:
    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": [
            {"type": "text", "text": DESCRIBE_PROMPT},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}", "detail": "low"}},
        ]}],
        max_tokens=500,
    )
    return resp.choices[0].message.content.strip()


# ---------------------------------------------------------------------------
# GPT-4o: Generate recreation prompts
# ---------------------------------------------------------------------------
def generate_prompts(client: OpenAI, analysis: dict, product_desc: str) -> dict:
    prompt = f"""\
You are an expert AI prompt engineer and scriptwriter. I have a granular scene-by-scene analysis (5-10s per scene) and a new product description. 

CRITICAL RULES:
- Every video prompt MUST be for a 5-10 second segment.
- Describe the HUMAN PRESENTER specifically (matching the 'presenter_summary') interacting with the NEW PRODUCT.
- **DIALOGUE/SCRIPT**: If the human is talking or demonstrating in a scene, write a "dialogue" (a short script) for them to say that matches the scene's action and the new product's features. If no human is talking, write "none".
- Keep environment, lighting, and camera matching the original.
- Image Prompt: Detailed frame description for DALL-E/Midjourney.
- Video Prompt: Detailed motion/animation description for Kling/Runway (5-10s).

NEW PRODUCT DESCRIPTION:
{product_desc}

VIDEO ANALYSIS (includes human_description per scene and presenter_summary):
{yaml.dump(analysis, default_flow_style=False)}

Return VALID YAML ONLY. No markdown fences. Structure:
product_description: "..."
presenter_description: "..."
scenes:
  - scene_number: 1
    original_description: "..."
    image_prompt: "..."
    video_prompt: "..."
    dialogue: "..."
    environment: "..."
    lighting: "..."
    camera: "..."
    duration_seconds: N
  - scene_number: 2
    ...
music_and_sound: "..."
"""
    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=4096,
    )
    raw = resp.choices[0].message.content.strip()
    if raw.startswith("```"):
        lines = [l for l in raw.splitlines() if not l.strip().startswith("```")]
        raw = "\n".join(lines)
    try:
        return yaml.safe_load(raw)
    except yaml.YAMLError:
        return {"raw_response": raw}


# ---------------------------------------------------------------------------
# API endpoint
# ---------------------------------------------------------------------------
@app.post("/analyze")
async def analyze(video: UploadFile = File(...), image: UploadFile = File(...)):
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY not configured in .agent/.env")

    client = OpenAI(api_key=api_key)

    # Save uploaded video to temp file
    video_bytes = await video.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
        tmp.write(video_bytes)
        tmp_video_path = tmp.name

    try:
        # Step 1: Extract frames
        frames, duration = extract_frames(tmp_video_path)

        # Step 2: Analyze video (SEALCaM)
        analysis = analyze_video_scenes(client, frames)

        # Step 3: Describe reference image
        image_bytes = await image.read()
        img_b64 = image_to_base64(image_bytes)
        product_desc = describe_reference_image(client, img_b64)

        # Step 4: Generate prompts
        prompts = generate_prompts(client, analysis, product_desc)

        return {
            "status": "success",
            "video_duration": duration,
            "frames_extracted": len(frames),
            "analysis": analysis,
            "product_description": product_desc,
            "prompts": prompts,
        }
    finally:
        os.unlink(tmp_video_path)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
