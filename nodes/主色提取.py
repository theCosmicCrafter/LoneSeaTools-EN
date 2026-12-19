import torch
import numpy as np
from PIL import Image
from collections import defaultdict

class ExtractDominantColor:
    @classmethod
    def INPUT_TYPES(cls):
        # Version-compatible slider definition
        slider_config = {
            "min": 1,
            "max": 16,
            "step": 1
        }
        if hasattr(torch, 'version') and torch.version.__version__ >= "2.0":  # version feature detection
            slider_config["display"] = "slider"
        
        return {
            "required": {
                "image": ("IMAGE",),
                "downsample_factor": ("INT", dict({"default": 8}, **slider_config)),
                "color_tolerance": ("INT", {
                    "default": 15,
                    "min": 0,
                    "max": 100,
                    "step": 1,
                    "display": "slider" if hasattr(torch, 'version') else "number"
                }),
            },
        }

    RETURN_TYPES = ("STRING",)  # explicit single output
    RETURN_NAMES = ("dominant_hex",)
    FUNCTION = "extract_color"
    CATEGORY = "💧Goohai Toolbox/Color"

    def extract_color(self, image, downsample_factor, color_tolerance):
        # multi-version tensor compatibility
        if isinstance(image, torch.Tensor):
            img_np = image.cpu().numpy()[0] * 255
        else:  # compat with possible older data formats
            img_np = np.array(image) * 255
        
        # validate image data
        img_np = np.clip(img_np, 0, 255).astype(np.uint8)
        img = Image.fromarray(img_np.squeeze())

        # safe downsampling
        w, h = img.size
        new_size = (
            max(w // downsample_factor, 4),
            max(h // downsample_factor, 4)
        )
        img = img.resize(new_size, Image.Resampling.LANCZOS)

        # color processing pipeline
        pixels = np.array(img)
        if pixels.ndim == 3 and pixels.shape[-1] == 4:
            pixels = self._handle_alpha_channel(pixels)
        pixels = pixels.reshape(-1, 3)

        # smart color filtering
        filtered = [p for p in pixels if not self._is_extreme_color(p)]
        if not filtered:  # fallback
            filtered = pixels

        # precise color counting
        color_counts = defaultdict(int)
        for p in filtered:
            q = self._quantize_color(p, color_tolerance)
            color_counts[q] += 1

        dominant = max(color_counts, key=lambda k: (color_counts[k], sum(k)))  # sort by frequency+brightness
        return (f"#{dominant[0]:02X}{dominant[1]:02X}{dominant[2]:02X}",)

    def _handle_alpha_channel(self, pixels):
        """Optimized transparent-channel handling"""
        alpha = pixels[..., 3:] / 255.0
        rgb = pixels[..., :3].astype(np.float32)
        blended = (rgb * alpha).astype(np.uint8)
        return blended

    def _is_extreme_color(self, pixel):
        """Filter out extreme colors"""
        avg = np.mean(pixel)
        return avg < 15 or avg > 240

    def _quantize_color(self, color, tolerance):
        """Precise color quantization"""
        if tolerance == 0:
            return tuple(color)
        return tuple((c // tolerance) * tolerance for c in color)

NODE_CLASS_MAPPINGS = {"ExtractDominantColor": ExtractDominantColor}
NODE_DISPLAY_NAME_MAPPINGS = {"ExtractDominantColor": "Goohai - Dominant Color Extract (multi-version)"}