import torch
import numpy as np
from PIL import Image

# Use LANCZOS interpolation, which is the highest quality interpolation method in Pillow currently
HIGH_QUALITY_INTERPOLATION = Image.LANCZOS
MASK_INTERPOLATION = Image.BILINEAR  # Mask uses bilinear, balancing quality and speed

class image_scale_range_guhai:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "image": ("IMAGE",),
                "mask": ("MASK",),
                "limit_mode": (["long_edge", "short_edge", "width", "height", "width_and_height"], {"default": "long_edge"}),
                "minimum_size": ("INT", {"default": 1024, "min": 10, "max": 10240, "step": 1}),
                "maximum_size": ("INT", {"default": 3000, "min": 10, "max": 10240, "step": 1}),
                "divisor": ("INT", {"default": 0, "min": 0, "max": 512, "step": 1}),
            },
        }
    
    RETURN_TYPES = ("IMAGE", "MASK")
    RETURN_NAMES = ("image", "mask")
    FUNCTION = "resize_image_range"
    CATEGORY = "💧 Goohai Toolbox/Image"
    DESCRIPTION = "Limit image and mask dimensions to specified range - High-quality image scaling supporting multiple limit modes"
    
    def resize_image_range(self, image=None, mask=None, constraint_mode="long_edge", min_size=1024, max_size=3000, divisor=0):
        if image is None and mask is None:
            return (None, None)
        
        # Check size match
        if image is not None and mask is not None:
            batch_size_img = image.shape[0] if image.ndim == 4 else 1
            batch_size_mask = mask.shape[0] if mask.ndim == 3 else 1
            
            if batch_size_img != batch_size_mask:
                raise ValueError(f"Error: Batch size mismatch between image and mask: image={batch_size_img}, mask={batch_size_mask}")
        
        # Ensure minimum and maximum sizes are reasonable
        min_size = max(1, min_size)
        max_size = max(min_size, max_size)
        
        # Process image
        resized_images = []
        if image is not None:
            for img in image:
                resized_img = self.resize_single_image(img, constraint_mode, min_size, max_size, divisor, True)
                resized_images.append(resized_img)
            
            if resized_images:
                resized_images = torch.cat(resized_images, dim=0)
            else:
                resized_images = None
        
        # Process mask
        resized_masks = []
        if mask is not None:
            # check_mask_all_black
            all_black_mask = True
            for mask in mask:
                if not self.is_black_mask(mask):
                    all_black_mask = False
                    break
            
            # If mask is all black, skip processing, full black mask will be generated later
            if not all_black_mask:
                for mask in mask:
                    # Add channel dimension to mask to match image format
                    if mask.ndim == 2:
                        mask = mask.unsqueeze(-1)
                    
                    resized_mask = self.resize_single_image(mask, constraint_mode, min_size, max_size, divisor, False)
                    resized_masks.append(resized_mask)
                
                if resized_masks:
                    resized_masks = torch.cat(resized_masks, dim=0)
                    # Remove channel dimension, restore mask format
                    if resized_masks.shape[-1] == 1:
                        resized_masks = resized_masks.squeeze(-1)
                else:
                    resized_masks = None
            else:
                resized_masks = None  # All black mask, generated later
        else:
            resized_masks = None  # No mask input, all black mask will be generated later
        
        # Logic for generating a full black mask
        if image is not None and (mask is None or (mask is not None and self.is_black_mask(mask))):
            # Get output image dimensions
            if resized_images is not None:
                batch_size = resized_images.shape[0]
                height = resized_images.shape[1]
                width = resized_images.shape[2]
                
                # Create all-black mask
                resized_masks = torch.zeros((batch_size, height, width), dtype=torch.float32)
        
        # If only mask input, image output is None
        if image is None and resized_masks is not None:
            resized_images = None
        
        return (resized_images, resized_masks)
    
    def is_black_mask(self, mask_tensor):
        """
        check_mask_all_black
        """
        if mask_tensor is None:
            return True
        
        # Process batch dimension
        if mask_tensor.ndim == 3:  # [B, H, W]
            for i in range(mask_tensor.shape[0]):
                if torch.any(mask_tensor[i] > 0.01):  # Tolerate small errors
                    return False
            return True
        elif mask_tensor.ndim == 2:  # [H, W]
            return not torch.any(mask_tensor > 0.01)
        else:
            # Other dimension formats, default not all black
            return False
    
    def resize_single_image(self, img_tensor, constraint_mode, min_size, max_size, divisor, is_image=True):
        """
        Process single image or mask
        """
        # Convert to PIL
        if is_image:
            # image: [H, W, C] -> PIL Image
            img_pil = Image.fromarray((img_tensor.cpu().numpy() * 255).astype(np.uint8))
        else:
            # mask: [H, W, 1] -> PIL Image (L mode)
            if img_tensor.shape[-1] == 1:
                mask_array = (img_tensor.cpu().numpy().squeeze(-1) * 255).astype(np.uint8)
            else:
                mask_array = (img_tensor.cpu().numpy() * 255).astype(np.uint8)
            img_pil = Image.fromarray(mask_array, mode='L')
        
        original_width, original_height = img_pil.size
        original_ratio = original_width / original_height
        
        # Calculate target size based on limit mode
        target_width_cn, target_height_cn = self.calculate_target_size(
            original_width, original_height, constraint_mode, min_size, max_size, original_ratio
        )
        
        # Process integer divisor - using crop mode
        if divisor > 0:
            target_width_cn, target_height_cn = self.apply_divisor_with_crop(
                target_width_cn, target_height_cn, divisor, original_ratio
            )
        
        # Ensure minimum size
        target_width_cn = max(1, target_width_cn)
        target_height_cn = max(1, target_height_cn)
        
        # Select interpolation method
        interpolation = HIGH_QUALITY_INTERPOLATION if is_image else MASK_INTERPOLATION
        
        # Perform proportional scaling first
        scaled_pil = self.resize_with_aspect_ratio(img_pil, target_width_cn, target_height_cn, interpolation)
        
        # If integer divisor > 0, center crop to exact multiple
        if divisor > 0:
            scaled_pil = self.center_crop_to_divisor(scaled_pil, divisor)
        
        # Back to tensor
        if is_image:
            resized_array = np.array(scaled_pil).astype(np.float32) / 255.0
            resized_tensor = torch.from_numpy(resized_array)
        else:
            resized_array = np.array(scaled_pil).astype(np.float32) / 255.0
            resized_tensor = torch.from_numpy(resized_array)
            if resized_tensor.ndim == 2:
                resized_tensor = resized_tensor.unsqueeze(-1)
        
        return resized_tensor.unsqueeze(0)
    
    def apply_divisor_with_crop(self, width, height, divisor, original_ratio):
        """
        Use cover crop mode to handle divisibility: fill one direction, center crop the other
        """
        # Calculate two possible schemes
        plan_1_width = (width // divisor) * divisor
        plan_1_height = int(plan_1_width / original_ratio)
        plan_1_height = (plan_1_height // divisor) * divisor
        
        plan_2_height = (height // divisor) * divisor
        plan_2_width = int(plan_2_height * original_ratio)
        plan_2_width = (plan_2_width // divisor) * divisor
        
        # Select the option closer to original dimensions
        plan_1_area = plan_1_width * plan_1_height
        plan_2_area = plan_2_width * plan_2_height
        target_area = width * height
        
        if abs(plan_1_area - target_area) <= abs(plan_2_area - target_area):
            return plan_1_width, plan_1_height
        else:
            return plan_2_width, plan_2_height
    
    def resize_with_aspect_ratio(self, img_pil, target_width_cn, target_height_cn, interpolation):
        """
        Scale while maintaining aspect ratio
        """
        current_width, current_height = img_pil.size
        current_ratio = current_width / current_height
        target_ratio = target_width_cn / target_height_cn
        
        if current_ratio > target_ratio:
            # Width is larger, scale height first, then crop width
            scale_height_cn = target_height_cn
            scale_width_cn = int(scale_height_cn * current_ratio)
        else:
            # Height is larger, scale width first, then crop height
            scale_width_cn = target_width_cn
            scale_height_cn = int(scale_width_cn / current_ratio)
        
        # Scale proportionally
        scaled_img = img_pil.resize((scale_width_cn, scale_height_cn), interpolation)
        return scaled_img
    
    def center_crop_to_divisor(self, img_pil, divisor):
        """
        Center crop to multiple of divisor
        """
        current_width, current_height = img_pil.size
        
        # Calculate the cropped size (multiple of the divisor)
        crop_width = (current_width // divisor) * divisor
        crop_height = (current_height // divisor) * divisor
        
        # Ensure crop size is valid
        crop_width = max(divisor, crop_width)
        crop_height = max(divisor, crop_height)
        
        # calculate_crop_region (centered)
        left_edge = (current_width - crop_width) // 2
        top_edge = (current_height - crop_height) // 2
        right_side = left_edge + crop_width
        bottom_edge = top_edge + crop_height
        
        # Execute cropping
        cropped_img = img_pil.crop((left_edge, top_edge, right_side, bottom_edge))
        return cropped_img
    
    def calculate_target_size(self, raw_width, original_height, constraint_mode, min_size, max_size, original_ratio):
        """
        Calculate target size based on constraint mode
        """
        if constraint_mode == "long_edge":
            long_side = max(raw_width, original_height)
            if long_side < min_size:
                scale_ratio = min_size / long_side
            elif long_side > max_size:
                scale_ratio = max_size / long_side
            else:
                scale_ratio = 1.0
                
            target_width_cn = int(round(raw_width * scale_ratio))
            target_height_cn = int(round(original_height * scale_ratio))
            
        elif constraint_mode == "short_edge":
            short_side = min(raw_width, original_height)
            if short_side < min_size:
                scale_ratio = min_size / short_side
            elif short_side > max_size:
                scale_ratio = max_size / short_side
            else:
                scale_ratio = 1.0
                
            target_width_cn = int(round(raw_width * scale_ratio))
            target_height_cn = int(round(original_height * scale_ratio))
            
        elif constraint_mode == "width":
            if raw_width < min_size:
                scale_ratio = min_size / raw_width
            elif raw_width > max_size:
                scale_ratio = max_size / raw_width
            else:
                scale_ratio = 1.0
                
            target_width_cn = int(round(raw_width * scale_ratio))
            target_height_cn = int(round(original_height * scale_ratio))
            
        elif constraint_mode == "height":
            if original_height < min_size:
                scale_ratio = min_size / original_height
            elif original_height > max_size:
                scale_ratio = max_size / original_height
            else:
                scale_ratio = 1.0
                
            target_width_cn = int(round(raw_width * scale_ratio))
            target_height_cn = int(round(original_height * scale_ratio))
            
        elif constraint_mode == "width_and_height":
            # Special handling required in this mode
            smaller_side = min(raw_width, original_height)
            larger_side = max(raw_width, original_height)
            
            if smaller_side < min_size:
                # Scale smaller side to minimum size
                scale_ratio = min_size / smaller_side
                target_width_cn = int(round(raw_width * scale_ratio))
                target_height_cn = int(round(original_height * scale_ratio))
                
                # Check if larger side exceeds max size
                if max(target_width_cn, target_height_cn) > max_size:
                    # Needs cropping
                    pass
            elif larger_side > max_size:
                # Attempt to scale to maximum size
                scale_ratio = max_size / larger_side
                target_width_cn = int(round(raw_width * scale_ratio))
                target_height_cn = int(round(original_height * scale_ratio))
                
                # Check if smaller side is less than min size
                if min(target_width_cn, target_height_cn) < min_size:
                    # Rescale, scaling smaller side to minimum size
                    scale_ratio = min_size / smaller_side
                    target_width_cn = int(round(raw_width * scale_ratio))
                    target_height_cn = int(round(original_height * scale_ratio))
            else:
                # Size is already within range
                target_width_cn = raw_width
                target_height_cn = original_height
        else:
            # Default no scaling
            target_width_cn = raw_width
            target_height_cn = original_height
        
        return target_width_cn, target_height_cn

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "图像缩放范围孤海": image_scale_range_guhai
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "图像缩放范围孤海": "Image scaling (range) Goohai"
}
