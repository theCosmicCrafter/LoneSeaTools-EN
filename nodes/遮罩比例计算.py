import torch

class lonely_sea_mask_ratio_calculation:

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mask": ("MASK",),
                "expand_percentage": ("FLOAT", {"default": 20, "min": 0, "max": 1000, "step": 0.1}),
                "blur_percentage": ("FLOAT", {"default": 5, "min": 0, "max": 1000, "step": 0.1}),
            }
        }

    RETURN_TYPES = ("INT", "FLOAT", "INT", "FLOAT")
    RETURN_NAMES = ("Expand Integer", "Expand Float", "Blur int", "Blur float")
    FUNCTION = "calculate"
    CATEGORY = "💧 Goohai Toolbox/Mask"

    def calculate(self, mask, expand_pct, blur_percentage):
        # Extract valid mask width (white area)
        mask_2d = mask.squeeze(0)
        binary_mask = (mask_2d >= 0.5)
        valid_columns = torch.any(binary_mask, dim=0)
        valid_indices = torch.nonzero(valid_columns)
        
        if valid_indices.numel() == 0:
            width = 0
        else:
            left = valid_indices.min().item()
            right = valid_indices.max().item()
            width = float(right - left + 1)

        # Calculate double-precision value
        expand_float = int(width * expand_pct / 100)
        expand_int = int(expand_float)
        blur_float = int(width * blur_percentage / 100)
        blur_integer = int(blur_float)

        return (expand_int, expand_float, blur_integer, blur_float)

NODE_CLASS_MAPPINGS = {
    "孤海遮罩比例计算": lonely_sea_mask_ratio_calculation
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海遮罩比例计算": "Goohai mask ratio calculation"
}
