# -*- coding: utf-8 -*-
import torch
import numpy as np
from PIL import Image
import cv2

class guhai_mask_blur_gen_ratio:

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mask": ("MASK",),
                "growth_percentage": ("FLOAT", {"default": 0.0, "min": -500.0, "max": 1000.0, "step": 0.1}),
                "blur_percentage": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 500.0, "step": 0.1}),
                "fill_holes": ("BOOLEAN", {"default": False}),
                "rounded_corner_mode": ("BOOLEAN", {"default": False}),
            }
        }

    RETURN_TYPES = ("MASK", "MASK")
    RETURN_NAMES = ("mask", "Invert mask")
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Mask"

    def process(self, mask, grow_percentage, blur_percentage, fill_holes, corner_mode):
        # Convert tensor to numpy array
        mask_array = mask.cpu().numpy().squeeze() * 255
        image = Image.fromarray(mask_array.astype(np.uint8))
        width, height = image.size

        # Convert to OpenCV binary image
        opencv_image = np.array(image)
        _, binary_map = cv2.threshold(opencv_image, 127, 255, cv2.THRESH_BINARY)

        # Calculate the actual width of the white area
        white_pixels = np.where(binary_map == 255)
        if len(white_pixels[1]) > 0:
            min_x = np.min(white_pixels[1])
            max_x = np.max(white_pixels[1])
            white_area_width = max_x - min_x + 1  # Including edge pixels
        else:
            white_area_width = 0

        # Calculate the actual operation pixel value
        grow_pixels = int(white_area_width * abs(grow_percentage) / 100)
        blur_pixels = int(white_area_width * blur_percentage / 100)
        operation_type = cv2.MORPH_DILATE if grow_percentage > 0 else cv2.MORPH_ERODE

        # Morphological operation kernel
        kernel_type = cv2.MORPH_ELLIPSE if corner_mode else cv2.MORPH_RECT
        if grow_pixels > 0:
            kernel = cv2.getStructuringElement(kernel_type, (3, 3))
            binary_map = cv2.morphologyEx(binary_map, operation_type, kernel, iterations=grow_pixels)

        # Hole filling processing
        if fill_holes:
            fill_kernel = cv2.getStructuringElement(kernel_type, (5, 5))
            binary_map = cv2.morphologyEx(binary_map, cv2.MORPH_CLOSE, fill_kernel)

        # Adaptive Gaussian blur
        if blur_pixels > 0:
            blur_size = blur_pixels + 1 if blur_pixels % 2 == 0 else blur_pixels
            binary_map = cv2.GaussianBlur(binary_map, (blur_size, blur_size), 0)

        # Convert back to mask format
        result_mask = torch.from_numpy(binary_map.astype(np.float32) / 255.0).unsqueeze(0)
        return (result_mask, 1.0 - result_mask)

NODE_CLASS_MAPPINGS = {"GH_MaskGrowthBlur": guhai_mask_blur_gen_ratio}
NODE_DISPLAY_NAME_MAPPINGS = {"GH_MaskGrowthBlur": "Goohai Mask Blur Generation by Ratio"}
