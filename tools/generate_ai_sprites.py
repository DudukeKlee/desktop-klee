"""Generate pixel pet sprites using gpt-image-2 with reference image.

Uses hatch-pet's proven row_prompt format + canonical base reference via
the luminai endpoint (which supports image input on /v1/images/generations).
"""
import base64
import re
import os
import time
import sys
from pathlib import Path

from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QBuffer, QIODevice, Qt
import httpx


# API key comes from the environment, not source — never commit a real key.
# PowerShell:  $env:LUMINAI_API_KEY = "sk-..."   then run the script.
# bash:        LUMINAI_API_KEY=sk-... python tools/generate_ai_sprites.py
API_KEY = os.environ.get("LUMINAI_API_KEY", "")
BASE_URL = "https://ai.luminai.cc"
MODEL = "gpt-image-2"

OUTPUT_DIR = Path(__file__).parent.parent / "assets" / "sprites" / "generated"
BASE_IMAGE = OUTPUT_DIR / "base.png"
CHROMA = "magenta #FF00FF"

# Character identity — fills hatch-pet's {pet_notes}
PET_NOTES = (
    "a chibi pixel-art Klee from Genshin Impact with blonde twintails, "
    "red beret with four-leaf clover, big red eyes, red dress with white trim, "
    "brown boots, backpack"
)

STYLE_CONTRACT = (
    "Pet-safe sprite: compact full-body mascot, readable in a 192x208 cell, "
    "clear silhouette, simple face, stable palette/materials, and crisp edges "
    "for chroma-key extraction. Style `pixel`: Pixel-art-adjacent digital mascot "
    "with a chunky silhouette, simple dark outline, limited palette, flat cel "
    "shading, and visible stepped edges."
)

# state -> (frames, state_action, [state_requirements])
STATES = {
    "idle": (
        8,
        "Calm breathing idle loop: the body gently rises and falls with breathing, twintails and skirt sway very slightly, and one slow eye blink occurs partway through. The pose otherwise stays still.",
        [
            "This is a CALM resting loop. The motion must be SUBTLE — the difference between frames should be small. Do NOT make big, theatrical pose changes.",
            "The ONLY motions allowed: (1) a small vertical breathing rise-and-fall of the torso/shoulders, (2) one slow eye blink across one or two middle frames, (3) a faint sway of the twintails and skirt hem following the breathing.",
            "Keep the head UPRIGHT and the face the SAME gentle neutral expression in every frame — do NOT tilt the head side to side, do NOT change to a big smile, laugh, or closed-eye grin.",
            "Keep both arms in the SAME relaxed resting position in every frame; do NOT raise, swing, or wave the arms.",
            "Feet stay planted in the same spot; no stepping or weight shift that moves the body sideways.",
            "Keep the same character identity, palette, proportions, markings, and props across all frames.",
            "Do not show walking, running, jumping, gestures, item interactions, or new props.",
            "The first and last frames should look nearly identical so the breathing loop is seamless.",
        ],
    ),
    "run_right": (
        8,
        "Energetic run cycle to the right: a full stride cycle with arms pumping, legs reaching and pushing off, body leaning into the run, and a clear bounce in the torso.",
        [
            "Each frame must be a DISTINCT phase of a running stride — contact, down, passing, up, then the opposite leg — never repeat a near-static pose.",
            "Show a full run cycle: legs alternately reach forward and push back, knees lifting high, arms pumping in opposition to the legs.",
            "Add a visible vertical bounce: the body rises at mid-stride and dips at contact; twintails and skirt swing with the bounce.",
            "The whole row must unmistakably face and travel to the right with a strong forward lean.",
            "Keep the same character identity, palette, and proportions across all frames.",
            "Do not draw speed lines, dust clouds, floor shadows, motion trails, or detached motion effects.",
        ],
    ),
    "eat": (
        6,
        "Expressive eating sequence: lift a treat, open wide, take a big bite, chew with puffed cheeks and a bobbing head, then swallow with a happy wiggle and satisfied smile.",
        [
            "Each frame must show a DISTINCT stage: (1) treat raised near mouth, (2) mouth open wide, (3) big bite down, (4) cheeks puffed mid-chew, (5) chewing with head bob, (6) swallow with a satisfied closed-eye smile.",
            "Exaggerate the motion: open the mouth wide, puff the cheeks visibly, bob or tilt the head while chewing, and add a small happy body wiggle.",
            "A small held treat is allowed but keep it attached to the hands; it should visibly shrink as it is eaten; no detached or floating food.",
            "Keep the same character identity, palette, and proportions across all frames.",
            "Do not draw speech bubbles, text, sparkles outside the silhouette, shadows, or floor.",
        ],
    ),
    "disappear": (
        8,
        "Active dig-in vanish: the pet reacts, crouches to gather power, then LEAPS straight up and dives feet-first into a hole that opens beneath it, limbs tucking as it plunges out of sight, leaving only the hole.",
        [
            "This is an ACTION, not a rigid sink. The pet must visibly MOVE its body: do NOT just lower a stiff standing pose straight down.",
            "Frame 1: pet stands and reacts (slight lean or surprised look), a small dark round hole just starting to open at its feet.",
            "Frame 2-3: pet CROUCHES and gathers power — knees bent, arms drawn in or swung back.",
            "Frame 4-5: pet LEAPS straight UP and tucks to dive — body launches, legs kick up or tuck, arms move, clearly mid-jump above the hole.",
            "Frame 6-7: pet plunges DOWN through the hole — legs gone, then torso, then only head and beret showing, body still in a dynamic tucked pose (not a flat upright shape).",
            "Frame 8: pet fully gone; only the dark round hole remains, optionally starting to close.",
            "CRITICAL FRAMING: place each pose HORIZONTALLY CENTERED within its own equal-width slot. The pet's horizontal center must stay the SAME in every frame — it moves only UP and DOWN and changes limb pose, it must NOT drift left or right across the row.",
            "Leave a clear empty margin between adjacent frames so poses never touch, overlap, or get clipped by the next slot.",
            "Keep all 8 poses the SAME apparent body size (except where the pet is partly underground); do not draw some frames larger than others.",
            "The hole is a flat dark ellipse fixed on the ground and is the only ground element allowed; no other floor, cast shadow, dust, or scenery.",
            "Each frame must be a CLEARLY DIFFERENT pose along this jump-and-dive arc. Keep the same character identity, palette, proportions, and props while the pet is visible.",
        ],
    ),
    "appear": (
        8,
        "Active dig-out emerge: from a hole the pet springs straight upward, arms bursting out first, then leaps clear with limbs spread, landing and settling into a confident standing pose as the hole closes.",
        [
            "This is an ACTION, not a rigid rise. The pet must visibly MOVE its body: do NOT just raise a stiff standing pose straight up.",
            "Frame 1: only a dark round hole on the ground; pet not yet visible, or just hands/beret tip bursting out.",
            "Frame 2-3: pet PUSHES up out of the hole — arms reaching up and out, head and shoulders bursting through, dynamic upward motion.",
            "Frame 4-5: pet SPRINGS clear — body launches straight UP out of the hole, legs kicking free, limbs spread in a lively mid-air pose.",
            "Frame 6-7: pet comes DOWN and lands — knees bent on landing, arms out for balance, absorbing the jump.",
            "Frame 8: pet settles into a confident upright standing pose; the hole has shrunk or closed.",
            "CRITICAL FRAMING: place each pose HORIZONTALLY CENTERED within its own equal-width slot. The pet's horizontal center must stay the SAME in every frame — it moves only UP and DOWN and changes limb pose, it must NOT drift left or right across the row.",
            "Leave a clear empty margin between adjacent frames so poses never touch, overlap, or get clipped by the next slot.",
            "Keep all 8 poses the SAME apparent body size (except where the pet is partly underground); do not draw some frames larger than others.",
            "The hole is a flat dark ellipse fixed on the ground and is the only ground element allowed; no other floor, cast shadow, dust, or scenery.",
            "Each frame must be a CLEARLY DIFFERENT pose along this burst-and-land arc. Keep the same character identity, palette, proportions, and props while the pet is visible.",
        ],
    ),
}


def build_prompt(state: str, frames: int, action: str, requirements: list[str]) -> str:
    reqs = "\n".join(f"- {line}" for line in requirements)
    return f"""Create one horizontal animation strip for Codex pet `klee`, state `{state}`.

Use the attached canonical base for identity.

Output exactly {frames} full-body frames in one left-to-right row on flat pure {CHROMA}. Treat the row as {frames} invisible equal-width slots: one centered complete pose per slot, evenly spaced, with no overlap, clipping, empty slots, labels, or borders.

Identity: same pet in every frame: {PET_NOTES}. Preserve silhouette, face, proportions, markings, palette, material, style, and props.
Style: {STYLE_CONTRACT}
Animation continuity: keep apparent pet scale and baseline stable within the row unless the state itself intentionally changes vertical position. Move the pose within the slot instead of redrawing the pet larger or smaller frame to frame.

State action: {action}

State requirements:
{reqs}

Clean extraction: crisp opaque edges, safe padding, no scenery, text, guide marks, checkerboard, shadows, glows, motion blur, speed lines, dust, detached effects, stray pixels, or chroma-key colors inside the pet."""


def make_reference_b64(size: int = 512) -> str:
    img = QImage(str(BASE_IMAGE))
    small = img.scaled(
        size, size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    small.save(buf, "PNG")
    return base64.b64encode(buf.data().data()).decode()


def generate_state(state: str, ref_b64: str, retries: int = 3) -> Path:
    frames, action, requirements = STATES[state]
    prompt = build_prompt(state, frames, action, requirements)
    output_path = OUTPUT_DIR / f"{state}_strip.png"

    for attempt in range(retries):
        try:
            response = httpx.post(
                f"{BASE_URL}/v1/images/generations",
                headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": MODEL,
                    "prompt": prompt,
                    "n": 1,
                    "size": "1536x1024",
                    "quality": "high",
                    "background": "transparent",
                    "image": {"type": "base64", "media_type": "image/png", "data": ref_b64},
                },
                timeout=300,
            )
            if response.status_code in (524, 502, 503, 429):
                raise httpx.ReadTimeout(f"Server returned {response.status_code}")
            response.raise_for_status()

            data = response.json()
            img_data = data["data"][0]
            if "b64_json" in img_data:
                output_path.write_bytes(base64.b64decode(img_data["b64_json"]))
            elif "url" in img_data:
                r2 = httpx.get(img_data["url"], timeout=60)
                output_path.write_bytes(r2.content)
            else:
                raise ValueError(f"Unexpected response: {list(img_data.keys())}")

            print(f"Saved: {output_path}")
            return output_path

        except (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError) as e:
            if attempt < retries - 1:
                wait = 15 * (attempt + 1)
                print(f"  Attempt {attempt+1} failed: {type(e).__name__}. Retry in {wait}s...")
                time.sleep(wait)
            else:
                raise


if __name__ == "__main__":
    if not API_KEY:
        print("ERROR: set the LUMINAI_API_KEY environment variable first.")
        sys.exit(1)
    app = QApplication(sys.argv)
    targets = sys.argv[1:] if len(sys.argv) > 1 else list(STATES.keys())
    ref_b64 = make_reference_b64()
    print(f"Reference loaded ({len(ref_b64)} b64 chars)")
    for state in targets:
        if state not in STATES:
            print(f"Unknown state: {state} (valid: {list(STATES.keys())})")
            continue
        print(f"Generating {state}...")
        generate_state(state, ref_b64)
    print("Done!")
