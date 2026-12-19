import numpy as np
import torch

class GuHaiMaskDetect:
    """
    Goohai Mask Detection
    Input mask auto-detects valid area
    """
    
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mask": ("MASK",),
                "filter_minimum": ("FLOAT", {
                    "default": 3.0,
                    "min": 0.0,
                    "max": 10.0,
                    "step": 0.1,
                    "display": "slider"
                }),
            }
        }

    RETURN_TYPES = ("BOOLEAN",)
    RETURN_NAMES = ("Whether mask exists",)
    FUNCTION = "detect"
    CATEGORY = "💧 Goohai Toolbox/Mask"

    def detect(self, mask, filter_min_value):
        # Convert mask to numpy array
        mask_np = mask.cpu().numpy().squeeze()
        
        # Determine if there are pixels greater than 0.5
        has_mask = np.any(mask_np > 0.5)
        
        # Return directly when filtering minimum value is 0
        if filter_min_value == 0:
            return (bool(has_mask),)  # Fix bracket closure
        
        # Case requiring area calculation
        if has_mask:
            # Calculate effective area (pixel_value>0.5 considered valid)
            valid_area = np.sum(mask_np > 0.5)
            total_pixels = mask_np.size
            area_ratio = (valid_area / total_pixels) * 100
            
            # Determine if the area reaches the threshold
            return (bool(area_ratio >= filter_min_value),)  # Fix bracket closure
        
        return (False,)

NODE_CLASS_MAPPINGS = {
    "GuHaiMaskDetect": GuHaiMaskDetect
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuHaiMaskDetect": "Goohai Mask Detection"
}
