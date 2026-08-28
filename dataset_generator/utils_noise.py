# dataset_generator/utils_noise.py
import cv2
import numpy as np
import random

def inject_orbital_starfield(image: np.ndarray, num_stars: int = 40) -> np.ndarray:
    """
    Injects realistic Gaussian PSF stars into deep-space black regions.
    """
    h, w, c = image.shape
    star_layer = np.zeros((h, w), dtype=np.float32)
    
    # Identify dark background mask (radiance near zero)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    deep_space_mask = gray < 15

    # Scatter Gaussian PSF starlight points
    for _ in range(num_stars):
        cx = random.randint(0, w - 1)
        cy = random.randint(0, h - 1)
        if deep_space_mask[cy, cx]:
            intensity = random.uniform(120, 255)
            sigma = random.uniform(0.6, 1.4)
            # Create small 5x5 Gaussian patch
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < h and 0 <= nx < w and deep_space_mask[ny, nx]:
                        dist_sq = dx * dx + dy * dy
                        val = intensity * np.exp(-dist_sq / (2.0 * sigma * sigma))
                        star_layer[ny, nx] = min(255.0, star_layer[ny, nx] + val)

    # Blend stars into RGB
    noisy_img = image.copy().astype(np.float32)
    for ch in range(3):
        noisy_img[:, :, ch] += star_layer
    return np.clip(noisy_img, 0, 255).astype(np.uint8)