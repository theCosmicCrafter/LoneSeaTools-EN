import torch
import torch.nn.functional as F

class GuHaiMaskCrop:

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "mask": ("MASK",),
                "top_extend": ("INT", {"default": 0, "min": 0, "max": 4096, "step": 1}),
                "bottom_extend": ("INT", {"default": 0, "min": 0, "max": 4096, "step": 1}),
                "left_extend": ("INT", {"default": 0, "min": 0, "max": 4096, "step": 1}),
                "right_extend": ("INT", {"default": 0, "min": 0, "max": 4096, "step": 1}),
            }
        }

    RETURN_TYPES = ("IMAGE", "MASK", "BOOLEAN")
    RETURN_NAMES = ("cropped_image", "boundary_mask", "is_out_of_bounds")
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Mask"

    def process(self, image, mask, top_extend, bottom_extend, left_extend, right_extend):
        # Ensure input is a single image and dimensions match
        assert image.shape[0] == 1, "Only Supports Single Image Input"
        B, H, W, C = image.shape
        mask = mask.squeeze()  # remove batch and channel dimensions
        assert mask.shape == (H, W), "Image and mask dimensions inconsistent"

        # Find valid mask area
        nonzero = torch.nonzero(mask)
        if nonzero.size(0) == 0:
            raise ValueError("Mask Has No Valid Area")
        
        min_y = nonzero[:, 0].min().item()
        max_y = nonzero[:, 0].max().item() + 1  # slice operation needs +1
        min_x = nonzero[:, 1].min().item()
        max_x = nonzero[:, 1].max().item() + 1

        # Calculate coordinates after expansion
        new_min_y = min_y - top_extend
        new_max_y = max_y + bottom_extend
        new_min_x = min_x - left_extend
        new_max_x = max_x + right_extend

        # Calculate the boundary overflow amount
        pad_top = max(0, -new_min_y)
        pad_bottom = max(0, new_max_y - H)
        pad_left = max(0, -new_min_x)
        pad_right = max(0, new_max_x - W)
        is_out_of_bounds = (pad_top + pad_bottom + pad_left + pad_right) > 0

        # Calculate the actual cropping area
        crop_y_start = max(0, new_min_y)
        crop_y_end = min(H, new_max_y)
        crop_x_start = max(0, new_min_x)
        crop_x_end = min(W, new_max_x)

        # Execute cropping
        cropped = image[:, crop_y_start:crop_y_end, crop_x_start:crop_x_end, :]
        single_image = cropped[0]  # Remove batch dimension

        # 3D fill (H,W,C) in dimension order (W_pad, H_pad, C_pad)
        padded_image = F.pad(
            single_image,
            (0, 0,  # Do not pad channel dimension
             pad_left, pad_right,  # width direction padding
             pad_top, pad_bottom), # height direction padding
            mode='constant',
            value=0.5  # Gray fill value
        ).unsqueeze(0)  # Restore batch dimension

        # Generate boundary mask
        target_h = new_max_y - new_min_y
        target_w = new_max_x - new_min_x
        boundary_mask = torch.zeros((target_h, target_w), dtype=torch.float32)
        
        if is_out_of_bounds:
            # Four-side padding area marker
            if pad_top > 0:
                boundary_mask[:pad_top, :] = 1.0
            if pad_bottom > 0:
                boundary_mask[-pad_bottom:, :] = 1.0
            if pad_left > 0:
                boundary_mask[:, :pad_left] = 1.0
            if pad_right > 0:
                boundary_mask[:, -pad_right:] = 1.0

        return (padded_image, boundary_mask.unsqueeze(0), int(is_out_of_bounds))

NODE_CLASS_MAPPINGS = {
    "GuHaiMaskCrop": GuHaiMaskCrop
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuHaiMaskCrop": "Goohai Mask Crop"
}
