import numpy as np
import torch
import comfy.utils

class MaskBlendOperation:
    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "blend_mode": (["add", "subtract", "intersect", "exclude", "align_left", "Align Right", "vertical_top_align", "Vertical bottom align"],),
                "BBOX": (["off", "original_ratio", "1_1_long_side_preserved", "1_1_short_side_preserved", "1_1_width_preserved", "1:1 Height Preserved"],),
                "alignment_mode": (["align_left", "right_align", "center", "align_top", "align_bottom"],),
            },
            "optional": {
                "mask_1": ("MASK",),
                "mask_2": ("MASK",),
            }
        }
    
    RETURN_TYPES = ("MASK", "INT", "INT")
    RETURN_NAMES = ("mask", "Mask Width", "Mask Height")
    FUNCTION = "execute"
    CATEGORY = "💧 Goohai Toolbox/Mask"

    def execute(self, blend_mode, BBOX, alignment_mode, mask_1=None, mask_2=None):
        # Process empty mask case
        if mask_1 is None and mask_2 is None:
            return (torch.zeros((1, 1024, 1024)), 0, 0)
        
        # Ensure both masks exist and have the same dimensions
        if mask_1 is None and mask_2 is not None:
            mask_1 = torch.zeros_like(mask_2)
        elif mask_2 is None and mask_1 is not None:
            mask_2 = torch.zeros_like(mask_1)
        elif mask_1.shape[1:] != mask_2.shape[1:]:
            raise ValueError("Two Mask Sizes Must Be Identical")
        
        h, w = mask_1.shape[1], mask_1.shape[2]
        result_mask = None
        
        # Blend mode processing
        if blend_mode == "add":
            result_mask = torch.clamp(mask_1 + mask_2, 0, 1)
        
        elif blend_mode == "subtract":
            if torch.all(mask_1 == 0):
                return (torch.zeros((1, h, w)), 0, 0)
            result_mask = torch.clamp(mask_1 - torch.minimum(mask_1, mask_2), 0, 1)
        
        elif blend_mode == "intersect":
            result_mask = torch.minimum(mask_1, mask_2)
            if torch.all(result_mask == 0):
                return (torch.zeros((1, h, w)), 0, 0)
        
        elif blend_mode == "exclude":
            combined = torch.clamp(mask_1 + mask_2, 0, 1)
            result_mask = 1 - combined
            if torch.all(result_mask == 0):
                return (torch.zeros((1, h, w)), 0, 0)
        
        elif blend_mode.startswith("Horizontal"):
            # Get boundary of non-zero region
            def get_mask_range(mask):
                if torch.all(mask == 0):
                    return None
                non_zero = torch.nonzero(mask[0])
                if non_zero.numel() == 0:
                    return None
                return non_zero[:, 1].min().item(), non_zero[:, 1].max().item()
            
            range1 = get_mask_range(mask_1)
            range2 = get_mask_range(mask_2)
            
            if range1 is None and range2 is None:
                return (torch.zeros((1, h, w)), 0, 0)
            elif range1 is None:
                result_mask = mask_2
            elif range2 is None:
                result_mask = mask_1
            else:
                x1_min, x1_max = range1
                x2_min, x2_max = range2
                
                # Use the smaller x_max from the two masks as the truncation point
                cut_x = min(x1_max, x2_max)
                
                if blend_mode == "align_left":
                    # Take the left part
                    result_mask = torch.zeros_like(mask_1)
                    result_mask[:, :, :cut_x+1] = mask_1[:, :, :cut_x+1]
                else:  # Horizontal right alignment
                    # Take the right part
                    result_mask = torch.zeros_like(mask_1)
                    result_mask[:, :, cut_x:] = mask_1[:, :, cut_x:]
        
        elif blend_mode.startswith("Vertical"):
            # Get boundary of non-zero region
            def get_mask_range(mask):
                if torch.all(mask == 0):
                    return None
                non_zero = torch.nonzero(mask[0])
                if non_zero.numel() == 0:
                    return None
                return non_zero[:, 0].min().item(), non_zero[:, 0].max().item()
            
            range1 = get_mask_range(mask_1)
            range2 = get_mask_range(mask_2)
            
            if range1 is None and range2 is None:
                return (torch.zeros((1, h, w)), 0, 0)
            elif range1 is None:
                result_mask = mask_2
            elif range2 is None:
                result_mask = mask_1
            else:
                y1_min, y1_max = range1
                y2_min, y2_max = range2
                
                # Use the smaller y_max from the two masks as the truncation point
                cut_y = min(y1_max, y2_max)
                
                if blend_mode == "vertical_top_align":
                    # Take the top part
                    result_mask = torch.zeros_like(mask_1)
                    result_mask[:, :cut_y+1, :] = mask_1[:, :cut_y+1, :]
                else:  # vertical take down
                    # Take the bottom part
                    result_mask = torch.zeros_like(mask_1)
                    result_mask[:, cut_y:, :] = mask_1[:, cut_y:, :]
        
        # If no blending operation (e.g., mask 1 is empty in subtract mode), use mask 1
        if result_mask is None:
            result_mask = mask_1
        
        # Calculate the width and height of the valid area (minimum bounding rectangle of non-zero areas)
        def get_mask_bbox(mask):
            if torch.all(mask == 0):
                return 0, 0, 0, 0
            non_zero = torch.nonzero(mask[0])
            y_min, x_min = non_zero.min(dim=0)[0]
            y_max, x_max = non_zero.max(dim=0)[0]
            return x_min.item(), y_min.item(), x_max.item(), y_max.item()
        
        x_min, y_min, x_max, y_max = get_mask_bbox(result_mask)
        rect_w = max(0, x_max - x_min + 1)
        rect_h = max(0, y_max - y_min + 1)
        
        # If mask is all black, return directly
        if rect_w == 0 or rect_h == 0:
            return (result_mask, 0, 0)
        
        # Initialize output size
        mask_width = rect_w
        mask_height = rect_h
        
        # BBOX processing
        if BBOX != "off":
            # Calculate the side length of the square
            if BBOX == "original_ratio":
                new_w, new_h = rect_w, rect_h
            elif BBOX == "1_1_long_side_preserved":
                side = max(rect_w, rect_h)
                new_w, new_h = side, side
            elif BBOX == "1_1_short_side_preserved":
                side = min(rect_w, rect_h)
                new_w, new_h = side, side
            elif BBOX == "1_1_width_preserved":
                new_w, new_h = rect_w, rect_w
            else:  # 1:1 height unchanged
                new_w, new_h = rect_h, rect_h
            
            # Update output size
            mask_width = new_w
            mask_height = new_h
            
            # Calculate the position of the new bounding box (only use alignment when BBOX is not the original proportion and shape adjustment is needed)
            if BBOX != "original_ratio":
                if alignment_mode == "align_left":
                    new_x = x_min
                    new_y = y_min + (rect_h - new_h) // 2
                elif alignment_mode == "right_align":
                    new_x = x_min + (rect_w - new_w)
                    new_y = y_min + (rect_h - new_h) // 2
                elif alignment_mode == "align_top":
                    new_x = x_min + (rect_w - new_w) // 2
                    new_y = y_min
                elif alignment_mode == "align_bottom":
                    new_x = x_min + (rect_w - new_w) // 2
                    new_y = y_min + (rect_h - new_h)
                else:  # Centered
                    new_x = x_min + (rect_w - new_w) // 2
                    new_y = y_min + (rect_h - new_h) // 2
            else:
                # Original aspect ratio does not require position adjustment
                new_x = x_min
                new_y = y_min
            
            # Create new mask - create a complete rectangular/square mask
            new_mask = torch.zeros((1, h, w))
            
            # Calculate the actual drawn area (to prevent exceeding boundaries)
            start_x = max(0, new_x)
            start_y = max(0, new_y)
            end_x = min(w, new_x + new_w)
            end_y = min(h, new_y + new_h)
            
            # Draw rectangular area (set entire area to 1)
            if start_x < end_x and start_y < end_y:
                new_mask[:, start_y:end_y, start_x:end_x] = 1
            
            result_mask = new_mask
        
        return (result_mask, mask_width, mask_height)

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海-遮罩混合运算": MaskBlendOperation
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-遮罩混合运算": "Goohai - mask blending operation"
}
