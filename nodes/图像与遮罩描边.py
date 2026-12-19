import torch
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps
import cv2

class GoohaiImageMaskStroke:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "unit": (["px", "percent"],),
                "mode": (["outside", "center", "inside"],),
                "stroke_width": ("INT", {"default": 20, "min": 0, "max": 500, "step": 1}),
                "stroke_color": ("GHCOLOR", {"default": "#364254"}),
                "blur": ("INT", {"default": 0, "min": 0, "max": 100, "step": 1}),
                "smooth": ("INT", {"default": 0, "min": 0, "max": 100, "step": 1}),
                "output_channel": (["follow input", "RGB", "RGBA"],),
            },
            "optional": {
                "image": ("IMAGE",),
                "mask": ("MASK",),
            }
        }
    
    RETURN_TYPES = ("IMAGE", "MASK")
    RETURN_NAMES = ("image", "mask")
    FUNCTION = "apply_stroke"
    CATEGORY = "💧Goohai Toolbox/Image"

    def apply_stroke(self, unit, mode, stroke_width, stroke_color, blur, smooth, output_channel, image=None, mask=None):
        # Process the image batch
        result_images = []
        result_masks = []
        
        # No image but a mask: create a blank image
        if image is None and mask is not None:
            # Build grayscale image from the mask
            mask_np = mask.cpu().numpy().squeeze()
            if mask_np.ndim == 3:
                mask_np = mask_np[0]  # take first channel
            # RGB image with mask value on all channels
            image = torch.stack([
                torch.tensor(mask_np),
                torch.tensor(mask_np),
                torch.tensor(mask_np)
            ], dim=-1).unsqueeze(0)  # add batch dim
        
        # Neither image nor mask: return empty
        if image is None and mask is None:
            return (torch.zeros((1, 64, 64, 3)), torch.zeros((1, 64, 64)))
        
        # Determine batch size
        batch_size = image.shape[0] if image is not None else mask.shape[0]
        
        for i in range(batch_size):
            # Process single image
            img_tensor = image[i] if image is not None else None
            mask_tensor = mask[i] if mask is not None and i < mask.shape[0] else None
            
            # Convert input image to PIL
            image_pil = self.tensor_to_pil(img_tensor) if img_tensor is not None else None
            orig_size = image_pil.size if image_pil is not None else None
            
            # Resolve stroke color
            stroke_color = self.hex_to_rgb(stroke_color)
            
            # Check the mask
            if mask_tensor is not None:
                mask_np = mask_tensor.cpu().numpy().squeeze()
                if image_pil is not None and mask_np.shape[:2] != (img_tensor.shape[0], img_tensor.shape[1]):
                    raise ValueError(f"Image and mask sizes differ: image {img_tensor.shape[:2]}, mask {mask_np.shape[:2]}")
                mask_pil = Image.fromarray((mask_np * 255).astype(np.uint8))
            else:
                mask_pil = None
            
            # No image but a mask: create a blank image
            if image_pil is None and mask_pil is not None:
                # Convert mask to an RGB image
                mask_array = np.array(mask_pil)
                if len(mask_array.shape) == 2:
                    mask_array = np.stack([mask_array] * 3, axis=-1)
                image_pil = Image.fromarray(mask_array.astype(np.uint8))
                orig_size = image_pil.size
            
            # Compute actual stroke width and blur
            stroke_width = self.calculate_stroke_width(image_pil, unit, stroke_width)
            blur_radius = self.calculate_blur_radius(image_pil, unit, blur)
            smooth_radius = self.calculate_smooth_radius(smooth)
            
            # Image stroke - simple brute-force path for RGB
            if image_pil.mode == 'RGB':
                result_image = self.apply_simple_rgb_stroke(image_pil, stroke_width, stroke_color)
            else:
                result_image = self.process_image(image_pil, mode, stroke_width, stroke_color, blur_radius, smooth_radius, output_channel)
            
            # Mask stroke
            result_mask = self.process_mask(mask_pil, orig_size, mode, stroke_width, blur_radius, smooth_radius)
            
            # Mask-only input: convert the processed mask to an RGB image
            if img_tensor is None and mask_tensor is not None:
                # Convert mask to an RGB image
                mask_array = np.array(result_mask)
                if len(mask_array.shape) == 2:
                    mask_array = np.stack([mask_array] * 3, axis=-1)
                result_image = Image.fromarray(mask_array.astype(np.uint8))
            
            # Convert back to tensor format
            result_image_tensor = self.pil_to_tensor(result_image)
            result_images.append(result_image_tensor)
            
            if result_mask is not None:
                result_mask_np = np.array(result_mask).astype(np.float32) / 255.0
                result_masks.append(torch.tensor(result_mask_np))
            else:
                # No mask: create an all-black mask
                result_masks.append(torch.zeros((orig_size[1], orig_size[0]), dtype=torch.float32))
        
        # Merge batch results
        result_image_batch = torch.cat(result_images, dim=0)
        result_mask_batch = torch.stack(result_masks, dim=0).unsqueeze(1)  # add channel dim
        
        return (result_image_batch, result_mask_batch)

    def apply_simple_rgb_stroke(self, image, stroke_width, stroke_color):
        """Simple brute-force RGB image stroke"""
        if stroke_width <= 0:
            return image.copy()
        
        # Create the stroke layer
        stroke_layer = Image.new('RGB', image.size, stroke_color[:3])
        
        # Compute the hollowed-out region
        left = stroke_width
        top = stroke_width
        right = image.width - stroke_width
        bottom = image.height - stroke_width
        
        # Ensure the hollow region is valid
        if left < right and top < bottom:
            # Hollow out the middle
            cropped_image = image.crop((left, top, right, bottom))
            stroke_layer.paste(cropped_image, (left, top))
        
        return stroke_layer

    def tensor_to_pil(self, tensor):
        # Convert ComfyUI tensor to PIL image
        # tensor shape: (H, W, C)
        if tensor is None:
            return None
            
        tensor = tensor.clone().detach().cpu()
        tensor = tensor * 255
        tensor = tensor.numpy().astype(np.uint8)
        return Image.fromarray(tensor)

    def pil_to_tensor(self, pil_image):
        # Convert PIL image to ComfyUI tensor
        # return shape: (1, H, W, C)
        img = np.array(pil_image).astype(np.float32) / 255.0
        return torch.from_numpy(img)[None,]

    def hex_to_rgb(self, hex_color):
        # Convert hex color to RGB tuple
        hex_color = hex_color.lstrip('#')
        if len(hex_color) == 6:
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            return (r, g, b)
        elif len(hex_color) == 8:
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            a = int(hex_color[6:8], 16)
            return (r, g, b, a)
        else:
            return (255, 255, 255)  # default white

    def calculate_stroke_width(self, image, unit, width):
        # Compute actual stroke width
        if unit == "px":
            return width
        
        # percent calculation
        if image is None:
            return width
            
        if image.mode == 'RGBA':
            # Smallest side of the non-transparent area
            alpha = np.array(image.split()[-1])
            non_transparent = np.where(alpha > 0)
            if non_transparent[0].size == 0:
                return 0
            min_x, max_x = np.min(non_transparent[1]), np.max(non_transparent[1])
            min_y, max_y = np.min(non_transparent[0]), np.max(non_transparent[0])
            width_px = max_x - min_x
            height_px = max_y - min_y
            min_side = min(width_px, height_px)
        else:
            # RGB uses the full image size
            min_side = min(image.width, image.height)
        
        return int(min_side * width / 100)

    def calculate_blur_radius(self, image, unit, blur):
        # Compute actual blur radius
        if unit == "px":
            return blur
        
        # percent calculation
        if image is None:
            return blur
            
        min_side = min(image.width, image.height)
        return int(min_side * blur / 100)
    
    def calculate_smooth_radius(self, smooth):
        # Smooth radius (fixed px)
        return smooth

    def process_image(self, image, mode, stroke_width, stroke_color, blur_radius, smooth_radius, output_channel):
        # Process image stroke
        if image.mode == 'RGB':
            # RGB uses the brute-force path
            result = self.apply_simple_rgb_stroke(image, stroke_width, stroke_color)
        else:
            # RGBA handled per mode
            if mode == "outside":
                result = self.apply_external_stroke(image, stroke_width, stroke_color, blur_radius, smooth_radius)
            elif mode == "center":
                result = self.apply_center_stroke(image, stroke_width, stroke_color, blur_radius, smooth_radius)
            else:  # inside
                result = self.apply_internal_stroke(image, stroke_width, stroke_color, blur_radius, smooth_radius)
        
        # Handle output channel
        if output_channel == "RGB":
            if result.mode == 'RGBA':
                # Composite over white background
                background = Image.new('RGB', result.size, (255, 255, 255))
                background.paste(result, mask=result.split()[3])
                result = background
            else:
                result = result.convert("RGB")
        elif output_channel == "RGBA":
            if result.mode != "RGBA":
                result = result.convert("RGBA")
        # "follow input" - keep as-is
        
        return result
    
    def apply_stroke_to_rgb(self, image, stroke_width, stroke_color, blur_radius, smooth_radius):
        """Stroke for RGB images (all modes stroke inside)"""
        if stroke_width <= 0 and blur_radius <= 0 and smooth_radius <= 0:
            return image.copy()
        
        # Create a temp RGBA image
        rgba_image = image.convert('RGBA')
        alpha = Image.new('L', image.size, 255)
        rgba_image.putalpha(alpha)
        
        # Create a fully opaque alpha channel
        alpha_np = np.full((image.height, image.width), 255, dtype=np.uint8)
        
        # Create stroke mask (inside stroke)
        stroke_mask = self.create_stroke_mask(alpha_np, stroke_width, "internal", smooth_radius)
        
        # Create stroke image
        stroke_image = Image.new('RGBA', image.size, (0, 0, 0, 0))
        stroke_draw = ImageDraw.Draw(stroke_image)
        stroke_draw.bitmap((0, 0), Image.fromarray(stroke_mask), fill=stroke_color + (255,))
        
        # Apply blur
        if blur_radius > 0:
            stroke_image = stroke_image.filter(ImageFilter.GaussianBlur(blur_radius))
        
        # Composite (stroke on top)
        result = Image.alpha_composite(rgba_image, stroke_image)
        
        return result.convert('RGB')

    def apply_external_stroke(self, image, stroke_width, stroke_color, blur_radius, smooth_radius):
        # Outside stroke
        if stroke_width <= 0 and blur_radius <= 0 and smooth_radius <= 0:
            return image.copy()
        
        # Extract alpha channel
        if image.mode != 'RGBA':
            image = image.convert('RGBA')
        
        alpha = image.split()[-1]
        alpha_np = np.array(alpha)
        
        # Create stroke mask
        stroke_mask = self.create_stroke_mask(alpha_np, stroke_width, "external", smooth_radius)
        
        # Create stroke image
        stroke_image = Image.new('RGBA', image.size, (0, 0, 0, 0))
        stroke_draw = ImageDraw.Draw(stroke_image)
        stroke_draw.bitmap((0, 0), Image.fromarray(stroke_mask), fill=stroke_color + (255,))
        
        # Apply blur
        if blur_radius > 0:
            stroke_image = stroke_image.filter(ImageFilter.GaussianBlur(blur_radius))
        
        # Composite (stroke below)
        result = Image.alpha_composite(stroke_image, image)
        return result

    def apply_center_stroke(self, image, stroke_width, stroke_color, blur_radius, smooth_radius):
        # Center stroke
        if stroke_width <= 0 and blur_radius <= 0 and smooth_radius <= 0:
            return image.copy()
        
        # Extract alpha channel
        if image.mode != 'RGBA':
            image = image.convert('RGBA')
        
        alpha = image.split()[-1]
        alpha_np = np.array(alpha)
        
        # Create stroke mask
        stroke_mask = self.create_stroke_mask(alpha_np, stroke_width, "center", smooth_radius)
        
        # Create stroke image
        stroke_image = Image.new('RGBA', image.size, (0, 0, 0, 0))
        stroke_draw = ImageDraw.Draw(stroke_image)
        stroke_draw.bitmap((0, 0), Image.fromarray(stroke_mask), fill=stroke_color + (255,))
        
        # Apply blur
        if blur_radius > 0:
            stroke_image = stroke_image.filter(ImageFilter.GaussianBlur(blur_radius))
        
        # Composite (stroke on top)
        result = Image.alpha_composite(image, stroke_image)
        return result

    def apply_internal_stroke(self, image, stroke_width, stroke_color, blur_radius, smooth_radius):
        # Inside stroke
        if stroke_width <= 0 and blur_radius <= 0 and smooth_radius <= 0:
            return image.copy()
        
        # Extract alpha channel
        if image.mode == 'RGB':
            # RGB images take the brute-force path
            return self.apply_simple_rgb_stroke(image, stroke_width, stroke_color)
        else:
            rgba_image = image.copy()
            alpha = rgba_image.split()[-1]
        
        alpha_np = np.array(alpha)
        
        # Create stroke mask
        stroke_mask = self.create_stroke_mask(alpha_np, stroke_width, "internal", smooth_radius)
        
        # Create stroke image
        stroke_image = Image.new('RGBA', image.size, (0, 0, 0, 0))
        stroke_draw = ImageDraw.Draw(stroke_image)
        stroke_draw.bitmap((0, 0), Image.fromarray(stroke_mask), fill=stroke_color + (255,))
        
        # Apply blur
        if blur_radius > 0:
            stroke_image = stroke_image.filter(ImageFilter.GaussianBlur(blur_radius))
        
        # Composite (stroke on top)
        result = Image.alpha_composite(rgba_image, stroke_image)
        
        # RGB input: convert back to RGB
        if image.mode == 'RGB':
            result = result.convert('RGB')
        
        return result

    def create_stroke_mask(self, alpha_np, stroke_width, stroke_type, smooth_radius=0):
        """Create the stroke mask, then apply smoothing"""
        if stroke_width <= 0:
            return np.zeros_like(alpha_np)
        
        # Binarize alpha
        binary_mask = (alpha_np > 0).astype(np.uint8) * 255
        
        # Handle per stroke type
        if stroke_type == "external":
            # Outside stroke: dilate, subtract original mask
            dilated = self.dilate_mask(binary_mask, stroke_width)
            stroke_mask = dilated - binary_mask
        elif stroke_type == "internal":
            # Inside stroke: original mask minus erosion
            eroded = self.erode_mask(binary_mask, stroke_width)
            stroke_mask = binary_mask - eroded
        else:  # center
            # Center stroke: half dilation minus half erosion
            half_width = max(1, stroke_width // 2)
            dilated = self.dilate_mask(binary_mask, half_width)
            eroded = self.erode_mask(binary_mask, half_width)
            stroke_mask = dilated - eroded
        
        # Apply smoothing (after stroke mask is built)
        if smooth_radius > 0:
            # Smooth only the stroke region
            stroke_mask = cv2.GaussianBlur(stroke_mask, (0, 0), smooth_radius)
            # Re-binarize, preserving the stroke
            _, stroke_mask = cv2.threshold(stroke_mask, 10, 255, cv2.THRESH_BINARY)
        
        return np.clip(stroke_mask, 0, 255).astype(np.uint8)

    def dilate_mask(self, mask, iterations):
        # Dilation
        if iterations <= 0:
            return mask.copy()
        
        kernel = np.ones((3, 3), np.uint8)
        return cv2.dilate(mask, kernel, iterations=iterations)

    def erode_mask(self, mask, iterations):
        # Erosion
        if iterations <= 0:
            return mask.copy()
        
        kernel = np.ones((3, 3), np.uint8)
        return cv2.erode(mask, kernel, iterations=iterations)

    def process_mask(self, mask_pil, orig_size, mode, stroke_width, blur_radius, smooth_radius):
        # Mask stroke
        if mask_pil is None:
            return None
        
        # Ensure the mask is binary
        mask_np = np.array(mask_pil)
        if mask_np.ndim == 3:
            mask_np = mask_np[:, :, 0]
        
        # Create stroke mask
        if stroke_width <= 0:
            stroke_mask = np.zeros_like(mask_np)
        else:
            binary_mask = (mask_np > 127).astype(np.uint8) * 255
            
            if mode == "outside":
                dilated = self.dilate_mask(binary_mask, stroke_width)
                stroke_mask = dilated - binary_mask
            elif mode == "inside":
                eroded = self.erode_mask(binary_mask, stroke_width)
                stroke_mask = binary_mask - eroded
            else:  # center
                half_width = max(1, stroke_width // 2)
                dilated = self.dilate_mask(binary_mask, half_width)
                eroded = self.erode_mask(binary_mask, half_width)
                stroke_mask = dilated - eroded
        
        # Apply smoothing (after stroke mask is built)
        if smooth_radius > 0:
            stroke_mask = cv2.GaussianBlur(stroke_mask, (0, 0), smooth_radius)
            # Re-binarize, preserving the stroke
            _, stroke_mask = cv2.threshold(stroke_mask, 10, 255, cv2.THRESH_BINARY)
        
        # Apply blur
        if blur_radius > 0:
            stroke_mask = cv2.GaussianBlur(stroke_mask, (0, 0), blur_radius)
        
        return Image.fromarray(stroke_mask.astype(np.uint8))

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海-图像与遮罩描边": GoohaiImageMaskStroke
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-图像与遮罩描边": "Goohai - Image & Mask Stroke"
}