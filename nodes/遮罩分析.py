from comfy.sd import *
import numpy as np
import torch
import comfy.utils

class guhai_mask_analysis:
    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "mask": ("MASK",),
                "expand_up_percentage": ("INT", {"default": 0, "min": -90, "max": 1000, "step": 1, "display": "Expand Up %"}),
                "expand_down_percentage": ("INT", {"default": 0, "min": -90, "max": 1000, "step": 1, "display": "Expand Down %"}),
                "expand_left_percentage": ("INT", {"default": 0, "min": -90, "max": 1000, "step": 1, "display": "Expand Left %"}),
                "right_expand_percentage": ("INT", {"default": 0, "min": -90, "max": 1000, "step": 1, "display": "Right expand%"}),
            }
        }

    RETURN_TYPES = ("MASK", "INT", "INT", "INT", "INT", "INT", "INT")
    RETURN_NAMES = ("mask", "Canvas Width", "Canvas Height", "Mask Width", "Mask Height", "Mask Center X", "Mask Center Y")
    CATEGORY = "💧 Goohai Toolbox/Mask"
    FUNCTION = "analyze_mask"

    def analyze_mask(self, mask, top_expand_pct, bottom_expand_pct, left_expand_pct, right_expand_pct):
        # Convert original mask
        mask_np = mask.cpu().numpy()[0]
        orig_h, orig_w = mask_np.shape
        new_mask = np.zeros_like(mask_np)

        # Get original valid region
        y_indices, x_indices = np.where(mask_np >= 0.5)
        
        if len(x_indices) == 0 or len(y_indices) == 0:
            new_mask = mask_np
            return (mask, int(orig_w), int(orig_h), int(orig_w), int(orig_h), 
                    int(orig_w//2), int(orig_h//2))
        
        # Calculate original valid region
        x_min, x_max = np.min(x_indices), np.max(x_indices)
        y_min, y_max = np.min(y_indices), np.max(y_indices)
        orig_mask_w = x_max - x_min + 1
        orig_mask_h = y_max - y_min + 1
        
        # Initialize expansion/contraction amount
        top_ext = 0
        bottom_ext = 0
        left_ext = 0
        right_ext = 0
        
        # Process vertical direction (top and bottom)
        if top_expand_pct < 0 or bottom_expand_pct < 0:
            # Calculate the total shrinkage percentage in the vertical direction (take the positive value)
            total_vertical_shrink = max(0, -top_expand_pct) + max(0, -bottom_expand_pct)
            
            if total_vertical_shrink > 0:
                # Calculate the maximum allowable shrinkage amount (retain at least 10%)
                max_shrink_h = orig_mask_h * 0.9
                
                if total_vertical_shrink > max_shrink_h:
                    # Distribute shrinkage proportionally
                    scale = max_shrink_h / total_vertical_shrink
                    top_ext = -int(max(0, -top_expand_pct) * scale)
                    bottom_ext = -int(max(0, -bottom_expand_pct) * scale)
                else:
                    top_ext = top_expand_pct
                    bottom_ext = bottom_expand_pct
        else:
            top_ext = top_expand_pct
            bottom_ext = bottom_expand_pct
            
        # Process horizontal direction (left/right)
        if left_expand_pct < 0 or right_expand_pct < 0:
            # Calculate the total shrinkage percentage in the horizontal direction (take the positive value)
            total_horizontal_shrink = max(0, -left_expand_pct) + max(0, -right_expand_pct)
            
            if total_horizontal_shrink > 0:
                # Calculate the maximum allowable shrinkage amount (retain at least 10%)
                max_shrink_w = orig_mask_w * 0.9
                
                if total_horizontal_shrink > max_shrink_w:
                    # Distribute shrinkage proportionally
                    scale = max_shrink_w / total_horizontal_shrink
                    left_ext = -int(max(0, -left_expand_pct) * scale)
                    right_ext = -int(max(0, -right_expand_pct) * scale)
                else:
                    left_ext = left_expand_pct
                    right_ext = right_expand_pct
        else:
            left_ext = left_expand_pct
            right_ext = right_expand_pct
        
        # Process positive expansion and negative shrinkage
        top_ext_val = int(orig_mask_h * abs(top_ext) / 100) * (-1 if top_ext < 0 else 1)
        bottom_ext_val = int(orig_mask_h * abs(bottom_ext) / 100) * (-1 if bottom_ext < 0 else 1)
        left_ext_val = int(orig_mask_w * abs(left_ext) / 100) * (-1 if left_ext < 0 else 1)
        right_ext_val = int(orig_mask_w * abs(right_ext) / 100) * (-1 if right_ext < 0 else 1)
        
        # Calculate the new area boundary (limited within the canvas range)
        new_y_min = max(0, y_min - (top_ext_val if top_ext_val > 0 else 0) + (abs(top_ext_val) if top_ext_val < 0 else 0))
        new_y_max = min(orig_h-1, y_max + (bottom_ext_val if bottom_ext_val > 0 else 0) - (abs(bottom_ext_val) if bottom_ext_val < 0 else 0))
        new_x_min = max(0, x_min - (left_ext_val if left_ext_val > 0 else 0) + (abs(left_ext_val) if left_ext_val < 0 else 0))
        new_x_max = min(orig_w-1, x_max + (right_ext_val if right_ext_val > 0 else 0) - (abs(right_ext_val) if right_ext_val < 0 else 0))
        
        # Ensure boundaries are valid
        if new_y_min > new_y_max:
            new_y_min, new_y_max = y_min, y_max
        if new_x_min > new_x_max:
            new_x_min, new_x_max = x_min, x_max

        # Create expanded/shrunk mask
        new_mask[new_y_min:new_y_max+1, new_x_min:new_x_max+1] = 1.0

        # Back to tensor format
        new_mask_tensor = torch.from_numpy(new_mask).unsqueeze(0)

        # Calculate new parameters
        new_mask_w = new_x_max - new_x_min + 1
        new_mask_h = new_y_max - new_y_min + 1
        new_center_x = (new_x_min + new_x_max) // 2
        new_center_y = (new_y_min + new_y_max) // 2

        return (
            new_mask_tensor,
            int(orig_w),
            int(orig_h),
            int(new_mask_w),
            int(new_mask_h),
            int(new_center_x),
            int(new_center_y)
        )

NODE_CLASS_MAPPINGS = {"孤海遮罩分析": guhai_mask_analysis}
NODE_DISPLAY_NAME_MAPPINGS = {"孤海遮罩分析": "Goohai - Mask Analysis"}
