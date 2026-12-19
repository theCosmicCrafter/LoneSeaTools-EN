import torch
import numpy as np
import math

class RotateImageNode:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "angle": (["-90", "0", "90", "180"], {"default": "0"})
            }
        }
    
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "rotate_image"
    CATEGORY = "💧Goohai Toolbox/Image"
    DESCRIPTION = "Goohai - Rotate Image node"

    def rotate_image(self, image, angle):
        angle = int(angle)
        
        # 0 deg returns the source
        if angle == 0:
            return (image,)
        
        # To tensor format (B,H,W,C)
        image_tensor = image.clone().detach()
        
        # Rotation ops
        rotations = {
            90: lambda x: torch.rot90(x, k=-1, dims=[1,2]),    # clockwise 90
            -90: lambda x: torch.rot90(x, k=1, dims=[1,2]),  # counter-clockwise 90
            180: lambda x: torch.rot90(torch.rot90(x, k=1, dims=[1,2]), k=1, dims=[1,2])  # 180 degrees
        }
        
        # Run the rotation
        rotated = rotations[angle](image_tensor)
        
        return (rotated,)

# Node registration
NODE_CLASS_MAPPINGS = {
    "RotateImageNode": RotateImageNode
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "RotateImageNode": "Goohai - Rotate Image"
}