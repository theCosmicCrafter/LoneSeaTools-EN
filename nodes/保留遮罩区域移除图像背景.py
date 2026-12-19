import torch
import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageFilter
import nodes
import folder_paths

class RemoveBackgroundWithMask:
    """
    Goohai - Remove Background Keep Mask Area
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "mask": ("MASK",),
                "mask_fill_holes": ("BOOLEAN", {"default": True}),
                "mask_crop": ("BOOLEAN", {"default": True}),
                "crop_factor": ("FLOAT", {"default": 1.2, "min": 1.0, "max": 2.0, "step": 0.1}),
                "image_stroke": ("INT", {"default": 0, "min": 0, "max": 512}),
                "stroke_color": ("GHCOLOR", {"default": "#364254"}),
            }
        }
    
    RETURN_TYPES = ("IMAGE", "IMAGE", "MASK")
    RETURN_NAMES = ("rgba_image", "rgb_image", "mask")
    FUNCTION = "remove_background"
    CATEGORY = "💧Goohai Toolbox/Image"
    
    def remove_background(self, image, mask, mask_fill_holes, mask_crop, crop_factor, image_stroke, stroke_color):
        # Get batch size
        batch_size = image.shape[0]
        
        # Process each image
        rgba_results = []
        rgb_results = []
        mask_results = []
        
        for i in range(batch_size):
            # Get current image and mask
            image_tensor = image[i]  # [H, W, 3]
            mask_tensor = mask[0] if i >= mask.shape[0] else mask[i]  # [H, W]
            
            # Process a single image
            rgba_tensor, rgb_tensor, mask_tensor = self.process_single_image(
                image_tensor, mask_tensor, mask_fill_holes, mask_crop, crop_factor, image_stroke, stroke_color
            )
            
            rgba_results.append(rgba_tensor)
            rgb_results.append(rgb_tensor)
            mask_results.append(mask_tensor)
        
        # Merge batch results
        rgba_batch = torch.cat(rgba_results, dim=0)
        rgb_batch = torch.cat(rgb_results, dim=0)
        mask_batch = torch.cat(mask_results, dim=0)
        
        return (rgba_batch, rgb_batch, mask_batch)
    
    def process_single_image(self, image_tensor, mask_tensor, fill_holes, crop_mask, crop_factor, stroke_width, stroke_color):
        # Convert tensor to PIL image
        image_pil = self.tensor2pil(image_tensor)
        
        # Process mask tensor
        if len(mask_tensor.shape) == 3:
            mask_tensor = mask_tensor.squeeze(0)
        
        # Convert mask tensor to PIL image
        mask_array = (mask_tensor.cpu().numpy() * 255).astype(np.uint8)
        mask_pil = Image.fromarray(mask_array, mode="L")
        
        # Convert to RGBA mode
        image_rgba = image_pil.convert("RGBA")
        
        # 1. Mask hole-fill
        if fill_holes:
            mask_array = np.array(mask_pil)
            mask_array = self.fill_mask_holes(mask_array)
            mask_pil = Image.fromarray(mask_array, mode="L")
        
        # 2. Mask crop (accounting for stroke width)
        if crop_mask:
            # Extra expansion needed for the stroke (keep stroke fully visible)
            stroke_expansion = max(0, stroke_width) if stroke_width > 0 else 0
            image_rgba, mask_pil = self.crop_with_expansion(
                image_rgba, mask_pil, crop_factor, stroke_expansion
            )
        else:
            # If not cropping, keep mask and image sizes consistent
            if mask_pil.size != image_rgba.size:
                mask_pil = mask_pil.resize(image_rgba.size, Image.NEAREST)
        
        # 3. Apply mask to image
        result_rgba = self.apply_mask_to_image(image_rgba, mask_pil)
        
        # 4. Image stroke
        if stroke_width > 0:
            result_rgba = self.add_image_stroke(result_rgba, mask_pil, stroke_width, stroke_color)
        
        # 5. Build RGB image (transparent areas filled with stroke color)
        rgb_image = self.rgba_to_rgb(result_rgba, stroke_color)
        
        # 6. Process output mask
        output_mask = self.pil_to_mask(mask_pil)
        
        # Convert back to tensor (ComfyUI standard format)
        rgba_tensor = self.pil2tensor(result_rgba)
        rgb_tensor = self.pil2tensor(rgb_image)
        mask_tensor = output_mask.unsqueeze(0)  # [1, H, W]
        
        return rgba_tensor, rgb_tensor, mask_tensor
    
    def fill_mask_holes(self, mask_array):
        """Fill holes inside the mask"""
        try:
            from scipy import ndimage
            # Fill holes via morphology
            filled_mask = ndimage.binary_fill_holes(mask_array > 128)
            return (filled_mask * 255).astype(np.uint8)
        except ImportError:
            # Fall back to a simple fill when scipy is unavailable
            print("Warning: scipy unavailable, using simple hole-fill method")
            return self.simple_fill_holes(mask_array)
    
    def simple_fill_holes(self, mask_array):
        """Simple hole fill (no scipy)"""
        # Create a copy
        filled = mask_array.copy()
        h, w = filled.shape
        
        # Simple flood fill
        def flood_fill(x, y, target, replacement):
            stack = [(x, y)]
            while stack:
                x, y = stack.pop()
                if x < 0 or x >= w or y < 0 or y >= h:
                    continue
                if filled[y, x] != target:
                    continue
                filled[y, x] = replacement
                stack.extend([(x+1, y), (x-1, y), (x, y+1), (x, y-1)])
        
        # Flood-fill background from edges
        for x in range(w):
            if filled[0, x] < 128:
                flood_fill(x, 0, filled[0, x], 255)
            if filled[h-1, x] < 128:
                flood_fill(x, h-1, filled[h-1, x], 255)
        
        for y in range(h):
            if filled[y, 0] < 128:
                flood_fill(0, y, filled[y, 0], 255)
            if filled[y, w-1] < 128:
                flood_fill(w-1, y, filled[y, w-1], 255)
        
        # Invert the fill result
        filled = 255 - filled
        return filled
    
    def crop_with_expansion(self, image, mask, expansion_factor, stroke_expansion=0):
        """Crop image to mask region with expansion so the stroke stays visible"""
        mask_array = np.array(mask)
        
        # Find non-zero mask region
        coords = np.column_stack(np.where(mask_array > 128))
        if len(coords) == 0:
            return image, mask
        
        y_min, x_min = coords.min(axis=0)
        y_max, x_max = coords.max(axis=0)
        
        # Compute original region size
        width = x_max - x_min
        height = y_max - y_min
        
        # Compute expanded region (crop factor + stroke expansion)
        expand_w = int(width * (expansion_factor - 1.0) / 2) + stroke_expansion
        expand_h = int(height * (expansion_factor - 1.0) / 2) + stroke_expansion
        
        new_x_min = max(0, x_min - expand_w)
        new_y_min = max(0, y_min - expand_h)
        new_x_max = min(image.width, x_max + expand_w)
        new_y_max = min(image.height, y_max + expand_h)
        
        # Needed canvas expansion (when crop region exceeds image bounds)
        left_expand = max(0, expand_w - x_min)  # px to expand on the left
        top_expand = max(0, expand_h - y_min)   # px to expand on top
        right_expand = max(0, (x_max + expand_w) - image.width)   # px to expand on the right
        bottom_expand = max(0, (y_max + expand_h) - image.height) # px to expand on the bottom
        
        # Create a new canvas if any side needs expansion
        if left_expand > 0 or top_expand > 0 or right_expand > 0 or bottom_expand > 0:
            # Compute new canvas size
            canvas_width = (new_x_max - new_x_min) + left_expand + right_expand
            canvas_height = (new_y_max - new_y_min) + top_expand + bottom_expand
            
            # Create new canvas (transparent)
            new_image = Image.new("RGBA", (canvas_width, canvas_height), (0, 0, 0, 0))
            new_mask = Image.new("L", (canvas_width, canvas_height), 0)
            
            # Paste position of original content on the new canvas
            # Keep content centered and stroke fully visible
            paste_x = left_expand
            paste_y = top_expand
            
            # Region to crop from the original
            crop_x_min = max(0, new_x_min)
            crop_y_min = max(0, new_y_min)
            crop_x_max = min(image.width, new_x_max)
            crop_y_max = min(image.height, new_y_max)
            
            # Crop original content
            if crop_x_max > crop_x_min and crop_y_max > crop_y_min:
                cropped_image = image.crop((crop_x_min, crop_y_min, crop_x_max, crop_y_max))
                cropped_mask = mask.crop((crop_x_min, crop_y_min, crop_x_max, crop_y_max))
                
                # Paste onto new canvas
                new_image.paste(cropped_image, (paste_x, paste_y))
                new_mask.paste(cropped_mask, (paste_x, paste_y))
            
            return new_image, new_mask
        else:
            # Direct crop (no canvas expansion needed)
            crop_box = (new_x_min, new_y_min, new_x_max, new_y_max)
            return image.crop(crop_box), mask.crop(crop_box)
    
    def apply_mask_to_image(self, image, mask):
        """Apply mask to image, cutting out the background"""
        # Ensure mask matches image size
        if mask.size != image.size:
            mask = mask.resize(image.size, Image.NEAREST)
        
        # Create alpha channel
        alpha = np.array(mask)
        alpha = np.where(alpha > 128, 255, 0).astype(np.uint8)
        
        # Split RGB and A channels
        rgb = np.array(image.convert("RGB"))
        rgba = np.dstack((rgb, alpha))
        
        return Image.fromarray(rgba, "RGBA")
    
    def add_image_stroke(self, image, mask, stroke_width, stroke_color):
        """Add image stroke, uniform width and fully visible"""
        if stroke_width <= 0:
            return image
        
        # Ensure mask matches image size
        if mask.size != image.size:
            mask = mask.resize(image.size, Image.NEAREST)
        
        # Convert color string to RGB tuple
        if isinstance(stroke_color, str):
            stroke_rgb = self.hex_to_rgb(stroke_color)
        else:
            stroke_rgb = self.parse_color_object(stroke_color)
        
        # Build stroke image (more precise method)
        stroke_image = Image.new("RGBA", image.size, (0, 0, 0, 0))
        
        # Create stroke via image dilation
        # Create a temp mask for stroke generation
        temp_mask = mask.copy()
        
        # Multiple dilations create stroke width
        for i in range(stroke_width):
            temp_mask = temp_mask.filter(ImageFilter.MaxFilter(3))
        
        # Subtract original mask from dilated mask for the pure stroke region
        stroke_only = Image.new("L", mask.size, 0)
        stroke_only_array = np.array(temp_mask) - np.array(mask)
        stroke_only_array = np.clip(stroke_only_array, 0, 255).astype(np.uint8)
        stroke_only = Image.fromarray(stroke_only_array, "L")
        
        # Draw stroke on the stroke image
        stroke_data = np.array(stroke_image)
        stroke_only_array = np.array(stroke_only)
        
        # Apply stroke color
        stroke_positions = stroke_only_array > 0
        stroke_data[stroke_positions, 0] = stroke_rgb[0]  # R
        stroke_data[stroke_positions, 1] = stroke_rgb[1]  # G
        stroke_data[stroke_positions, 2] = stroke_rgb[2]  # B
        stroke_data[stroke_positions, 3] = 255  # A
        
        stroke_image = Image.fromarray(stroke_data, "RGBA")
        
        # Merge stroke and original (stroke below, image above)
        result = Image.alpha_composite(stroke_image, image)
        return result
    
    def rgba_to_rgb(self, rgba_image, stroke_color):
        """Convert RGBA to RGB, filling transparency with the given color"""
        # Convert color string to RGB tuple
        if isinstance(stroke_color, str):
            bg_rgb = self.hex_to_rgb(stroke_color)
        else:
            bg_rgb = self.parse_color_object(stroke_color)
        
        # Create background image
        bg_image = Image.new("RGB", rgba_image.size, bg_rgb)
        
        # Composite RGBA image onto background
        rgba_array = np.array(rgba_image)
        rgb_array = np.array(bg_image)
        
        # Blend via alpha channel
        alpha = rgba_array[:, :, 3:] / 255.0
        rgb_result = (rgba_array[:, :, :3] * alpha + rgb_array * (1 - alpha)).astype(np.uint8)
        
        return Image.fromarray(rgb_result, "RGB")
    
    def hex_to_rgb(self, hex_color):
        """Convert hex color to RGB tuple"""
        hex_color = hex_color.lstrip('#')
        if len(hex_color) == 3:
            hex_color = ''.join([c*2 for c in hex_color])
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    
    def parse_color_object(self, color_obj):
        """Parse a ComfyUI color object"""
        # ComfyUI color objects may come in different formats
        # Try a few common formats
        
        # dict format
        if isinstance(color_obj, dict):
            if 'r' in color_obj and 'g' in color_obj and 'b' in color_obj:
                return (color_obj['r'], color_obj['g'], color_obj['b'])
            elif 'hex' in color_obj:
                return self.hex_to_rgb(color_obj['hex'])
        
        # list/tuple format
        if isinstance(color_obj, (list, tuple)) and len(color_obj) >= 3:
            return tuple(int(c) for c in color_obj[:3])
        
        # Default to white
        return (255, 255, 255)
    
    def pil_to_mask(self, pil_image):
        """Convert PIL image to mask tensor"""
        if pil_image.mode != 'L':
            pil_image = pil_image.convert('L')
        mask_array = np.array(pil_image).astype(np.float32) / 255.0
        return torch.from_numpy(mask_array)
    
    def tensor2pil(self, image_tensor):
        """Convert tensor to PIL image (ComfyUI format)"""
        # Ensure CPU tensor
        if isinstance(image_tensor, torch.Tensor):
            image_tensor = image_tensor.cpu()
        
        # Convert to numpy array
        if isinstance(image_tensor, torch.Tensor):
            image_np = image_tensor.numpy()
        else:
            image_np = image_tensor
        
        # Handle different dimensions
        if image_np.ndim == 3:
            # [H, W, C] format
            image_np = (image_np * 255).astype(np.uint8)
        elif image_np.ndim == 4:
            # [B, H, W, C] format, take first
            image_np = (image_np[0] * 255).astype(np.uint8)
        
        return Image.fromarray(image_np)
    
    def pil2tensor(self, image):
        """Convert PIL image to tensor (ComfyUI format)"""
        # Convert to numpy array
        if isinstance(image, Image.Image):
            image_np = np.array(image).astype(np.float32) / 255.0
        else:
            image_np = image.astype(np.float32) / 255.0
        
        # Ensure [B, H, W, C] format
        if image_np.ndim == 3:
            image_np = np.expand_dims(image_np, axis=0)
        
        return torch.from_numpy(image_np)

# Node registration
NODE_CLASS_MAPPINGS = {
    "RemoveBackgroundWithMask": RemoveBackgroundWithMask
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "RemoveBackgroundWithMask": "Goohai - Remove Background Keep Mask Area"
}