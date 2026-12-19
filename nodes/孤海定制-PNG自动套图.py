import numpy as np
import torch
from PIL import Image, ImageDraw
import cv2

class GuHaiPNGAutoMask:
    def __init__(self):
        pass
    
    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "template_image": ("IMAGE",),
                "portrait_image": ("IMAGE",),
            },
        }
    
    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "process_images"
    CATEGORY = "💧 Goohai Toolbox/Image"
    TITLE = "Goohai Custom - PNG Auto Layout"
    
    def process_images(self, template_image, portrait_image):
        # Expand pixel count
        EXPANSION_PIXELS = 2
        # Minimum transparent area pixel area threshold
        MIN_AREA_THRESHOLD = 50
        
        # Convert input tensor to PIL image
        # Convert template image (RGBA)
        template_np = (template_image[0].cpu().numpy() * 255).astype(np.uint8)
        template_pil = Image.fromarray(template_np, mode='RGBA')
        
        # Convert portrait image (RGB to RGBA)
        portrait_np = (portrait_image[0].cpu().numpy() * 255).astype(np.uint8)
        if portrait_np.shape[-1] == 3:
            portrait_pil = Image.fromarray(portrait_np, mode='RGB').convert('RGBA')
        else:
            portrait_pil = Image.fromarray(portrait_np, mode='RGBA')
        
        # Extract alpha channel of template image
        alpha = template_pil.split()[-1]
        alpha_np = np.array(alpha)
        
        # Find internal transparent areas (closed transparent regions)
        # Convert alpha channel to binary image (0 for transparent, 255 for opaque)
        _, binary = cv2.threshold(alpha_np, 1, 255, cv2.THRESH_BINARY)
        
        # Invert binary image to find transparent areas
        binary_inv = cv2.bitwise_not(binary)
        
        # Find contours, use RETR_CCOMP to get all contours (including internal ones)
        contours, hierarchy = cv2.findContours(binary_inv, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter internal contours (sub-contours) and filter small area regions
        inner_contours = []
        if hierarchy is not None:
            for i, contour in enumerate(contours):
                # Sub-contour parentIdx >= 0 (internal contour)
                if hierarchy[0][i][3] >= 0:
                    # Calculate the contour area (number of pixels), filtering areas smaller than the threshold
                    area = cv2.contourArea(contour)
                    if area >= MIN_AREA_THRESHOLD:
                        # Check if contour is closed (OpenCV's findContours returns closed contours by default, here for secondary confirmation)
                        if len(contour) >= 3:  # At least 3 points to form a closed region
                            inner_contours.append(contour)
        
        # If no qualifying internal contour found, try filtering large area regions from all contours
        if not inner_contours and contours:
            # Calculate the area of all contours and filter small areas
            valid_contours = [
                c for c in contours 
                if cv2.contourArea(c) >= MIN_AREA_THRESHOLD and len(c) >= 3
            ]
            if valid_contours:
                # Sort by area and take the largest
                valid_contours.sort(reverse=True, key=lambda x: cv2.contourArea(x))
                inner_contours = [valid_contours[0]]
        
        if not inner_contours:
            raise ValueError("No qualifying internal transparent area found (closed, continuous, and area ≥ 50 pixels)")
        
        # Take the largest internal contour
        contour_areas = [cv2.contourArea(c) for c in inner_contours]
        max_contour = inner_contours[np.argmax(contour_areas)]
        
        # Calculate the bounding box of contours to determine the range of transparent areas
        x, y, w, h = cv2.boundingRect(max_contour)
        
        # Calculate center point of internal transparent region
        center_x = x + w // 2
        center_y = y + h // 2
        
        # Process portrait: resize and center
        portrait_w, portrait_h = portrait_pil.size
        
        # Calculate the target size considering expanded pixels (2 pixels larger than the transparent area)
        target_w = w + 2 * EXPANSION_PIXELS
        target_h = h + 2 * EXPANSION_PIXELS
        
        # Scaling logic: calculated based on the expanded target size to ensure the portrait is large enough
        # Calculate portrait aspect ratio
        portrait_ratio = portrait_w / portrait_h
        # Calculate the aspect ratio of the expanded target area
        target_ratio = target_w / target_h
        
        # Determine scaling ratio: let the shortest side just exceed the transparent area, considering expansion pixels
        if portrait_ratio > target_ratio:
            # Portrait wider, scale by height
            scale = target_h / portrait_h
        else:
            # Portrait taller or same aspect ratio, scale by width
            scale = target_w / portrait_w
        
        # Calculate new size
        new_w = int(portrait_w * scale)
        new_h = int(portrait_h * scale)
        
        # Scale portrait image, using high-quality scaling algorithm
        resized_portrait = portrait_pil.resize((new_w, new_h), Image.Resampling.LANCZOS)
        
        # Calculate the placement position (center-aligned)
        paste_x = center_x - new_w // 2
        paste_y = center_y - new_h // 2
        
        # Create a transparent image same size as template as intermediate layer
        temp_image = Image.new('RGBA', template_pil.size, (0, 0, 0, 0))
        
        # Paste scaled portrait to middle layer
        temp_image.paste(resized_portrait, (paste_x, paste_y))
        
        # Create mask for internal transparent area, expand by 2 pixels
        mask = Image.new('L', template_pil.size, 0)
        draw = ImageDraw.Draw(mask)
        
        # Convert contours to format suitable for PIL
        contour_points = [(point[0][0], point[0][1]) for point in max_contour]
        
        # Convert contours to format suitable for OpenCV processing
        contour_np = np.array(contour_points, dtype=np.int32).reshape((-1, 1, 2))
        
        # Create original mask
        mask_np = np.zeros(alpha_np.shape, dtype=np.uint8)
        cv2.fillPoly(mask_np, [contour_np], 255)
        
        # Expand mask boundary by 2 pixels
        kernel = np.ones((2*EXPANSION_PIXELS + 1, 2*EXPANSION_PIXELS + 1), np.uint8)
        expanded_mask_np = cv2.dilate(mask_np, kernel, iterations=1)
        
        # Convert back to PIL image
        expanded_mask = Image.fromarray(expanded_mask_np)
        
        # Restrict portrait within expanded mask area
        temp_image.putalpha(expanded_mask)
        
        # Adjust layer order, placing portrait below the template
        # Create new image with transparent background
        result = Image.new('RGBA', template_pil.size, (0, 0, 0, 0))
        # Paste portrait first
        result.paste(temp_image, (0, 0))
        # Then paste template (template will cover portrait, only transparent areas show the portrait below)
        result.paste(template_pil, (0, 0), mask=template_pil.split()[-1])
        
        # Back to tensor format
        result_np = np.array(result).astype(np.float32) / 255.0
        result_tensor = torch.from_numpy(result_np).unsqueeze(0)
        
        return (result_tensor,)

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "GuHaiPNGAutoMask": GuHaiPNGAutoMask
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuHaiPNGAutoMask": "Goohai Custom - PNG Auto Layout"
}
