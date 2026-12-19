import torch
import numpy as np
from PIL import Image, ImageFilter

class GulfSeaImageMergeMask:
    """
    Goohai - Image Merge (Mask)
    Composite the overlay onto the background via the mask
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "background": ("IMAGE",),
                "overlay": ("IMAGE",),
                "opacity": ("FLOAT", {
                    "default": 1.0,
                    "min": 0.0,
                    "max": 1.0,
                    "step": 0.01,
                    "display": "slider"
                }),
                "mask_expand": ("INT", {
                    "default": 0,
                    "min": -100,
                    "max": 100,
                    "step": 1
                }),
                "blur_radius": ("INT", {
                    "default": 0,
                    "min": 0,
                    "max": 100,
                    "step": 1
                }),
                "match_image_size": ("BOOLEAN", {
                    "default": False
                }),
            },
            "optional": {
                "mask": ("MASK",),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "merge_images"
    CATEGORY = "💧Goohai Toolbox/Image"
    
    def tensor_to_pil(self, tensor):
        """Convert tensor to PIL image"""
        if len(tensor.shape) == 4:
            tensor = tensor[0]
        tensor = tensor.clone().detach()
        tensor = tensor * 255.0
        tensor = tensor.clamp(0, 255)
        tensor = tensor.to(torch.uint8)
        tensor = tensor.cpu().numpy()
        return Image.fromarray(tensor)
    
    def pil_to_tensor(self, image):
        """Convert PIL image to tensor"""
        if image.mode == 'RGBA':
            image = image.convert('RGBA')
        else:
            image = image.convert('RGB')
        
        image = np.array(image).astype(np.float32) / 255.0
        image = torch.from_numpy(image)
        if len(image.shape) == 3:
            image = image.unsqueeze(0)
        return image
    
    def expand_mask(self, mask, expand_pixels):
        """Grow or shrink the mask"""
        if expand_pixels == 0:
            return mask
        
        if expand_pixels > 0:
            # Dilation
            for _ in range(expand_pixels):
                mask = mask.filter(ImageFilter.MaxFilter(3))
        else:
            # Erosion
            for _ in range(abs(expand_pixels)):
                mask = mask.filter(ImageFilter.MinFilter(3))
        
        return mask
    
    def blur_mask(self, mask, blur_radius):
        """Blur the mask"""
        if blur_radius > 0:
            return mask.filter(ImageFilter.GaussianBlur(blur_radius))
        return mask
    
    def resize_to_match(self, image, target_size, method=Image.LANCZOS):
        """Resize image to match target size"""
        return image.resize(target_size, method)
    
    def center_overlay(self, background, overlay):
        """Center the overlay on the background"""
        bg_width, bg_height = background.size
        ov_width, ov_height = overlay.size
        
        # Create new background image
        result = background.copy()
        
        # Compute centered position
        x = (bg_width - ov_width) // 2
        y = (bg_height - ov_height) // 2
        
        # Keep overlay within the background
        if x < 0:
            x = 0
        if y < 0:
            y = 0
        if x + ov_width > bg_width:
            ov_width = bg_width - x
        if y + ov_height > bg_height:
            ov_height = bg_height - y
        
        # Crop overlay when it exceeds bounds
        if ov_width != overlay.width or ov_height != overlay.height:
            overlay = overlay.crop((0, 0, ov_width, ov_height))
        
        # Merge images
        if overlay.mode == 'RGBA':
            result.paste(overlay, (x, y), overlay)
        else:
            result.paste(overlay, (x, y))
        
        return result
    
    def merge_images(self, background, overlay, opacity, mask_expand, blur_radius, match_image_size, mask=None):
        # Convert to PIL
        bg_pil = self.tensor_to_pil(background)
        ov_pil = self.tensor_to_pil(overlay)
        
        # Ensure RGBA mode
        if bg_pil.mode != 'RGBA':
            bg_pil = bg_pil.convert('RGBA')
        if ov_pil.mode != 'RGBA':
            ov_pil = ov_pil.convert('RGBA')
        
        # No mask supplied: create an all-white mask (full canvas)
        if mask is None:
            # All-white mask sized like the background
            mask_np = np.ones(bg_pil.size[::-1], dtype=np.uint8) * 255  # Note: PIL size is (w,h), numpy is (h,w)
            mask_pil = Image.fromarray(mask_np, mode='L')
        else:
            # Process the provided mask
            if len(mask.shape) == 4:
                mask = mask[0]
            if len(mask.shape) == 3:
                mask = mask[0]
            
            mask_np = (mask.cpu().numpy() * 255).astype(np.uint8)
            mask_pil = Image.fromarray(mask_np, mode='L')
            
            # Resize mask to the background size
            mask_pil = mask_pil.resize(bg_pil.size, Image.LANCZOS)
        
        # Apply mask expand
        if mask_expand != 0:
            mask_pil = self.expand_mask(mask_pil, mask_expand)
        
        # Apply blur
        if blur_radius > 0:
            mask_pil = self.blur_mask(mask_pil, blur_radius)
        
        # Resize the overlay
        if match_image_size:
            ov_pil = self.resize_to_match(ov_pil, bg_pil.size)
        else:
            # Without size match, center the overlay
            temp_bg = Image.new('RGBA', bg_pil.size, (0, 0, 0, 0))
            ov_pil = self.center_overlay(temp_bg, ov_pil)
        
        # Apply opacity to the mask
        if opacity < 1.0:
            mask_array = np.array(mask_pil).astype(np.float32) * opacity
            mask_pil = Image.fromarray(mask_array.astype(np.uint8), mode='L')
        
        # Opacity 0: return background as-is
        if opacity == 0:
            return (self.pil_to_tensor(bg_pil),)
        
        # Build result image
        result = bg_pil.copy()
        
        # Masked merge
        if mask_pil.size != result.size:
            mask_pil = mask_pil.resize(result.size, Image.LANCZOS)
        
        # Ensure overlay matches background size
        if ov_pil.size != result.size:
            ov_pil = self.resize_to_match(ov_pil, result.size)
        
        # Merge via mask
        result = Image.composite(ov_pil, result, mask_pil)
        
        # Back to tensor
        result_tensor = self.pil_to_tensor(result)
        
        return (result_tensor,)

# Register node
NODE_CLASS_MAPPINGS = {
    "GulfSeaImageMergeMask": GulfSeaImageMergeMask
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GulfSeaImageMergeMask": "Goohai - Image Merge (Mask)"
}