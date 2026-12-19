import torch

class MaskTopExpansion:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mask": ("MASK",),
                "X": ("INT", {"default": 50, "min": 0, "max": 4096, "step": 1}),
                "Y": ("INT", {"default": 100, "min": 0, "max": 4096, "step": 1}),
            }
        }

    CATEGORY = "💧 Goohai Toolbox/Mask"
    FUNCTION = "expand_mask"
    RETURN_TYPES = ("MASK",)
    RETURN_NAMES = ("new_mask",)

    def expand_mask(self, mask, X, Y):
        # Convert mask to 2D tensor
        orig_mask = mask.squeeze(0)  # (H, W)
        height, width = orig_mask.shape
        
        # Find all valid pixel coordinates
        y_coords, x_coords = torch.where(orig_mask >= 0.5)
        
        if len(y_coords) == 0:
            return (torch.zeros_like(mask),)
        
        # Find highest point (minimum y coordinate)
        y_min = torch.min(y_coords)
        top_points = x_coords[y_coords == y_min]
        
        # Calculate center x coordinate (take average and round)
        x_center = torch.round(top_points.float().mean()).long().item()
        y_top = y_min.item()

        # Calculate the boundary of the expanded area
        x_start = max(0, x_center - X)
        x_end = min(width, x_center + X)
        y_start = y_top
        y_end = min(height, y_top + Y)

        # Create new mask
        new_mask = torch.zeros_like(orig_mask)
        if x_end > x_start and y_end > y_start:
            new_mask[y_start:y_end, x_start:x_end] = 1.0

        return (new_mask.unsqueeze(0),)

NODE_CLASS_MAPPINGS = {"MaskTopExpansion": MaskTopExpansion}
NODE_DISPLAY_NAME_MAPPINGS = {"MaskTopExpansion": "Goohai Head Top Mask"}
