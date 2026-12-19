import torch
import numpy as np
from PIL import Image, ImageFilter
from collections import Counter

class GohaiImageCropWithMaskProtection:
    """
    Goohai-Image Crop (Subject Protection)
    Crop the image to the target size using the protection mask, while keeping the protected area intact
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "width": ("INT", {"default": 1024, "min": 10, "max": 8192, "step": 1}),
                "height": ("INT", {"default": 1024, "min": 10, "max": 8192, "step": 1}),
            },
            "optional": {
                "protection_mask": ("MASK",),
                "protection_expansion_coefficient": ("FLOAT", {"default": 1.2, "min": 1.0, "max": 3.0, "step": 0.1}),
                "fill_mode": (["white", "black", "gray", "projection", "border_color"], {"default": "border_color"}),
                "divisor": ("INT", {"default": 0, "min": 0, "max": 512, "step": 1}),
            },
        }
    
    RETURN_TYPES = ("IMAGE", "MASK", "BOOLEAN")
    RETURN_NAMES = ("image", "expanded_mask", "Whether to extend")
    FUNCTION = "crop_with_mask_protection"
    CATEGORY = "💧 Goohai Toolbox/Image"
    DESCRIPTION = "Crop Image via Protection Mask, Preserving Protected Area"

    def crop_with_mask_protection(self, image, width, height, fill_mode, protection_mask=None, protection_expand_coeff=1.0, divisor=0):
        # Process integer divisor
        if divisor > 0:
            width = (width // divisor) * divisor
            height = (height // divisor) * divisor
            # Ensure width and height are at least 1
            width = max(1, width)
            height = max(1, height)
        
        # Convert to PIL for easy processing
        image_pil = self.tensor_to_pil(image)
        
        # Get original image size
        W, H = image_pil.size
        W2, H2 = width, height
        
        # Initialize expanded mask and expansion flag
        expand_mask = None
        is_expand = 0
        
        # Check mask input
        if protection_mask is None:
            # No mask input provided, use cover mode to center crop
            return self.cover_crop_and_resize(image, width, height)
        
        # Process mask
        protection_mask_pil = self.tensor_to_pil(protection_mask.unsqueeze(-1))
        
        # Calculate the white area information of the mask
        protection_mask_array = np.array(protection_mask_pil.convert("L"))
        protection_mask_binary = protection_mask_array > 127
        
        if not protection_mask_binary.any():
            # Mask is all black, use cover mode for center crop
            return self.cover_crop_and_resize(image, width, height)
        
        # Find boundary of white area
        white_pixels = np.where(protection_mask_binary)
        y_min, y_max = np.min(white_pixels[0]), np.max(white_pixels[0])
        x_min, x_max = np.min(white_pixels[1]), np.max(white_pixels[1])
        
        # Process protection expansion coefficient
        if protection_expand_coeff != 1.0:
            # Calculate width and height of original mask rectangle
            w_original = x_max - x_min + 1
            h_original = y_max - y_min + 1
            
            # Calculate width and height after expansion
            w_expanded = int(w_original * protection_expand_coeff)
            h_expanded = int(h_original * protection_expand_coeff)
            
            # Calculate the width and height that need to be expanded
            w_expand = w_expanded - w_original
            h_expand = h_expanded - h_original
            
            # Calculate the new boundary (ensure it does not exceed the original image boundary)
            x_min_new = max(0, x_min - w_expand // 2)
            x_max_new = min(W - 1, x_max + w_expand // 2)
            y_min_new = max(0, y_min - h_expand // 2)
            y_max_new = min(H - 1, y_max + h_expand // 2)
            
            # If boundary does not change after expansion, use original boundary
            if (x_min_new != x_min or x_max_new != x_max or 
                y_min_new != y_min or y_max_new != y_max):
                x_min, x_max = x_min_new, x_max_new
                y_min, y_max = y_min_new, y_max_new
        
        # Calculate the minimum bounding rectangle of the white area of the mask
        w0 = x_max - x_min + 1
        h0 = y_max - y_min + 1
        x0 = (x_min + x_max) / 2
        y0 = (y_min + y_max) / 2
        
        # Calculate the distance from the mask to the boundary
        h1 = y_min  # Distance from mask top edge to canvas top
        h2 = H - 1 - y_max  # Distance from mask bottom edge to canvas bottom
        v1 = x_min  # Distance from mask left edge to canvas left edge
        v2 = W - 1 - x_max  # Distance from mask right edge to canvas right edge
        
        # Calculate the aspect ratio
        a = W / H
        b = W2 / H2
        
        # Case A: a < b
        if a < b:
            # Rectangle D: width equals original image width W, height is mask height h0
            # Top edge coincides with the top edge of the mask, bottom edge coincides with the bottom edge of the mask
            rect_D_top = y_min
            rect_D_bottom = y_max + 1
            rect_D_left = 0
            rect_D_right = W
            
            # Calculate the expected height of the rectangular area
            rect_height_required = W / b
            
            # Compare rectangle area expected height with mask height
            if rect_height_required >= h0:
                # Needs height of expansion rectangle D
                height_expand = rect_height_required - h0
                
                # Calculate top and bottom expansion amounts
                if h1 + h2 > 0:
                    top_expand = height_expand * (h1 / (h1 + h2))
                    bottom_expand = height_expand - top_expand
                else:
                    # No expansion space available, directly use rectangle D
                    top_expand = 0
                    bottom_expand = 0
                
                # Calculate the boundary of rectangle E
                rect_E_top = max(0, rect_D_top - top_expand)
                rect_E_bottom = min(H, rect_D_bottom + bottom_expand)
                rect_E_left = 0
                rect_E_right = W
                
                # Crop rectangular E region
                crop_left = int(rect_E_left)
                crop_top = int(rect_E_top)
                crop_right = int(rect_E_right)
                crop_bottom = int(rect_E_bottom)
                
                cropped_img = image_pil.crop((crop_left, crop_top, crop_right, crop_bottom))
                
                # Scale proportionally to target size
                resized_img = cropped_img.resize((W2, H2), Image.Resampling.LANCZOS)
                
                # Create all-black extended mask (no fill)
                expand_mask = self.create_black_mask(W2, H2)
                
                return (self.pil_to_tensor(resized_img), expand_mask, is_expand)
            else:
                # Directly use rectangle D area
                crop_left = int(rect_D_left)
                crop_top = int(rect_D_top)
                crop_right = int(rect_D_right)
                crop_bottom = int(rect_D_bottom)
                
                cropped_img = image_pil.crop((crop_left, crop_top, crop_right, crop_bottom))
                
                # Scale proportionally so height equals target height
                crop_h = crop_bottom - crop_top
                crop_w = crop_right - crop_left
                
                # Calculate the scaling ratio
                scale_factor = H2 / crop_h
                new_width = int(crop_w * scale_factor)
                
                # Scale first
                resized_img = cropped_img.resize((new_width, H2), Image.Resampling.LANCZOS)
                
                # Create canvas of target size
                target_img = Image.new("RGB", (W2, H2), (0, 0, 0))
                
                # Calculate the left and right padding positions
                if new_width < W2:
                    # Needs left and right padding
                    left_pad = (W2 - new_width) // 2
                    
                    # Check if expansion condition met (single-side padding exceeds 0.5% of target width)
                    if left_pad > W2 * 0.005:
                        is_expand = 1
                    
                    # Create extended mask (white is fill area)
                    expand_mask = self.create_extension_mask(W2, H2, left_pad, new_width, "horizontal")
                    
                    # Select padding method based on fill mode
                    if fill_mode == "white":
                        # White fill
                        target_img = Image.new("RGB", (W2, H2), (255, 255, 255))
                    elif fill_mode == "black":
                        # Black fill
                        target_img = Image.new("RGB", (W2, H2), (0, 0, 0))
                    elif fill_mode == "gray":
                        # Gray fill
                        target_img = Image.new("RGB", (W2, H2), (128, 128, 128))
                    elif fill_mode == "border_color":
                        # border_color_fill
                        if crop_w > 1:
                            # Get left and right boundary colors
                            left_edge = cropped_img.crop((0, 0, 1, crop_h))
                            left_edge_resized = left_edge.resize((1, H2), Image.Resampling.LANCZOS)
                            left_color = self.get_dominant_color(left_edge_resized)
                            
                            right_edge = cropped_img.crop((crop_w-1, 0, crop_w, crop_h))
                            right_edge_resized = right_edge.resize((1, H2), Image.Resampling.LANCZOS)
                            right_color = self.get_dominant_color(right_edge_resized)
                            
                            # Create left and right padding
                            for x in range(W2):
                                if x < left_pad:
                                    # Left padding area
                                    color = left_color
                                elif x >= left_pad + new_width:
                                    # Right padding area
                                    color = right_color
                                else:
                                    # Image region
                                    continue
                                
                                for y in range(H2):
                                    target_img.putpixel((x, y), color)
                    else:  # Projection mode (original mode)
                        # Get left and right boundary colors
                        if crop_w > 1:
                            left_edge = cropped_img.crop((0, 0, 1, crop_h))
                            left_edge_resized = left_edge.resize((1, H2), Image.Resampling.LANCZOS)
                            left_color = self.get_average_color(left_edge_resized)
                            
                            right_edge = cropped_img.crop((crop_w-1, 0, crop_w, crop_h))
                            right_edge_resized = right_edge.resize((1, H2), Image.Resampling.LANCZOS)
                            right_color = self.get_average_color(right_edge_resized)
                            
                            # Create gradient fill
                            for x in range(W2):
                                if x < left_pad:
                                    # Left padding area
                                    ratio = x / left_pad
                                    color = self.blend_colors(left_color, (0, 0, 0), ratio)
                                elif x >= left_pad + new_width:
                                    # Right padding area
                                    ratio = (x - left_pad - new_width) / (W2 - left_pad - new_width)
                                    color = self.blend_colors((0, 0, 0), right_color, ratio)
                                else:
                                    # Image region
                                    continue
                                
                                for y in range(H2):
                                    target_img.putpixel((x, y), color)
                    
                    # Paste scaled image
                    target_img.paste(resized_img, (left_pad, 0))
                    
                    # Projection mode requires applying Gaussian blur to smooth edges
                    if fill_mode == "projection":
                        target_img = target_img.filter(ImageFilter.GaussianBlur(radius=1))
                else:
                    # No fill needed, create full black expanded mask
                    expand_mask = self.create_black_mask(W2, H2)
                    target_img = resized_img
                
                return (self.pil_to_tensor(target_img), expand_mask, is_expand)
        
        # Case B: a >= b (including a = b)
        else:
            # Rectangle F: height equals original image height H, width is mask width w0
            # Left edge coincides with mask left edge, right edge coincides with mask right edge
            rect_F_left = x_min
            rect_F_right = x_max + 1
            rect_F_top = 0
            rect_F_bottom = H
            
            # Calculate the expected width of the rectangular area
            rect_width_required = H * b
            
            # Compare rectangle area expected width with mask width
            if rect_width_required >= w0:
                # Needs width of expansion rectangle F
                width_expand = rect_width_required - w0
                
                # Calculate the left and right expansion amounts
                if v1 + v2 > 0:
                    left_expand = width_expand * (v1 / (v1 + v2))
                    right_expand = width_expand - left_expand
                else:
                    # No expansion space available, directly use rectangle F
                    left_expand = 0
                    right_expand = 0
                
                # Calculate the boundary of rectangle G
                rect_G_left = max(0, rect_F_left - left_expand)
                rect_G_right = min(W, rect_F_right + right_expand)
                rect_G_top = 0
                rect_G_bottom = H
                
                # Crop rectangular G region
                crop_left = int(rect_G_left)
                crop_top = int(rect_G_top)
                crop_right = int(rect_G_right)
                crop_bottom = int(rect_G_bottom)
                
                cropped_img = image_pil.crop((crop_left, crop_top, crop_right, crop_bottom))
                
                # Scale proportionally to target size
                resized_img = cropped_img.resize((W2, H2), Image.Resampling.LANCZOS)
                
                # Create all-black extended mask (no fill)
                expand_mask = self.create_black_mask(W2, H2)
                
                return (self.pil_to_tensor(resized_img), expand_mask, is_expand)
            else:
                # Directly use rectangle F area
                crop_left = int(rect_F_left)
                crop_top = int(rect_F_top)
                crop_right = int(rect_F_right)
                crop_bottom = int(rect_F_bottom)
                
                cropped_img = image_pil.crop((crop_left, crop_top, crop_right, crop_bottom))
                
                # Scale proportionally so width equals target width
                crop_w = crop_right - crop_left
                crop_h = crop_bottom - crop_top
                
                # Calculate the scaling ratio
                scale_factor = W2 / crop_w
                new_height = int(crop_h * scale_factor)
                
                # Scale first
                resized_img = cropped_img.resize((W2, new_height), Image.Resampling.LANCZOS)
                
                # Create canvas of target size
                target_img = Image.new("RGB", (W2, H2), (0, 0, 0))
                
                # Calculate top and bottom padding positions
                if new_height < H2:
                    # Needs top and bottom padding
                    top_pad = (H2 - new_height) // 2
                    
                    # Check if expansion condition met (single-side padding exceeds 0.5% of target height)
                    if top_pad > H2 * 0.005:
                        is_expand = 1
                    
                    # Create extended mask (white is fill area)
                    expand_mask = self.create_extension_mask(W2, H2, top_pad, new_height, "vertical")
                    
                    # Select padding method based on fill mode
                    if fill_mode == "white":
                        # White fill
                        target_img = Image.new("RGB", (W2, H2), (255, 255, 255))
                    elif fill_mode == "black":
                        # Black fill
                        target_img = Image.new("RGB", (W2, H2), (0, 0, 0))
                    elif fill_mode == "gray":
                        # Gray fill
                        target_img = Image.new("RGB", (W2, H2), (128, 128, 128))
                    elif fill_mode == "border_color":
                        # border_color_fill
                        if crop_h > 1:
                            # Get top and bottom boundary colors
                            top_edge = cropped_img.crop((0, 0, crop_w, 1))
                            top_edge_resized = top_edge.resize((W2, 1), Image.Resampling.LANCZOS)
                            top_color = self.get_dominant_color(top_edge_resized)
                            
                            bottom_edge = cropped_img.crop((0, crop_h-1, crop_w, crop_h))
                            bottom_edge_resized = bottom_edge.resize((W2, 1), Image.Resampling.LANCZOS)
                            bottom_color = self.get_dominant_color(bottom_edge_resized)
                            
                            # Create top and bottom padding
                            for y in range(H2):
                                if y < top_pad:
                                    # Top fill area
                                    color = top_color
                                elif y >= top_pad + new_height:
                                    # Bottom fill area
                                    color = bottom_color
                                else:
                                    # Image region
                                    continue
                                
                                for x in range(W2):
                                    target_img.putpixel((x, y), color)
                    else:  # Projection mode (original mode)
                        # Get top and bottom boundary colors
                        if crop_h > 1:
                            top_edge = cropped_img.crop((0, 0, crop_w, 1))
                            top_edge_resized = top_edge.resize((W2, 1), Image.Resampling.LANCZOS)
                            top_color = self.get_average_color(top_edge_resized)
                            
                            bottom_edge = cropped_img.crop((0, crop_h-1, crop_w, crop_h))
                            bottom_edge_resized = bottom_edge.resize((W2, 1), Image.Resampling.LANCZOS)
                            bottom_color = self.get_average_color(bottom_edge_resized)
                            
                            # Create gradient fill
                            for y in range(H2):
                                if y < top_pad:
                                    # Top fill area
                                    ratio = y / top_pad
                                    color = self.blend_colors(top_color, (0, 0, 0), ratio)
                                elif y >= top_pad + new_height:
                                    # Bottom fill area
                                    ratio = (y - top_pad - new_height) / (H2 - top_pad - new_height)
                                    color = self.blend_colors((0, 0, 0), bottom_color, ratio)
                                else:
                                    # Image region
                                    continue
                                
                                for x in range(W2):
                                    target_img.putpixel((x, y), color)
                    
                    # Paste scaled image
                    target_img.paste(resized_img, (0, top_pad))
                    
                    # Projection mode requires applying Gaussian blur to smooth edges
                    if fill_mode == "projection":
                        target_img = target_img.filter(ImageFilter.GaussianBlur(radius=1))
                else:
                    # No fill needed, create full black expanded mask
                    expand_mask = self.create_black_mask(W2, H2)
                    target_img = resized_img
                
                return (self.pil_to_tensor(target_img), expand_mask, is_expand)
    
    def cover_crop_and_resize(self, image, width, height):
        """Cover mode: fill one direction to canvas, crop excess in other direction, scale proportionally without stretching"""
        image_pil = self.tensor_to_pil(image)
        W, H = image_pil.size
        W2, H2 = width, height
        
        # Calculate aspect ratio of original image and target size
        src_ratio = W / H
        dst_ratio = W2 / H2
        
        # Determine scaling strategy
        if src_ratio > dst_ratio:
            # Original image is wider, scale by height (height fills, width cropped)
            scale_factor = H2 / H
            new_width = int(W * scale_factor)
            # Scale first
            resized_img = image_pil.resize((new_width, H2), Image.Resampling.LANCZOS)
            # Calculate the horizontal cropping position (centered)
            left = (new_width - W2) // 2
            right = left + W2
            # crop
            cropped_img = resized_img.crop((left, 0, right, H2))
        else:
            # Original image is taller or proportional, scale by width (width fills, height cropped)
            scale_factor = W2 / W
            new_height = int(H * scale_factor)
            # Scale first
            resized_img = image_pil.resize((W2, new_height), Image.Resampling.LANCZOS)
            # Calculate the vertical cropping position (centered)
            top = (new_height - H2) // 2
            bottom = top + H2
            # crop
            cropped_img = resized_img.crop((0, top, W2, bottom))
        
        # Create all-black extended mask (no fill)
        expand_mask = self.create_black_mask(width, height)
        is_expand = 0
        
        return (self.pil_to_tensor(cropped_img), expand_mask, is_expand)
    
    def create_black_mask(self, width, height):
        """Create full black mask"""
        mask_array = np.zeros((height, width), dtype=np.float32)
        mask_tensor = torch.from_numpy(mask_array).unsqueeze(0)
        return mask_tensor
    
    def create_extension_mask(self, width, height, pad_size, content_size, direction):
        """Create extended mask, white area indicates filled part"""
        mask_array = np.zeros((height, width), dtype=np.float32)
        
        if direction == "horizontal":
            # Horizontal padding (left and right padding)
            left_pad = pad_size
            right_pad = width - pad_size - content_size
            
            # Set left and right padding areas to white
            if left_pad > 0:
                mask_array[:, :left_pad] = 1.0
            if right_pad > 0:
                mask_array[:, width-right_pad:] = 1.0
        else:  # vertical
            # Vertical direction padding (top and bottom)
            top_pad = pad_size
            bottom_pad = height - pad_size - content_size
            
            # Set top and bottom padding areas to white
            if top_pad > 0:
                mask_array[:top_pad, :] = 1.0
            if bottom_pad > 0:
                mask_array[height-bottom_pad:, :] = 1.0
        
        mask_tensor = torch.from_numpy(mask_array).unsqueeze(0)
        return mask_tensor
    
    def tensor_to_pil(self, tensor):
        """Convert torch tensor to PIL image"""
        if len(tensor.shape) == 4:
            tensor = tensor[0]  # Take the first from batch
        
        # Convert to numpy
        if tensor.device.type == "cuda":
            tensor = tensor.cpu()
        
        tensor = tensor.numpy()
        
        # Normalize to 0-255
        if tensor.max() <= 1.0:
            tensor = tensor * 255
        
        tensor = tensor.astype(np.uint8)
        
        if len(tensor.shape) == 2:  # Single channel
            return Image.fromarray(tensor, mode='L')
        elif tensor.shape[2] == 1:  # single channel
            return Image.fromarray(tensor[:, :, 0], mode='L')
        elif tensor.shape[2] == 3:  # three channels
            return Image.fromarray(tensor, mode='RGB')
        else:  # four channels
            return Image.fromarray(tensor[:, :, :3], mode='RGB')
    
    def pil_to_tensor(self, pil_image):
        """Convert PIL image to torch tensor"""
        # Convert to numpy
        image_array = np.array(pil_image).astype(np.float32) / 255.0
        
        # Ensure RGB format
        if len(image_array.shape) == 2:
            image_array = np.stack([image_array] * 3, axis=-1)
        elif image_array.shape[2] == 4:
            image_array = image_array[:, :, :3]
        elif image_array.shape[2] == 1:
            image_array = np.stack([image_array[:, :, 0]] * 3, axis=-1)
        
        # Convert to torch tensor
        tensor = torch.from_numpy(image_array).unsqueeze(0)
        
        return tensor
    
    def get_average_color(self, pil_image):
        """Get average image color"""
        image_array = np.array(pil_image)
        
        if len(image_array.shape) == 2:  # Grayscale image
            avg_value = np.mean(image_array)
            return (int(avg_value), int(avg_value), int(avg_value))
        else:  # RGB image
            avg_r = np.mean(image_array[:, :, 0])
            avg_g = np.mean(image_array[:, :, 1])
            avg_b = np.mean(image_array[:, :, 2])
            return (int(avg_r), int(avg_g), int(avg_b))
    
    def get_dominant_color(self, pil_image):
        """Get average color with highest frequency and similar colors (excluding high-contrast, low-count colors)"""
        image_array = np.array(pil_image)
        
        # If grayscale image, convert to RGB format
        if len(image_array.shape) == 2:
            image_array = np.stack([image_array] * 3, axis=-1)
        
        # Convert image to 2D array (pixels, 3)
        pixels = image_array.reshape(-1, 3)
        
        # Calculate the average color of all pixels
        avg_color = np.mean(pixels, axis=0)
        
        # Calculate the Euclidean distance between each pixel and the average color
        distances = np.sqrt(np.sum((pixels - avg_color) ** 2, axis=1))
        
        # Calculate the mean and standard deviation of distances
        mean_distance = np.mean(distances)
        std_distance = np.std(distances)
        
        # Set threshold: exclude pixels with distance greater than mean + std/2 (exclude colors with high contrast)
        threshold = mean_distance + std_distance / 2
        
        # Filter pixels with similar colors
        similar_pixels = pixels[distances <= threshold]
        
        # If too few similar pixels (< 30% of total pixels), relax threshold
        if len(similar_pixels) < len(pixels) * 0.3:
            threshold = mean_distance + std_distance
            similar_pixels = pixels[distances <= threshold]
        
        # Calculate the average color of similar pixels
        if len(similar_pixels) > 0:
            dominant_color = np.mean(similar_pixels, axis=0)
        else:
            # If no similar pixels, use average color of all pixels
            dominant_color = avg_color
        
        return (int(dominant_color[0]), int(dominant_color[1]), int(dominant_color[2]))
    
    def blend_colors(self, color1, color2, ratio):
        """Blend two colors"""
        r = int(color1[0] * (1 - ratio) + color2[0] * ratio)
        g = int(color1[1] * (1 - ratio) + color2[1] * ratio)
        b = int(color1[2] * (1 - ratio) + color2[2] * ratio)
        return (r, g, b)


# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "GohaiImageCropWithMaskProtection": GohaiImageCropWithMaskProtection
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GohaiImageCropWithMaskProtection": "Goohai - Crop Image (Subject Protection)"
}
