import numpy as np
import torch
from PIL import Image, ImageFilter
from collections import defaultdict
import comfy
from scipy.ndimage import binary_dilation

class RemoveSolidBackground:
    """
    Goohai-Remove Solid Color Background v2.1
    Smart primary color detection and background removal
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "color_threshold": ("FLOAT", {
                    "default": 0.1,
                    "min": 0.0,
                    "max": 1.0,
                    "step": 0.01,
                    "display": "slider"
                }),
                "edge_sampling_density": ("INT", {
                    "default": 30,
                    "min": 10,
                    "max": 100,
                    "step": 5
                }),
                "remove_extension": ("INT", {
                    "default": 0,
                    "min": 0,
                    "max": 10,
                    "step": 1
                }),
                "blur_radius": ("FLOAT", {
                    "default": 0.5,
                    "min": 0.0,
                    "max": 5.0,
                    "step": 0.1,
                    "display": "slider"
                }),
            },
        }

    RETURN_TYPES = ("IMAGE", "MASK")
    RETURN_NAMES = ("Transparent Background Image", "mask")
    FUNCTION = "remove_background"
    CATEGORY = "💧 Goohai Toolbox/Image"

    def remove_background(self, image, color_threshold, edge_sampling_density, remove_expansion, blur_radius):
        # Convert image format
        image_pil = Image.fromarray((image[0].numpy() * 255).astype(np.uint8))
        
        # Detect main background color
        bg_color = self.detect_dominant_color(image_pil, edge_sampling_density)
        
        # Set actual threshold
        threshold = int(color_threshold * 255)
        
        # Execute background removal
        rgba_image = self.remove_color(image_pil, bg_color, threshold)
        
        # Process expansion and blur
        img_array = np.array(rgba_image)
        alpha = img_array[:, :, 3]
        
        # Remove expansion processing
        if remove_expansion > 0:
            mask = alpha == 0
            structure = np.ones((3,3), dtype=bool)
            mask = binary_dilation(mask, structure=structure, iterations=remove_expansion)
            alpha[mask] = 0
        
        # Blur processing
        if blur_radius > 0:
            alpha_pil = Image.fromarray(alpha).convert('L')
            alpha_blur = alpha_pil.filter(ImageFilter.GaussianBlur(radius=blur_radius))
            alpha = np.array(alpha_blur)
        
        # Update alpha channel
        img_array[:, :, 3] = alpha
        rgba_image = Image.fromarray(img_array)
        
        # Convert back to ComfyUI format
        result_image = torch.from_numpy(np.array(rgba_image).astype(np.float32) / 255.0)
        
        # Generate mask
        mask_array = alpha.astype(np.float32) / 255.0
        mask_tensor = torch.from_numpy(mask_array)
        
        return (result_image.unsqueeze(0), mask_tensor.unsqueeze(0))

    def detect_dominant_color(self, image, sample_step):
        """Improved Dominant Color Detection Algorithm"""
        width, height = image.size
        pixels = []
        
        # Edge sampling mode
        for y in [0, height-1]:
            for x in range(0, width, sample_step):
                pixels.append(image.getpixel((x, y)))
        
        for x in [0, width-1]:
            for y in range(0, height, sample_step):
                pixels.append(image.getpixel((x, y)))

        # Color quantization processing
        color_bins = defaultdict(list)
        for color in pixels:
            quantized = tuple(c // 51 for c in color[:3])
            color_bins[quantized].append(color)

        # Filter valid color intervals
        total_samples = len(pixels)
        valid_bins = {k: v for k, v in color_bins.items() if len(v)/total_samples > 0.1}

        # Find maximum color interval
        max_bin = max(valid_bins.values(), key=len) if valid_bins else max(color_bins.values(), key=len)
        dominant_color = np.mean(max_bin, axis=0)
        return tuple(dominant_color.astype(int))

    def remove_color(self, image, target_color, threshold):
        """Vectorized color removal algorithm"""
        img_array = np.array(image.convert("RGBA"))
        diff = np.sum(np.abs(img_array[:,:,:3] - target_color), axis=2)
        alpha = np.where(diff <= threshold, 0, 255)
        img_array[:,:,3] = alpha
        return Image.fromarray(img_array)

NODE_CLASS_MAPPINGS = {
    "RemoveSolidBackground_孤海V2": RemoveSolidBackground
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "RemoveSolidBackground_孤海V2": "Goohai - Remove Solid Background v2"
}
