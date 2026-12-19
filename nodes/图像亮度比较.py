import torch
import numpy as np
from PIL import Image, ImageOps
import folder_paths

class GoohaiBrightnessCompare:

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image1": ("IMAGE",),
                "threshold": ("INT", {
                    "default": 128,
                    "min": 0,
                    "max": 255,
                    "step": 1
                }),
            },
            "optional": {
                "mask1": ("MASK",),
                "image2": ("IMAGE",),
                "mask2": ("MASK",),
            }
        }

    RETURN_TYPES = ("BOOLEAN",)
    RETURN_NAMES = ("result",)
    FUNCTION = "compare_brightness"
    CATEGORY = "💧Goohai Toolbox/Image"

    def calculate_brightness(self, image, mask=None):
        # Convert to PIL image
        i = 255. * image.cpu().numpy().squeeze()
        img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
        
        # Convert to grayscale
        gray_img = ImageOps.grayscale(img)
        np_img = np.array(gray_img)
        
        # Process mask
        if mask is not None:
            mask_np = mask.cpu().numpy().squeeze()
            mask_np = (mask_np * 255).astype(np.uint8)
            if np.all(mask_np == 0):
                valid_pixels = np_img.flatten()
            else:
                mask_resized = Image.fromarray(mask_np).resize(gray_img.size)
                mask_array = np.array(mask_resized) > 128
                valid_pixels = np_img[mask_array]
        else:
            valid_pixels = np_img.flatten()
        
        return np.mean(valid_pixels) if len(valid_pixels) > 0 else 0.0

    def compare_brightness(self, image1, threshold, image2=None, mask1=None, mask2=None):
        # Single-image comparison
        image2 = image1 if image2 is None else image2
        
        # Compute brightness
        b1 = self.calculate_brightness(image1, mask1)
        b2 = self.calculate_brightness(image2, mask2)
        
        # Compare
        return (bool((b1 > b2) and ((b1 - b2) > threshold)), )

NODE_CLASS_MAPPINGS = {
    "孤海图像亮度比较": GoohaiBrightnessCompare
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海图像亮度比较": "Goohai - Brightness Compare"
}