from dataclasses import dataclass


@dataclass
class AnimationData:
    name: str
    frame_count: int
    fps: int = 10
    loop: bool = True
    repeat: int = 1  # for non-looping animations: how many times to play through


# Frame cell size for processed sprites
FRAME_WIDTH = 192
FRAME_HEIGHT = 208

# Animation states -> (sprite file in assets/sprites/processed/, frame count, fps, loop)
# Each processed sprite is a horizontal strip of FRAME_WIDTH x FRAME_HEIGHT cells.
ANIMATION_STATES = {
    "idle":      AnimationData(name="idle",      frame_count=8, fps=6,  loop=True),
    "run_right": AnimationData(name="run_right", frame_count=8, fps=10, loop=True),
    "run_left":  AnimationData(name="run_left",  frame_count=8, fps=10, loop=True),
    "eat":       AnimationData(name="eat",       frame_count=6, fps=4,  loop=False, repeat=2),
    # One-shot transition animations: dig into a hole (vanish) / pop out (appear).
    "disappear": AnimationData(name="disappear", frame_count=8, fps=10, loop=False, repeat=1),
    "appear":    AnimationData(name="appear",    frame_count=8, fps=10, loop=False, repeat=1),
}
