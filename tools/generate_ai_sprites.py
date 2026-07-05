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
        8,
        "Calm, cute grilled-fish eating sequence: the pet quietly holds up a grilled fish on a stick, takes two neat bites with small chewing between them, then finishes with a soft satisfied smile. The motion is subtle and endearing — NOT a cartoon feast.",
        [
            "This is a SUBTLE, CUTE eating loop. Keep the whole body relatively still — feet stay planted, the torso only sways very slightly. The animation carries mainly through arm position, mouth shape, cheek puff, and the fish shrinking.",
            "Frame breakdown (small, readable changes): (1) standing calmly, holding the grilled fish on a stick in front of the chest with both hands, small neutral smile. (2) fish raised gently to just below the mouth, small anticipatory smile. (3) mouth OPEN normally (not exaggerated) ready for the first bite, fish touching the lips. (4) FIRST bite: mouth closed on the fish, eyes softly closed, fish visibly missing a small chunk on top. (5) small chew: cheeks lightly puffed, tiny smile, fish still in hands. (6) mouth OPEN normally again for the second bite, fish now roughly half-eaten. (7) SECOND bite: mouth closed, eyes softly closed, only a small piece of fish left on the stick. (8) satisfied swallow: eyes closed in a soft closed-mouth smile, holding the mostly-empty stick, a tiny content look.",
            "The prop is a GRILLED FISH ON A STICK (烤鱼): brown/orange grilled body, dark grill marks, wooden skewer visible through it. Fish visibly SHRINKS in small steps: full in 1-3, missing a chunk in 4-5, half-eaten in 6, small stub in 7, mostly-empty stick in 8.",
            "DO NOT include ANY other prop, item, pet, mascot, sidekick, jumpy dumpty bomb rabbit, plushie, or floating object beside the pet. The ONLY objects allowed are the grilled fish on a stick and the empty stick.",
            "Do NOT exaggerate: no tiptoes, no hops, no over-the-head trophy pose, no huge cheek bulges, no dramatic lunges. Keep feet planted on the SAME baseline in every frame.",
            "Subtle secondary motion only: twintails and skirt may sway VERY slightly between frames — no wide flares.",
            "All 8 poses share the SAME apparent body size and the SAME baseline (feet on one horizontal line in every frame).",
            "Keep the same character identity, palette, and proportions across all frames.",
            "Do not draw speech bubbles, text, sparkles, motion lines, floor, shadows, or scenery.",
        ],
    ),
    "idle_turn": (
        8,
        "PLAYFUL twirling pirouette in place with lively secondary motion — not just a rotating mannequin. The pet SPINS on its toes with arms and skirt swinging, showing off, then lands back facing forward.",
        [
            "This is a DANCE-LIKE pirouette, not a mechanical rotation. Every frame has clearly different arm position, skirt shape, and hair position — never a stiff standing pose that just rotates.",
            "Frame breakdown (each visibly dynamic): (1) FACING FORWARD, up on TIPTOES, both arms lifted slightly outward like starting a twirl, skirt just beginning to lift, small smile. (2) TURNING RIGHT ~45° with arms sweeping out to the sides, skirt flaring outward on the trailing side, twintails whipping opposite the turn, one foot pivoting on tiptoe. (3) RIGHT-SIDE PROFILE mid-spin, arms extended in a T-pose or one high one low, skirt fanned out horizontally by the spin, hair streaming behind, feet almost floating. (4) BACK 3/4 view: seen from behind-right, arms still spread, skirt SWIRLING and puffed out around the legs, twintails swinging wide, one heel lifted. (5) STRAIGHT BACK view mid-twirl, both arms lifted overhead in a ballerina pose, skirt at maximum flare like an opened flower, twintails flung outward. (6) BACK-LEFT 3/4: arms coming down from overhead, skirt still puffed, one leg extended slightly out mid-spin. (7) LEFT-SIDE PROFILE landing phase, arms lowering to sides, skirt settling but still swishing, feet flat again. (8) FACING FORWARD landing pose with a small curtsy or bow — one foot forward, arms out slightly to the sides, skirt hem still moving, cheerful smile.",
            "SECONDARY MOTION is mandatory: skirt must visibly FLARE OUTWARD and settle across the arc, twintails must trail and whip opposite the spin direction, sleeves and beret's clover charm should also swing.",
            "Arms must MOVE across frames — they should not stay in the same position twice. Match the emotion: playful, showing off.",
            "The pet stays HORIZONTALLY CENTERED in its equal-width slot and does NOT drift left or right, but can lift off the baseline for the twirl (frames 3-5 clearly floating higher on tiptoes or airborne).",
            "Keep the same character identity, palette, and proportions across all frames.",
            "Do not draw motion lines, dust, sparkles, shadows, or scenery — the dynamic MOTION must come from body pose, hair, and skirt alone.",
        ],
    ),
    "idle_look": (
        8,
        "PLAYFUL, LIVELY curious look-around: the pet reacts to something on the right, leans and peeks with the whole upper body, then reacts to something on the left the same way. Whole body engages — not just the head.",
        [
            "This is a REACTIVE animation, not a stiff mannequin turning its head. Torso leans, one hand shades eyes or points, shoulders shift, feet shuffle.",
            "Frame breakdown (each visibly different): (1) FACING FORWARD, head straight, both hands relaxed at sides, feet flat, curious neutral expression — but the very start of interest (one eyebrow up). (2) HEARS SOMETHING to the RIGHT: head snaps right, eyes wide, one shoulder tilting toward that side, one foot starting to step. (3) LEANING FAR RIGHT to peek: whole upper body tilts right, one hand raised to shade eyes above forehead like scanning the horizon, opposite leg lifted onto tiptoe, twintails whipping right. (4) EASING BACK toward center: body upright again but still turned partly right, hand lowering, small pleased expression, feet flat. (5) HEARS SOMETHING to the LEFT: head snaps left with a surprised open-mouth, one hand pointing across the body to the left, opposite shoulder rising. (6) LEANING FAR LEFT to peek: whole upper body tilts left, hand shading eyes on the other side, tiptoeing on the opposite foot from frame 3, twintails whipping left. (7) EASING BACK toward center: body upright, hand lowering, a satisfied grin as if solving a mystery. (8) FACING FORWARD again with hands clasped in front, feet planted, HAPPY smile — clearly a payoff frame not a copy of frame 1.",
            "SECONDARY MOTION is mandatory: twintails swing OPPOSITE the head/body direction in every peek frame; skirt hem swings with body lean; one heel visibly lifts off the ground in the two big peek frames (3 and 6).",
            "Facial expressions must change: neutral curious → surprise → focused peek → pleased → surprise → focused peek → satisfied → happy grin.",
            "The pet stays HORIZONTALLY CENTERED in its equal-width slot; body leans but the character's overall footprint stays within the slot.",
            "Keep the same character identity, palette, and proportions across all frames.",
            "Do not draw motion lines, dust, sparkles, shadows, or scenery — motion comes from body pose, arms, twintails, and skirt.",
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

STRICT SEPARATION RULE: leave a clear empty margin (roughly 10-20% of a slot's width) of pure {CHROMA} between every pair of adjacent poses. Never let two poses touch, overlap, or share silhouette. Never let one pose spill into the next slot. If a pose has a raised arm, extended prop, or trailing hair, keep it inside its own slot with room to spare.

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
                    "image": {"type": "base64", "media_type": "image/png", "data": ref_b64},
                },
                timeout=300,
            )
            if response.status_code in (524, 502, 503, 429):
                raise httpx.ReadTimeout(f"Server returned {response.status_code}")
            if response.status_code >= 400:
                print(f"  HTTP {response.status_code} body: {response.text[:800]}")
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
