import numpy as np
import torch
import cv2
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageFont
import math
import os
import glob

def cm_to_pixels(cm, dpi=350):
    return int(cm * dpi / 2.54)

def create_rounded_rectangle_mask(width, height, radius):
    mask = Image.new('L', (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([(0, 0), (width, height)], radius, fill=255)
    return mask

def create_rounded_rectangle_shadow(width, height, radius, shadow_offset=5, shadow_blur=5, shadow_opacity=128):
    shadow = Image.new('RGBA', (width + shadow_offset*2, height + shadow_offset*2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(shadow)
    
    draw.rounded_rectangle(
        [(shadow_offset, shadow_offset), (shadow_offset + width, shadow_offset + height)],
        radius, fill=(0, 0, 0, shadow_opacity)
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
    return shadow

def adjust_orientation(image_tensor, mask_tensor):
    _, height, width, _ = image_tensor.shape
    _, h_mask, w_mask = mask_tensor.shape
    
    assert height == h_mask and width == w_mask
    
    if height > width:
        rotated_image = torch.rot90(image_tensor.squeeze(0), k=1, dims=[0, 1]).unsqueeze(0)
        rotated_mask = torch.rot90(mask_tensor.squeeze(0), k=1, dims=[0, 1]).unsqueeze(0)
        return rotated_image, rotated_mask
    else:
        return image_tensor, mask_tensor

def perspective_transform(image, mask, target_width, target_height):
    img_np = image.numpy().squeeze(0) * 255.0
    img_np = img_np.astype(np.uint8)
    
    mask_np = mask.numpy().squeeze(0) * 255.0
    mask_np = mask_np.astype(np.uint8)
    
    contours, _ = cv2.findContours(mask_np, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    
    max_contour = max(contours, key=cv2.contourArea)
    
    epsilon = 0.02 * cv2.arcLength(max_contour, True)
    approx = cv2.approxPolyDP(max_contour, epsilon, True)
    
    if len(approx) < 4:
        rect = cv2.minAreaRect(max_contour)
        box = cv2.boxPoints(rect)
        approx = np.array(box, dtype=np.float32)
    else:
        approx = approx.reshape(-1, 2)[:4]
    
    center = np.mean(approx, axis=0)
    angles = np.arctan2(approx[:,1] - center[1], approx[:,0] - center[0])
    sorted_indices = np.argsort(angles)
    src_points = approx[sorted_indices]
    
    dst_points = np.array([
        [0, 0],
        [target_width-1, 0],
        [target_width-1, target_height-1],
        [0, target_height-1]
    ], dtype=np.float32)
    
    M = cv2.getPerspectiveTransform(src_points.astype(np.float32), dst_points)
    warped = cv2.warpPerspective(img_np, M, (target_width, target_height))
    
    warped_rgba = cv2.cvtColor(warped, cv2.COLOR_RGB2RGBA)
    radius = int(min(target_width, target_height) * 0.07)
    mask_pil = create_rounded_rectangle_mask(target_width, target_height, radius)
    mask_np = np.array(mask_pil)
    warped_rgba[:, :, 3] = mask_np
    
    return warped_rgba

def apply_auto_contrast(image_pil, intensity):
    """Apply Auto Contrast Adjustment"""
    if intensity == 0:
        return image_pil
    
    # Calculate the adjustment factor (0-1)
    factor = intensity / 100.0
    
    # Auto contrast
    auto_img = ImageOps.autocontrast(image_pil)
    
    # Blend original and adjusted images based on intensity
    return Image.blend(image_pil, auto_img, factor)

def apply_auto_tone(image_pil, intensity):
    """Apply Auto Tone Adjustment (White Balance)"""
    if intensity == 0:
        return image_pil
    
    # Calculate the adjustment factor (0-1)
    factor = intensity / 100.0
    
    # Convert to RGB array
    img_arr = np.array(image_pil).astype(np.float32)
    
    # Gray world algorithm white balance
    avg_b = np.mean(img_arr[:, :, 0])
    avg_g = np.mean(img_arr[:, :, 1])
    avg_r = np.mean(img_arr[:, :, 2])
    avg_gray = (avg_b + avg_g + avg_r) / 3.0
    
    # Calculate the gain and limit the range (0.7-1.3)
    gain_b = np.clip(avg_gray / (avg_b + 1e-6), 0.7, 1.3)
    gain_g = np.clip(avg_gray / (avg_g + 1e-6), 0.7, 1.3)
    gain_r = np.clip(avg_gray / (avg_r + 1e-6), 0.7, 1.3)
    
    # Apply white balance
    img_arr[:, :, 0] = np.clip(img_arr[:, :, 0] * gain_b, 0, 255)
    img_arr[:, :, 1] = np.clip(img_arr[:, :, 1] * gain_g, 0, 255)
    img_arr[:, :, 2] = np.clip(img_arr[:, :, 2] * gain_r, 0, 255)
    
    # Create the adjusted image
    adjusted_img = Image.fromarray(img_arr.astype(np.uint8))
    
    # Blend original and adjusted images based on intensity
    return Image.blend(image_pil, adjusted_img, factor)

def preprocess_image(image_tensor, contrast_intensity, tone_intensity):
    """Preprocess Image: Apply Auto Contrast and Tone Adjustment"""
    # Convert Tensor to PIL image
    img_np = (image_tensor.squeeze(0).numpy() * 255).astype(np.uint8)
    image_pil = Image.fromarray(img_np)
    
    # Apply automatic contrast adjustment
    if contrast_intensity > 0:
        image_pil = apply_auto_contrast(image_pil, contrast_intensity)
    
    # Apply automatic tone adjustment
    if tone_intensity > 0:
        image_pil = apply_auto_tone(image_pil, tone_intensity)
    
    # Convert back to Tensor
    img_np = np.array(image_pil).astype(np.float32) / 255.0
    return torch.from_numpy(img_np).unsqueeze(0)

def apply_watermark(canvas, text, font_path, font_size, color, opacity, spacing, angle):
    """Add watermark across entire canvas"""
    if not text or font_size <= 0 or opacity <= 0:
        return canvas
    
    # Attempt to load font
    try:
        if font_path == "default_font":
            font = ImageFont.load_default()
        else:
            # Get parent directory of the current script's directory
            script_dir = os.path.dirname(os.path.abspath(__file__))
            parent_dir = os.path.dirname(script_dir)
            font_path = os.path.join(parent_dir, "fonts", font_path)

            font = ImageFont.truetype(font_path, font_size)
    except Exception as e:
        print(f"Failed to load font: {e}, using default font")
        font = ImageFont.load_default()
    
    # Create watermark layer
    watermark = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(watermark)
    
    # Use textbbox instead of deprecated textsize method
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    
    # Calculate the watermark unit size (including spacing)
    unit_width = text_width + spacing
    unit_height = text_height + spacing
    
    # Create watermark unit
    unit = Image.new('RGBA', (unit_width, unit_height), (0, 0, 0, 0))
    unit_draw = ImageDraw.Draw(unit)
    
    # Draw watermark text
    unit_draw.text((0, 0), text, font=font, fill=color + (int(opacity * 2.55),))
    
    # Rotate watermark unit
    unit = unit.rotate(angle, expand=True, resample=Image.BICUBIC)
    
    # Get rotated cell dimensions
    unit_width, unit_height = unit.size
    
    # Calculate the number of watermark units needed
    cols = int(canvas.width / unit_width) + 2
    rows = int(canvas.height / unit_height) + 2
    
    # Create tiled watermark
    tile_width = cols * unit_width
    tile_height = rows * unit_height
    tile = Image.new('RGBA', (tile_width, tile_height), (0, 0, 0, 0))
    
    # Tiled watermark unit
    for y in range(rows):
        for x in range(cols):
            tile.paste(unit, (x * unit_width, y * unit_height), unit)
    
    # Crop to canvas size
    tile = tile.crop((0, 0, canvas.width, canvas.height))
    
    # Merge watermark and original image
    canvas_rgba = canvas.convert('RGBA')
    result = Image.alpha_composite(canvas_rgba, tile)
    return result.convert('RGB')

def get_font_list():
    """Get font list from fonts dir"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(script_dir)
    fonts_dir = os.path.join(parent_dir, "fonts")
    
    if not os.path.exists(fonts_dir):
        return ["default_font"]
    
    font_files = []
    for ext in ["*.ttf", "*.otf", "*.ttc", "*.TTF", "*.OTF", "*.TTC"]:
        font_files.extend(glob.glob(os.path.join(fonts_dir, ext)))
    
    # Get only the filename
    font_names = [os.path.basename(f) for f in font_files]
    font_names.insert(0, "default_font")
    return font_names

def hex_to_rgb(hex_color):
    """Convert hex color code to RGB tuple"""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 6:
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return (r, g, b, 255)  # Return RGBA tuple, alpha fixed at 255
    elif len(hex_color) == 3:
        r = int(hex_color[0]*2, 16)
        g = int(hex_color[1]*2, 16)
        b = int(hex_color[2]*2, 16)
        return (r, g, b, 255)
    else:
        # Return white if format error
        return (255, 255, 255, 255)

class IDCardCorrectionAndComposition:
    @classmethod
    def INPUT_TYPES(cls):
        # Get available font list
        font_list = get_font_list()
        
        return {
            "required": {
                "front_image": ("IMAGE",),
                "front_mask": ("MASK",),
                "canvas_width_cm": ("FLOAT", {"default": 21.0, "min": 1.0, "max": 100.0, "step": 0.1}),
                "canvas_height_cm": ("FLOAT", {"default": 29.7, "min": 1.0, "max": 100.0, "step": 0.1}),
                "image_spacing_cm": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 50.0, "step": 0.1}),
                "shadow_size": ("INT", {"default": 5, "min": 0, "max": 20, "step": 1}),
                "shadow_blur": ("INT", {"default": 5, "min": 0, "max": 20, "step": 1}),
                "shadow_opacity": ("INT", {"default": 128, "min": 0, "max": 255, "step": 10}),
                "auto_contrast_intensity": ("INT", {"default": 0, "min": 0, "max": 200, "step": 1}),
                "auto_tone_intensity": ("INT", {"default": 0, "min": 0, "max": 200, "step": 1}),
                "black_and_white": ("BOOLEAN", {"default": False}),
                "watermark_toggle": ("BOOLEAN", {"default": False}),
                "watermark_text": ("STRING", {"default": "Confidential file", "multiline": True}),
                "watermark_font": (font_list, {"default": font_list[0]}),
                "watermark_size": ("INT", {"default": 48, "min": 0, "max": 1000, "step": 1}),
                "watermark_color": ("GHCOLOR", {"default": "#808080"}),
                "watermark_opacity": ("INT", {"default": 50, "min": 0, "max": 100, "step": 1}),
                "watermark_spacing": ("INT", {"default": 150, "min": 10, "max": 1000, "step": 10}),
                "watermark_angle": ("INT", {"default": 45, "min": -90, "max": 90, "step": 1}),
                "background_color": ("GHCOLOR", {"default": "#FFFFFF"}),
            },
            "optional": {
                "back_image": ("IMAGE",),
                "back_mask": ("MASK",),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/ID Photo"

    def process(self, front_image, front_mask, 
                back_image=None, back_mask=None,
                auto_contrast_intensity=0, auto_tone_intensity=0,
                canvas_width_cm=21.0, canvas_height_cm=29.7, bg_color="#FFFFFF", image_spacing_cm=1.0,
                shadow_size=5, shadow_blur=5, shadow_opacity=128, black_white=False,
                watermark_switch=False, watermark_text="Confidential file", watermark_font="default_font", watermark_size=48, 
                watermark_color="#808080", watermark_opacity=50, watermark_spacing=150, watermark_angle=45):
        
        dpi = 450
        id_width_cm = 8.56
        id_height_cm = 5.4
        
        # Calculate pixel dimensions
        id_width_px = cm_to_pixels(id_width_cm, dpi)
        id_height_px = cm_to_pixels(id_height_cm, dpi)
        canvas_width_px = cm_to_pixels(canvas_width_cm, dpi)
        canvas_height_px = cm_to_pixels(canvas_height_cm, dpi)
        spacing_px = cm_to_pixels(image_spacing_cm, dpi)
        
        # Convert background color from hex to RGBA tuple
        bg_color = hex_to_rgb(bg_color)
        
        # Apply automatic contrast and tone adjustment
        if auto_contrast_intensity > 0 or auto_tone_intensity > 0:
            front_image = preprocess_image(front_image, auto_contrast_intensity, auto_tone_intensity)
            if back_image is not None:
                back_image = preprocess_image(back_image, auto_contrast_intensity, auto_tone_intensity)
        
        # Portrait/landscape detection and rotation
        front_image, front_mask = adjust_orientation(front_image, front_mask)
        if back_image is not None and back_mask is not None:
            back_image, back_mask = adjust_orientation(back_image, back_mask)
        
        # Process front ID card
        front_corrected = perspective_transform(front_image, front_mask, id_width_px, id_height_px)
        if front_corrected is None:
            raise ValueError("Failed to process front ID card image")
        
        # Process back ID card (if exists)
        if back_image is not None and back_mask is not None:
            back_corrected = perspective_transform(back_image, back_mask, id_width_px, id_height_px)
            if back_corrected is None:
                raise ValueError("Failed to process back ID card image")
        
        # Create a canvas with custom background color
        canvas = Image.new('RGBA', (canvas_width_px, canvas_height_px), bg_color)
        
        # Calculate corner radius (for shadow)
        radius = int(min(id_width_px, id_height_px) * 0.07)
        
        # Calculate the horizontally and vertically centered position
        x_center = (canvas_width_px - id_width_px) // 2
        
        # Calculate the total height and starting position
        if back_image is not None and back_mask is not None:
            # Double-sided mode: calculate total height of two images (including spacing)
            total_height = 2 * id_height_px + spacing_px
            start_y = (canvas_height_px - total_height) // 2
            
            # Front position
            front_y = start_y
            # Back position
            back_y = start_y + id_height_px + spacing_px
        else:
            # Single-sided mode: center placement
            start_y = (canvas_height_px - id_height_px) // 2
            front_y = start_y
            back_y = None
        
        # Create a shadow
        front_shadow = create_rounded_rectangle_shadow(
            id_width_px, id_height_px, radius, 
            shadow_offset=shadow_size, 
            shadow_blur=shadow_blur, 
            shadow_opacity=shadow_opacity)
        
        # Paste front side
        canvas.paste(front_shadow, (x_center + shadow_size, front_y + shadow_size), front_shadow)
        front_img = Image.fromarray(front_corrected)
        canvas.paste(front_img, (x_center, front_y), front_img)
        
        # Paste back side (if exists)
        if back_image is not None and back_mask is not None:
            back_shadow = create_rounded_rectangle_shadow(
                id_width_px, id_height_px, radius, 
                shadow_offset=shadow_size, 
                shadow_blur=shadow_blur, 
                shadow_opacity=shadow_opacity)
            
            canvas.paste(back_shadow, (x_center + shadow_size, back_y + shadow_size), back_shadow)
            back_img = Image.fromarray(back_corrected)
            canvas.paste(back_img, (x_center, back_y), back_img)
        
        # Convert to RGB (remove alpha channel)
        canvas = canvas.convert('RGB')
        
        # If black/white switch on, convert to grayscale image
        if black_white:
            canvas = canvas.convert('L').convert('RGB')
        
        # Added watermark functionality
        if watermark_switch and watermark_text and watermark_size > 0 and watermark_opacity > 0:
            # Convert colors from hexadecimal to RGB tuples
            color_hex = watermark_color.lstrip('#')
            if len(color_hex) == 6:
                color_rgb = tuple(int(color_hex[i:i+2], 16) for i in (0, 2, 4))
            else:
                # Default neutral gray
                color_rgb = (128, 128, 128)
            
            # Apply watermark
            canvas = apply_watermark(
                canvas, 
                text=watermark_text,
                font_path=watermark_font,
                font_size=watermark_size,
                color=color_rgb,
                opacity=watermark_opacity,
                spacing=watermark_spacing,
                angle=watermark_angle
            )
        
        # Convert to Tensor
        result = torch.from_numpy(np.array(canvas).astype(np.float32) / 255.0).unsqueeze(0)
        return (result,)

# Node name mapping
NODE_CLASS_MAPPINGS = {
    "IDCardCorrectionAndComposition": IDCardCorrectionAndComposition
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "IDCardCorrectionAndComposition": "Goohai - ID Card Auto-Upright and Layout"
}
