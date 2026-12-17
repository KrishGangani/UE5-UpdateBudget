"""Write the Showcase water's tileable normal map (our own texture, so no third-party licence applies).

    python -I Tools/showcase/make_water_normal.py      -> UpdateBudget/ArtSource/generated/T_WaterRipples_N.png

The height field is a sum of sine waves whose wave vectors are whole numbers of cycles across the tile, so the texture
repeats with no seam. The normal is computed from the exact derivative of that sum, not from finite differences.
"""
import os

import numpy as np
from PIL import Image

SIZE = 1024
WAVES = 96
SEED = 7
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "UpdateBudget", "ArtSource", "generated",
                   "T_WaterRipples_N.png")


def main() -> None:
    rng = np.random.default_rng(SEED)
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64) / SIZE   # 0..1 across the tile
    dhdx = np.zeros((SIZE, SIZE))
    dhdy = np.zeros((SIZE, SIZE))
    for _ in range(WAVES):
        # Integer wave vectors (cycles per tile) keep the tile seamless; most waves travel roughly along +X (the "wind").
        cycles = rng.integers(2, 40)
        angle = rng.normal(0.0, 0.6)
        kx = int(round(cycles * np.cos(angle)))
        ky = int(round(cycles * np.sin(angle)))
        if kx == 0 and ky == 0:
            continue
        amplitude = 1.0 / (kx * kx + ky * ky) ** 0.75                # shorter waves are smaller
        phase = rng.uniform(0.0, 2.0 * np.pi)
        arg = 2.0 * np.pi * (kx * x + ky * y) + phase
        dhdx += amplitude * 2.0 * np.pi * kx * np.cos(arg)
        dhdy += amplitude * 2.0 * np.pi * ky * np.cos(arg)
    scale = 1.2 / np.percentile(np.hypot(dhdx, dhdy), 99)            # steepness: 99% of slopes below about 50 degrees
    n = np.dstack([-dhdx * scale, -dhdy * scale, np.ones((SIZE, SIZE))])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rgb = np.clip((n * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    Image.fromarray(rgb).save(OUT)
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
