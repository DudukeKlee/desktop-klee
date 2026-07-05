"""Process generated sprite strips into clean transparent frames.

For each strip:
1. Remove the magenta chroma-key background (make transparent)
2. Detect each character by column-occupancy runs (NOT equal slots — the model
   does not place characters on an exact grid, so equal splitting cuts them up)
3. Crop each detected character, scale with a shared factor, align center+baseline
4. Save individual frames + a repacked uniform sprite sheet
"""
import sys
from pathlib import Path

from PyQt6.QtGui import (
    QImage, QPainter, QTransform, qRed, qGreen, qBlue, qAlpha, qRgba,
)
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication


GENERATED_DIR = Path(__file__).parent.parent / "assets" / "sprites" / "generated"
OUTPUT_DIR = Path(__file__).parent.parent / "assets" / "sprites" / "processed"

# strip name -> expected frame count
STRIPS = {
    "idle": 8,
    "idle_turn": 8,
    "idle_look": 8,
    "run_right": 8,
    "eat": 8,
    "disappear": 8,
    "appear": 8,
}

# Strips where the character intentionally moves vertically (sinks into / rises
# out of a hole). For these, every frame must share ONE global vertical window
# (the ground/hole stays put at the bottom) instead of per-frame bottom-align,
# otherwise the rising/sinking motion is flattened back onto the baseline.
VERTICAL = {"disappear", "appear"}

# Output cell size (each frame normalized to this)
CELL_W = 192
CELL_H = 208

# Magenta chroma key — anything close to this becomes transparent
CHROMA = (255, 0, 255)
CHROMA_TOLERANCE = 80


def is_chroma(r: int, g: int, b: int) -> bool:
    return (
        abs(r - CHROMA[0]) < CHROMA_TOLERANCE
        and g < CHROMA_TOLERANCE
        and abs(b - CHROMA[2]) < CHROMA_TOLERANCE
    )


def remove_chroma(img: QImage) -> QImage:
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = img.width(), img.height()
    for y in range(h):
        for x in range(w):
            px = img.pixel(x, y)
            if is_chroma(qRed(px), qGreen(px), qBlue(px)):
                img.setPixel(x, y, qRgba(0, 0, 0, 0))
    return img


def column_occupancy(img: QImage) -> list[int]:
    """Non-transparent pixel count per column (subsampled rows for speed)."""
    w, h = img.width(), img.height()
    cols = []
    for x in range(w):
        cnt = 0
        for y in range(0, h, 3):
            if qAlpha(img.pixel(x, y)) > 20:
                cnt += 1
        cols.append(cnt)
    return cols


def find_content_runs(cols: list[int], threshold: int = 2, min_gap: int = 8) -> list[tuple[int, int]]:
    """Find horizontal runs of content, merging runs separated by tiny gaps."""
    runs = []
    in_run = False
    start = 0
    gap = 0
    for x, c in enumerate(cols):
        if c > threshold:
            if not in_run:
                start = x
                in_run = True
            gap = 0
        else:
            if in_run:
                gap += 1
                if gap >= min_gap:
                    runs.append((start, x - gap + 1))
                    in_run = False
    if in_run:
        runs.append((start, len(cols)))
    return runs


def split_run_at_valleys(cols: list[int], run: tuple[int, int], splits: int) -> list[tuple[int, int]]:
    """Split a single wide run into `splits` sub-runs at the lowest-occupancy
    columns. Useful when two adjacent poses touch and become one run."""
    x0, x1 = run
    if splits <= 1 or x1 - x0 < splits * 4:
        return [run]
    # Score each interior column by (low occupancy + distance from nearest cut so far).
    slot = (x1 - x0) / splits
    cuts = []
    for k in range(1, splits):
        ideal = int(x0 + k * slot)
        # Look for the local minimum in a window around the ideal cut point.
        window = max(3, int(slot * 0.25))
        lo = max(x0 + 1, ideal - window)
        hi = min(x1 - 1, ideal + window)
        best_x, best_c = ideal, cols[ideal] if 0 <= ideal < len(cols) else 999
        for x in range(lo, hi + 1):
            if x < len(cols) and cols[x] < best_c:
                best_c = cols[x]
                best_x = x
        cuts.append(best_x)
    edges = [x0] + cuts + [x1]
    return [(edges[i], edges[i + 1]) for i in range(splits)]


def vertical_bounds(img: QImage, x0: int, x1: int):
    """Top and bottom of content in column range."""
    h = img.height()
    min_y, max_y = h, 0
    for y in range(h):
        for x in range(x0, x1):
            if qAlpha(img.pixel(x, y)) > 20:
                min_y = min(min_y, y)
                max_y = max(max_y, y)
                break
    if min_y > max_y:
        return None
    return min_y, max_y + 1


def horizontal_bounds(img: QImage, x0: int, x1: int):
    """Left and right of content within a column range (full height)."""
    h = img.height()
    min_x, max_x = x1, x0
    for x in range(x0, x1):
        for y in range(0, h, 3):
            if qAlpha(img.pixel(x, y)) > 20:
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                break
    if min_x > max_x:
        return None
    return min_x, max_x + 1


def process_strip(name: str, frame_count: int):
    src = GENERATED_DIR / f"{name}_strip.png"
    if not src.exists():
        print(f"  Skip {name}: {src} not found")
        return

    img = remove_chroma(QImage(str(src)))
    W = img.width()
    vertical = name in VERTICAL

    if vertical:
        # Vertical animations (dig in/out) can't use content detection: frames
        # that are just a hole have almost no pixels, and adjacent jump poses
        # merge. Split into `frame_count` equal-width slots instead; the model
        # places these poses evenly enough across the strip. Within each slot we
        # record the content's true vertical position so the rise/sink reads,
        # but tighten the x-range so each pose centers cleanly.
        slot = W / frame_count
        boxes = []
        for i in range(frame_count):
            sx0 = int(i * slot)
            sx1 = int((i + 1) * slot)
            hb = horizontal_bounds(img, sx0, sx1)
            vb = vertical_bounds(img, sx0, sx1)
            if hb is None or vb is None:
                boxes.append((sx0, 0, sx1, img.height()))
            else:
                boxes.append((hb[0], vb[0], hb[1], vb[1]))
    else:
        cols = column_occupancy(img)
        runs = find_content_runs(cols)
        if len(runs) < frame_count:
            # Some adjacent poses touched and got merged into fewer runs than
            # expected. Split the widest runs at their occupancy valleys until
            # the count matches.
            print(f"  WARNING {name}: detected {len(runs)} runs, splitting the widest to reach {frame_count}")
            runs = list(runs)
            while len(runs) < frame_count:
                # Find the widest run and split it in two at a valley.
                widest_i = max(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
                sub = split_run_at_valleys(cols, runs[widest_i], 2)
                if len(sub) < 2:
                    break  # can't split further
                runs = runs[:widest_i] + sub + runs[widest_i + 1:]
            if len(runs) < frame_count:
                # As a last resort fall back to equal-width slotting.
                print(f"  WARNING {name}: valley-split reached {len(runs)}, falling back to equal slots")
                first_x = next((x for x, c in enumerate(cols) if c > 2), 0)
                last_x = next((x for x in range(len(cols) - 1, -1, -1) if cols[x] > 2), W - 1)
                span = last_x - first_x + 1
                slot = span / frame_count
                runs = [
                    (int(first_x + i * slot), int(first_x + (i + 1) * slot))
                    for i in range(frame_count)
                ]
        elif len(runs) > frame_count:
            print(f"  WARNING {name}: detected {len(runs)} runs, expected {frame_count} — keeping first {frame_count}")
            runs = runs[:frame_count]
        # Build per-character bounding boxes
        boxes = []
        for (x0, x1) in runs:
            # Tighten horizontally to actual content within the slot so
            # adjacent poses don't crowd the neighbouring frame.
            hb = horizontal_bounds(img, x0, x1)
            if hb is not None:
                x0, x1 = hb
            vb = vertical_bounds(img, x0, x1)
            if vb is None:
                continue
            y0, y1 = vb
            boxes.append((x0, y0, x1, y1))

    if not boxes:
        print(f"  {name}: no characters found")
        return

    # Shared scale based on the tallest/widest SINGLE pose so none clips. For
    # vertical animations this is the standing-pose height (not the whole jump
    # window), so the character stays the same on-screen size as idle/eat/run.
    max_w = max(b[2] - b[0] for b in boxes)
    max_h = max(b[3] - b[1] for b in boxes)
    scale = min((CELL_W - 10) / max_w, (CELL_H - 10) / max_h)

    if vertical:
        # Ground line = the lowest content across the strip (where the hole sits).
        # Each frame is bottom-referenced to this line so the hole stays put and
        # a pose that jumps up floats above the ground by its true (scaled) gap;
        # anything that rises past the cell top is simply clipped, which reads as
        # the pet briefly leaping out of frame.
        ground = max(b[3] for b in boxes)

    n = len(boxes)
    frames_dir = OUTPUT_DIR / name
    frames_dir.mkdir(parents=True, exist_ok=True)
    sheet = QImage(CELL_W * n, CELL_H, QImage.Format.Format_ARGB32)
    sheet.fill(0)

    for i, (bx0, by0, bx1, by1) in enumerate(boxes):
        cropped = img.copy(bx0, by0, bx1 - bx0, by1 - by0)
        dw = max(1, int((bx1 - bx0) * scale))
        dh = max(1, int((by1 - by0) * scale))
        scaled = cropped.scaled(
            dw, dh,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        frame_img = QImage(CELL_W, CELL_H, QImage.Format.Format_ARGB32)
        frame_img.fill(0)
        painter = QPainter(frame_img)
        ox = (CELL_W - dw) // 2          # horizontal center
        if vertical:
            # Preserve each pose's height off the ground (scaled).
            gap = int((ground - by1) * scale)
            oy = CELL_H - dh - gap
        else:
            oy = CELL_H - dh             # bottom-align (feet planted)
        painter.drawImage(ox, oy, scaled)
        painter.end()

        frame_img.save(str(frames_dir / f"frame_{i:02d}.png"))
        sp = QPainter(sheet)
        sp.drawImage(i * CELL_W, 0, frame_img)
        sp.end()

    sheet.save(str(OUTPUT_DIR / f"{name}.png"))
    print(f"  {name}: {n} frames -> {OUTPUT_DIR / f'{name}.png'}")


def mirror_strip(src_name: str, dst_name: str):
    """Create a horizontally mirrored copy, preserving frame order."""
    src = QImage(str(OUTPUT_DIR / f"{src_name}.png"))
    w, h = src.width(), src.height()
    n = w // CELL_W
    out = QImage(w, h, QImage.Format.Format_ARGB32)
    out.fill(0)
    painter = QPainter(out)
    for i in range(n):
        frame = src.copy(i * CELL_W, 0, CELL_W, h)
        flipped = frame.transformed(QTransform().scale(-1, 1))
        painter.drawImage(i * CELL_W, 0, flipped)
    painter.end()
    out.save(str(OUTPUT_DIR / f"{dst_name}.png"))
    print(f"  {dst_name}: mirrored from {src_name} ({n} frames)")


def main():
    app = QApplication(sys.argv)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    targets = sys.argv[1:] if len(sys.argv) > 1 else list(STRIPS.keys())
    for name in targets:
        if name not in STRIPS:
            print(f"Unknown strip: {name}")
            continue
        print(f"Processing {name}...")
        process_strip(name, STRIPS[name])
    # Always regenerate run_left as a mirror of run_right when present
    if (OUTPUT_DIR / "run_right.png").exists():
        mirror_strip("run_right", "run_left")
    print("Done!")


if __name__ == "__main__":
    main()
