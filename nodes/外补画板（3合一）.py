import torch
import numpy as np
from PIL import Image, ImageColor, ImageFilter
import math


def _create_outer_mask(mask, expand_info, original_size, feather):
    """Original mask scales, crops, and places with the image; expanded area is white."""
    original_width, original_height = original_size
    target_width, target_height = expand_info["target_width"], expand_info["target_height"]
    scale_width, scale_height = expand_info["scale_width"], expand_info["scale_height"]
    if mask is None:
        original_mask = torch.zeros((1, original_height, original_width), dtype=torch.float32)
    else:
        original_mask = mask.detach().to(device="cpu", dtype=torch.float32)
        if original_mask.ndim == 2:
            original_mask = original_mask.unsqueeze(0)
        if original_mask.shape[-2:] != (original_height, original_width):
            original_mask = torch.nn.functional.interpolate(
                original_mask.unsqueeze(1), size=(original_height, original_width),
                mode="bilinear", align_corners=False
            ).squeeze(1)
    if (scale_height, scale_width) != (original_height, original_width):
        original_mask = torch.nn.functional.interpolate(
            original_mask.unsqueeze(1), size=(scale_height, scale_width),
            mode="bilinear", align_corners=False
        ).squeeze(1)

    base_mask = torch.ones((original_mask.shape[0], target_height, target_width), dtype=torch.float32)
    left, top = expand_info["left"], expand_info["top"]
    place_left, place_top = max(0, left), max(0, top)
    image_left, image_top = max(0, -left), max(0, -top)
    actual_width = min(scale_width - image_left, target_width - place_left)
    actual_height = min(scale_height - image_top, target_height - place_top)
    base_mask[:, place_top:place_top+actual_height, place_left:place_left+actual_width] = original_mask[
        :, image_top:image_top+actual_height, image_left:image_left+actual_width
    ]
    if feather > 0:
        base_mask = torch.stack([
            torch.from_numpy(np.array(
                Image.fromarray((layer.numpy() * 255).astype(np.uint8)).filter(
                    ImageFilter.GaussianBlur(radius=feather)
                )
            ).astype(np.float32) / 255.0)
            for layer in base_mask
        ])
    return base_mask


class guhai_outer_fill_by_target_size:
    """
    Goohai-Inpainting Canvas (By Target Size)
    Perform inpainting based on target width and height, outputting a combination of the original mask and expanded area
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "target_width": ("INT", {"default": 1024, "min": 100, "max": 20000}),
                "target_height": ("INT", {"default": 1024, "min": 100, "max": 20000}),
                "left_ratio": ("FLOAT", {"default": 0.5, "min": 0, "max": 1, "step": 0.1}),
                "top_ratio": ("FLOAT", {"default": 0.5, "min": 0, "max": 1, "step": 0.1}),
                "feather": ("INT", {"default": 0, "min": 0, "max": 500}),
                "divisor": ([0, 8, 16, 32, 64], {"default": 0}),
                "pad_color": ("GHCOLOR", {"default": "#808080"}),
            },
            "optional": {
                "mask": ("MASK",),
            }
        }
    
    RETURN_TYPES = ("IMAGE", "MASK", "BOOLEAN")
    RETURN_NAMES = ("image", "mask", "pad_exists")
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Image"
    
    def process(self, image, target_width_cn, target_height_cn, left_expand_ratio, top_expand_ratio, feather, divisor, mask=None, outer_fill_color="#808080"):
        # Get input image size
        _, orig_h, orig_w, _ = image.shape
        original_size = (orig_w, orig_h)
        
        # Calculate expansion information
        expand_info = self._expand_by_target_px(orig_w, orig_h, target_width_cn, target_height_cn, left_expand_ratio, top_expand_ratio)
        
        # Apply divisibility adjustment
        if divisor > 0:
            expand_info = self._apply_floor_div(expand_info, divisor)
        
        # Process image
        output_image = self._create_output_image(image, expand_info, outer_fill_color)
        
        # Process mask
        output_mask = self._create_output_mask(mask, expand_info, original_size, feather)
        
        # Check for padded regions
        has_outer_fill = self._check_outer(expand_info, original_size)
        
        return (output_image, output_mask, has_outer_fill)
    
    def _expand_by_target_px(self, original_width, original_height, target_width, target_height, left_expand_ratio, top_expand_ratio):
        """Extend Logic by Target Pixel Mode (No Modification)"""
        if target_width >= original_width and target_height >= original_height:
            scale_width, scale_height = original_width, original_height
        else:
            ratio = min(target_width / original_width, target_height / original_height)
            scale_width = int(original_width * ratio)
            scale_height = int(original_height * ratio)
        
        expand_width = target_width - scale_width
        expand_height = target_height - scale_height
        
        if expand_width >= 0:
            left = int(expand_width * left_expand_ratio)
            right = expand_width - left
        else:
            left_crop = int(abs(expand_width) * left_expand_ratio)
            right_crop = abs(expand_width) - left_crop
            left = -left_crop
            right = -right_crop
            
        if expand_height >= 0:
            top = int(expand_height * top_expand_ratio)
            bottom = expand_height - top
        else:
            top_crop = int(abs(expand_height) * top_expand_ratio)
            bottom_crop = abs(expand_height) - top_crop
            top = -top_crop
            bottom = -bottom_crop

        return {
            "target_width": target_width,
            "target_height": target_height,
            "scale_width": scale_width,
            "scale_height": scale_height,
            "left": left,
            "top": top,
            "right": right,
            "bottom": bottom
        }
    
    def _apply_floor_div(self, expand_info, divisor):
        """Apply Integer Division Adjustment Logic (No Modification)"""
        if divisor <= 0:
            return expand_info
            
        adjust_w = ((expand_info["target_width"] + divisor - 1) // divisor) * divisor
        adjust_h = ((expand_info["target_height"] + divisor - 1) // divisor) * divisor
        
        extra_width = adjust_w - expand_info["target_width"]
        extra_height = adjust_h - expand_info["target_height"]
        
        total_width = expand_info["left"] + expand_info["right"]
        total_height = expand_info["top"] + expand_info["bottom"]
        
        if total_width > 0:
            left_ratio = expand_info["left"] / total_width
            expand_info["left"] += int(extra_width * left_ratio)
            expand_info["right"] += extra_width - int(extra_width * left_ratio)
        else:
            expand_info["left"] += extra_width // 2
            expand_info["right"] += extra_width - extra_width // 2
        
        if total_height > 0:
            top_ratio = expand_info["top"] / total_height
            expand_info["top"] += int(extra_height * top_ratio)
            expand_info["bottom"] += extra_height - int(extra_height * top_ratio)
        else:
            expand_info["top"] += extra_height // 2
            expand_info["bottom"] += extra_height - extra_height // 2
        
        expand_info["target_width"] = adjust_w
        expand_info["target_height"] = adjust_h
        
        return expand_info
    
    def _create_output_image(self, image, expand_info, outer_fill_color="#808080"):
        target_width, target_height = expand_info["target_width"], expand_info["target_height"]
        result = torch.empty((1, target_height, target_width, 3), dtype=torch.float32)
        result[:] = torch.tensor(ImageColor.getrgb(outer_fill_color), dtype=torch.float32) / 255.0
        
        raw_image = image
        
        left, top = expand_info["left"], expand_info["top"]
        scale_width, scale_height = expand_info["scale_width"], expand_info["scale_height"]
        
        if scale_width != raw_image.shape[2] or scale_height != raw_image.shape[1]:
            raw_image = torch.nn.functional.interpolate(
                raw_image.permute(0, 3, 1, 2), 
                size=(scale_height, scale_width), 
                mode='bilinear', 
                align_corners=False
            ).permute(0, 2, 3, 1)
        
        place_left = max(0, left)
        place_top = max(0, top)
        image_left = max(0, -left)
        image_top = max(0, -top)
        
        actual_width = min(scale_width - image_left, target_width - place_left)
        actual_height = min(scale_height - image_top, target_height - place_top)
        
        result[:, place_top:place_top+actual_height, place_left:place_left+actual_width, :] = raw_image[:, image_top:image_top+actual_height, image_left:image_left+actual_width, :]
        
        return result
    
    def _create_output_mask(self, mask, expand_info, original_size, feather):
        return _create_outer_mask(mask, expand_info, original_size, feather)
    
    def _check_outer(self, expand_info, original_size):
        """Check if outer fill area exists (no modification)"""
        original_width, original_height = original_size
        return (expand_info["target_width"] > original_width or 
                expand_info["target_height"] > original_height or
                expand_info["left"] > 0 or
                expand_info["right"] > 0 or
                expand_info["top"] > 0 or
                expand_info["bottom"] > 0)

##########################################################################
class guhai_outer_fill_by_ratio:
    """
    Goohai-Inpainting Canvas (By Ratio)
    Perform inpainting based on aspect ratio
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "ratio_w": ("INT", {"default": 1, "min": 1, "max": 100}),
                "ratio_h": ("INT", {"default": 1, "min": 1, "max": 100}),
                "left_ratio": ("FLOAT", {"default": 0.5, "min": 0, "max": 1, "step": 0.1}),
                "top_ratio": ("FLOAT", {"default": 0.5, "min": 0, "max": 1, "step": 0.1}),
                "feather": ("INT", {"default": 0, "min": 0, "max": 500}),
                "divisor": ([0, 8, 16, 32, 64], {"default": 0}),
                "pad_color": ("GHCOLOR", {"default": "#808080"}),
            },
            "optional": {
                "mask": ("MASK",),
            }
        }
    
    RETURN_TYPES = ("IMAGE", "MASK", "BOOLEAN")
    RETURN_NAMES = ("image", "mask", "pad_exists")
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Image"
    
    def process(self, image, ratio_width, ratio_height, left_expand_ratio, top_expand_ratio, feather, divisor, mask=None, outer_fill_color="#808080"):
        # Get input image size
        _, orig_h, orig_w, _ = image.shape
        original_size = (orig_w, orig_h)
        
        # Calculate expansion information
        expand_info = self._expand_by_ratio(orig_w, orig_h, ratio_width, ratio_height, left_expand_ratio, top_expand_ratio)
        
        # Apply divisibility adjustment
        if divisor > 0:
            expand_info = self._apply_floor_div(expand_info, divisor)
        
        # Process image
        output_image = self._create_output_image(image, expand_info, outer_fill_color)
        
        # Process mask
        output_mask = self._create_output_mask(mask, expand_info, original_size, feather)
        
        # Check for padded regions
        has_outer_fill = self._check_outer(expand_info, original_size)
        
        return (output_image, output_mask, has_outer_fill)
    
    def _expand_by_ratio(self, original_width, original_height, ratio_width, ratio_height, left_expand_ratio, top_expand_ratio):
        """Extend Logic by Proportion Mode"""
        original_ratio = original_width / original_height
        target_ratio = ratio_width / ratio_height
        
        if original_ratio > target_ratio:
            # Needs expansion height
            target_height = int(original_width * ratio_height / ratio_width)
            target_width = original_width
        else:
            # Needs expansion width
            target_width = int(original_height * ratio_width / ratio_height)
            target_height = original_height
        
        # Calculate the expansion amount
        expand_width = max(0, target_width - original_width)
        expand_height = max(0, target_height - original_height)
        
        # Calculate offset
        left = int(expand_width * left_expand_ratio)
        top = int(expand_height * top_expand_ratio)
        
        return {
            "target_width": target_width,
            "target_height": target_height,
            "scale_width": original_width,
            "scale_height": original_height,
            "left": left,
            "top": top,
            "right": expand_width - left,
            "bottom": expand_height - top
        }
    
    def _apply_floor_div(self, expand_info, divisor):
        """Apply Integer Division Adjustment Logic"""
        if divisor <= 0:
            return expand_info
            
        # Calculate the adjusted size
        adjust_w = ((expand_info["target_width"] + divisor - 1) // divisor) * divisor
        adjust_h = ((expand_info["target_height"] + divisor - 1) // divisor) * divisor
        
        # Calculate additional expansion amount
        extra_width = adjust_w - expand_info["target_width"]
        extra_height = adjust_h - expand_info["target_height"]
        
        # Distribute extra expansion amount proportionally
        total_width = expand_info["left"] + expand_info["right"]
        total_height = expand_info["top"] + expand_info["bottom"]
        
        if total_width > 0:
            left_ratio = expand_info["left"] / total_width
            expand_info["left"] += int(extra_width * left_ratio)
            expand_info["right"] += extra_width - int(extra_width * left_ratio)
        else:
            expand_info["left"] += extra_width // 2
            expand_info["right"] += extra_width - extra_width // 2
        
        if total_height > 0:
            top_ratio = expand_info["top"] / total_height
            expand_info["top"] += int(extra_height * top_ratio)
            expand_info["bottom"] += extra_height - int(extra_height * top_ratio)
        else:
            expand_info["top"] += extra_height // 2
            expand_info["bottom"] += extra_height - extra_height // 2
        
        expand_info["target_width"] = adjust_w
        expand_info["target_height"] = adjust_h
        
        return expand_info
    
    def _create_output_image(self, image, expand_info, outer_fill_color="#808080"):
        """Create output image logic"""
        # Create background using outer fill color
        target_width, target_height = expand_info["target_width"], expand_info["target_height"]
        result = torch.empty((1, target_height, target_width, 3), dtype=torch.float32)
        result[:] = torch.tensor(ImageColor.getrgb(outer_fill_color), dtype=torch.float32) / 255.0
        
        # Get original image
        raw_image = image
        
        # Place original image
        left, top = expand_info["left"], expand_info["top"]
        scale_width, scale_height = expand_info["scale_width"], expand_info["scale_height"]
        
        # If sizes do not match, need to resize image
        if scale_width != raw_image.shape[2] or scale_height != raw_image.shape[1]:
            # Use torch.nn.functional.interpolate for scaling
            raw_image = torch.nn.functional.interpolate(
                raw_image.permute(0, 3, 1, 2), 
                size=(scale_height, scale_width), 
                mode='bilinear', 
                align_corners=False
            ).permute(0, 2, 3, 1)
        
        # Place original image to correct position
        result[:, top:top+scale_height, left:left+scale_width, :] = raw_image
        
        return result
    
    def _create_output_mask(self, mask, expand_info, original_size, feather):
        return _create_outer_mask(mask, expand_info, original_size, feather)
    
    def _check_outer(self, expand_info, original_size):
        """Check if outer fill area exists"""
        original_width, original_height = original_size
        return (expand_info["target_width"] > original_width or 
                expand_info["target_height"] > original_height or
                expand_info["left"] > 0 or
                expand_info["right"] > 0 or
                expand_info["top"] > 0 or
                expand_info["bottom"] > 0)

############################################################################


class guhai_outer_fill_by_dir:
    """
    Goohai-Inpainting Canvas (By Direction)
    Perform inpainting based on expansion amounts in four directions
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "unit": (["px", "percent"], {"default": "px"}),
                "left": ("INT", {"default": 0, "min": 0, "max": 3000}),
                "right": ("INT", {"default": 0, "min": 0, "max": 3000}),
                "top": ("INT", {"default": 0, "min": 0, "max": 3000}),
                "bottom": ("INT", {"default": 0, "min": 0, "max": 3000}),
                "feather": ("INT", {"default": 0, "min": 0, "max": 500}),
                "divisor": ([0, 8, 16, 32, 64], {"default": 0}),
                "pad_color": ("GHCOLOR", {"default": "#808080"}),
            },
            "optional": {
                "mask": ("MASK",),
            }
        }
    
    RETURN_TYPES = ("IMAGE", "MASK", "BOOLEAN")
    RETURN_NAMES = ("image", "mask", "pad_exists")
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Image"
    
    def process(self, image, unit, left, right, top, bottom, feather, divisor, mask=None, outer_fill_color="#808080"):
        # Get input image size
        _, orig_h, orig_w, _ = image.shape
        original_size = (orig_w, orig_h)
        
        # Check if crop mode is needed
        crop_mode = (left == 0 and right == 0 and top == 0 and bottom == 0 and divisor > 0)
        
        # Calculate expansion information
        expand_info = self._expand_by_direction(orig_w, orig_h, unit, left, right, top, bottom)
        
        # Apply divisibility adjustment
        if divisor > 0:
            expand_info = self._apply_floor_div(expand_info, divisor, crop_mode)
        
        # Process image
        output_image = self._create_output_image(image, expand_info, crop_mode, outer_fill_color)
        
        # Process mask
        output_mask = self._create_output_mask(mask, expand_info, original_size, feather, crop_mode)
        
        # Check for padded regions
        has_outer_fill = self._check_outer(expand_info, original_size, crop_mode)
        
        return (output_image, output_mask, has_outer_fill)
    
    def _expand_by_direction(self, original_width, original_height, unit, left, right, top, bottom):
        """Extend Logic by Direction Mode"""
        # Process percentage unit
        if unit == "percent":
            left = int(original_width * left / 100)
            right = int(original_width * right / 100)
            top = int(original_height * top / 100)
            bottom = int(original_height * bottom / 100)
        
        return {
            "target_width": original_width + left + right,
            "target_height": original_height + top + bottom,
            "scale_width": original_width,
            "scale_height": original_height,
            "left": left,
            "top": top,
            "right": right,
            "bottom": bottom
        }
    
    def _apply_floor_div(self, expand_info, divisor, crop_mode):
        """Apply Integer Division Adjustment Logic"""
        if divisor <= 0:
            return expand_info
            
        if crop_mode:
            # crop_mode: floor to the nearest multiple of the divisor
            adjust_w = (expand_info["target_width"] // divisor) * divisor
            adjust_h = (expand_info["target_height"] // divisor) * divisor
            
            # Calculate the amount that needs to be cropped
            crop_w = expand_info["target_width"] - adjust_w
            crop_h = expand_info["target_height"] - adjust_h
            
            # Distribute cropping amount proportionally
            total_width = expand_info["left"] + expand_info["right"]
            total_height = expand_info["top"] + expand_info["bottom"]
            
            if total_width > 0:
                left_ratio = expand_info["left"] / total_width
                expand_info["left"] -= int(crop_w * left_ratio)
                expand_info["right"] -= crop_w - int(crop_w * left_ratio)
            else:
                expand_info["left"] -= crop_w // 2
                expand_info["right"] -= crop_w - crop_w // 2
            
            if total_height > 0:
                top_ratio = expand_info["top"] / total_height
                expand_info["top"] -= int(crop_h * top_ratio)
                expand_info["bottom"] -= crop_h - int(crop_h * top_ratio)
            else:
                expand_info["top"] -= crop_h // 2
                expand_info["bottom"] -= crop_h - crop_h // 2
        else:
            # Expansion mode: Round up to nearest multiple of divisor
            adjust_w = ((expand_info["target_width"] + divisor - 1) // divisor) * divisor
            adjust_h = ((expand_info["target_height"] + divisor - 1) // divisor) * divisor
            
            # Calculate additional expansion amount
            extra_width = adjust_w - expand_info["target_width"]
            extra_height = adjust_h - expand_info["target_height"]
            
            # Distribute extra expansion amount proportionally
            total_width = expand_info["left"] + expand_info["right"]
            total_height = expand_info["top"] + expand_info["bottom"]
            
            if total_width > 0:
                left_ratio = expand_info["left"] / total_width
                expand_info["left"] += int(extra_width * left_ratio)
                expand_info["right"] += extra_width - int(extra_width * left_ratio)
            else:
                expand_info["left"] += extra_width // 2
                expand_info["right"] += extra_width - extra_width // 2
            
            if total_height > 0:
                top_ratio = expand_info["top"] / total_height
                expand_info["top"] += int(extra_height * top_ratio)
                expand_info["bottom"] += extra_height - int(extra_height * top_ratio)
            else:
                expand_info["top"] += extra_height // 2
                expand_info["bottom"] += extra_height - extra_height // 2
        
        expand_info["target_width"] = adjust_w
        expand_info["target_height"] = adjust_h
        
        return expand_info
    
    def _create_output_image(self, image, expand_info, crop_mode, outer_fill_color="#808080"):
        """Create output image logic"""
        if crop_mode:
            # crop_mode: directly crop the original image
            left, top = expand_info["left"], expand_info["top"]
            target_width, target_height = expand_info["target_width"], expand_info["target_height"]
            
            # If left or top is negative, need to adjust crop area
            crop_left = max(0, -left)
            crop_top = max(0, -top)
            
            # Calculate the actual cropping area
            actual_width = min(target_width, image.shape[2] - crop_left)
            actual_height = min(target_height, image.shape[1] - crop_top)
            
            # crop_image
            output_image = image[:, crop_top:crop_top+actual_height, crop_left:crop_left+actual_width, :]
            
            # If resizing needed (usually not, because crop mode is floor)
            if output_image.shape[1] != target_height or output_image.shape[2] != target_width:
                output_image = torch.nn.functional.interpolate(
                    output_image.permute(0, 3, 1, 2), 
                    size=(target_height, target_width), 
                    mode='bilinear', 
                    align_corners=False
                ).permute(0, 2, 3, 1)
            
            return output_image
        else:
            # Expansion mode: Use fill color to create background and place original image
            target_width, target_height = expand_info["target_width"], expand_info["target_height"]
            result = torch.empty((1, target_height, target_width, 3), dtype=torch.float32)
            result[:] = torch.tensor(ImageColor.getrgb(outer_fill_color), dtype=torch.float32) / 255.0
            
            # Get original image
            raw_image = image
            
            # Place original image
            left, top = expand_info["left"], expand_info["top"]
            scale_width, scale_height = expand_info["scale_width"], expand_info["scale_height"]
            
            # If sizes do not match, need to resize image
            if scale_width != raw_image.shape[2] or scale_height != raw_image.shape[1]:
                raw_image = torch.nn.functional.interpolate(
                    raw_image.permute(0, 3, 1, 2), 
                    size=(scale_height, scale_width), 
                    mode='bilinear', 
                    align_corners=False
                ).permute(0, 2, 3, 1)
            
            # Place original image to correct position
            place_left = max(0, left)
            place_top = max(0, top)
            image_left = max(0, -left)
            image_top = max(0, -top)
            
            actual_width = min(scale_width - image_left, target_width - place_left)
            actual_height = min(scale_height - image_top, target_height - place_top)
            
            result[:, place_top:place_top+actual_height, place_left:place_left+actual_width, :] = raw_image[:, image_top:image_top+actual_height, image_left:image_left+actual_width, :]
            
            return result
    
    def _create_output_mask(self, mask, expand_info, original_size, feather, crop_mode):
        return _create_outer_mask(mask, expand_info, original_size, feather)
    
    def _check_outer(self, expand_info, original_size, crop_mode):
        """Check if outer fill area exists"""
        if crop_mode:
            return False  # No outer fill area in crop mode
        
        original_width, original_height = original_size
        return (expand_info["target_width"] > original_width or 
                expand_info["target_height"] > original_height or
                expand_info["left"] > 0 or
                expand_info["right"] > 0 or
                expand_info["top"] > 0 or
                expand_info["bottom"] > 0)


# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海外补画板按目标宽高": guhai_outer_fill_by_target_size,
    "孤海外补画板按比例": guhai_outer_fill_by_ratio,
    "孤海外补画板按方向": guhai_outer_fill_by_dir
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海外补画板按目标宽高": "Goohai - External Fill Canvas (By Target Width/Height)",
    "孤海外补画板按比例": "Goohai - External Fill Canvas (By Ratio)",
    "孤海外补画板按方向": "Goohai - External Fill Canvas (By Direction)"
}
