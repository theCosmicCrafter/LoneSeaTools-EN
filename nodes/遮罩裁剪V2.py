import torch
import numpy as np
from PIL import Image
import math
import nodes
import cv2
from collections import Counter

class guhai_mask_crop_v2:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "mask": ("MASK",),
                "mask_fill": ("BOOLEAN", {"default": False}),
                "expand_coefficient_up": ("FLOAT", {"default": 1.4, "min": 1.0, "max": 3.0, "step": 0.1}),
                "expand_coefficient_down": ("FLOAT", {"default": 1.4, "min": 1.0, "max": 3.0, "step": 0.1}),
                "expand_coefficient_left": ("FLOAT", {"default": 1.4, "min": 1.0, "max": 3.0, "step": 0.1}),
                "expand_coefficient_right": ("FLOAT", {"default": 1.4, "min": 1.0, "max": 3.0, "step": 0.1}),
                "output_size": (["orig_px", "original_pixel_1_1", "custom_w_h"], {"default": "orig_px"}),
                "custom_width": ("INT", {"default": 1024, "min": 0, "max": 8192}),
                "custom_height": ("INT", {"default": 1024, "min": 0, "max": 8192}),
                "round_up_by_multiple": ("INT", {"default": 8, "min": 0, "max": 256}),
            }
        }

    RETURN_TYPES = ("SEAM", "IMAGE", "MASK")
    RETURN_NAMES = ("seam", "crop_image", "crop_mask")
    FUNCTION = "crop_image"
    CATEGORY = "💧 Goohai Toolbox/Mask"

    def fill_mask_holes(self, mask_np):
        """Fill holes inside mask"""
        from scipy import ndimage

        # Binarized mask
        binary_mask = mask_np > 0.1

        # Use morphological operations to fill holes
        fill_mask = ndimage.binary_fill_holes(binary_mask)

        # Convert back to original range
        fill_mask = fill_mask.astype(np.float32)

        return fill_mask

    def calculate_multiple_rounding(self, value, multiplier):
        """Floor, used for custom width/height mode"""
        if multiplier <= 1:
            return value
        return math.floor(value / multiplier) * multiplier

    def calculate_multiple_rounding_up(self, value, multiplier):
        """Ceiling to ensure output size is not smaller than actual required size; excess filled with edge color."""
        if multiplier <= 1:
            return value
        return math.ceil(value / multiplier) * multiplier

    def get_color_mode(self, image, region, direction, sample_width=10):
        """Get mode color of specified region edges"""
        if image.mode != "RGB":
            image = image.convert("RGB")

        width, height_cm = image.size
        left, top, right, bottom = region

        # Define sampling area
        if direction == "left" and left < 0:
            # Sample the leftmost column of pixels
            sample_left = 0
            sample_right = min(sample_width, width)
            sample_top = max(0, top)
            sample_bottom = min(height_cm, bottom)
        elif direction == "right" and right > width:
            # Sample the rightmost column of pixels
            sample_right = width
            sample_left = max(0, width - sample_width)
            sample_top = max(0, top)
            sample_bottom = min(height_cm, bottom)
        elif direction == "top" and top < 0:
            # Sample the topmost row of pixels
            sample_top = 0
            sample_bottom = min(sample_width, height_cm)
            sample_left = max(0, left)
            sample_right = min(width, right)
        elif direction == "bottom" and bottom > height_cm:
            # Sample the bottommost row of pixels
            sample_bottom = height_cm
            sample_top = max(0, height_cm - sample_width)
            sample_left = max(0, left)
            sample_right = min(width, right)
        else:
            # No fill needed or direction invalid, return black
            return (0, 0, 0)

        # Extract pixels from the sampling area
        if sample_right > sample_left and sample_bottom > sample_top:
            sample_region = image.crop((sample_left, sample_top, sample_right, sample_bottom))
            pixel_data = list(sample_region.getdata())

            if pixel_data:
                # Quantize colors (group similar colors together)
                quantize_pixels = []
                for r, g, b in pixel_data:
                    # Quantize colors to 16 levels to reduce color variety
                    quantize_r = (r // 16) * 16
                    quantize_g = (g // 16) * 16
                    quantize_b = (b // 16) * 16
                    quantize_pixels.append((quantize_r, quantize_g, quantize_b))

                # Calculate mode color
                color_count = Counter(quantize_pixels)
                mode_color = color_count.most_common(1)[0][0]
                return mode_color

        return (0, 0, 0)

    def get_edge_pixel_padded_image(self, image, target_area, raw_width, original_height, is_mask=False):
        """Fill using mode color; each direction uses the edge mode color of that direction for filling."""
        left, top, right, bottom = target_area

        # Calculate the actual required size
        target_width = right - left
        target_height = bottom - top

        # Create target image
        if is_mask:
            # For masks, parts exceeding boundary are always filled with black
            target_img = Image.new("L", (target_width, target_height), 0)
        else:
            # For images, use original image mode
            target_img = Image.new(image.mode, (target_width, target_height))

            # Precompute mode colors in each direction
            left_mode = self.get_color_mode(image, (left, top, right, bottom), "left")
            right_mode = self.get_color_mode(image, (left, top, right, bottom), "right")
            top_mode_color = self.get_color_mode(image, (left, top, right, bottom), "top")
            bottom_mode_color = self.get_color_mode(image, (left, top, right, bottom), "bottom")

        # Calculate valid region within original image
        valid_left = max(0, left)
        valid_top = max(0, top)
        valid_right = min(raw_width, right)
        valid_bottom = min(original_height, bottom)

        # Calculate corresponding position in target image
        target_left_offset = valid_left - left
        target_top_offset = valid_top - top

        # If valid region exists, copy from original image
        if valid_right > valid_left and valid_bottom > valid_top:
            valid_region = image.crop((valid_left, valid_top, valid_right, valid_bottom))
            target_img.paste(valid_region, (target_left_offset, target_top_offset))

        # For images, use mode color to fill parts exceeding boundary
        if not is_mask:
            # Determine the direction to fill (each direction is judged independently, no longer limited to filling only one direction)
            need_pad_left = left < 0
            need_pad_right = right > raw_width
            need_pad_top = top < 0
            need_pad_bottom = bottom > original_height

            # Left padding
            if need_pad_left:
                fill_width = -left
                for x in range(fill_width):
                    for y in range(target_height):
                        target_img.putpixel((x, y), left_mode)

            # Right padding
            if need_pad_right:
                fill_width = right - raw_width
                start_x = target_width - fill_width
                for x in range(start_x, target_width):
                    for y in range(target_height):
                        target_img.putpixel((x, y), right_mode)

            # Top fill
            if need_pad_top:
                fill_height = -top
                for y in range(fill_height):
                    for x in range(target_width):
                        target_img.putpixel((x, y), top_mode_color)

            # Bottom fill
            if need_pad_bottom:
                fill_height = bottom - original_height
                start_y = target_height - fill_height
                for y in range(start_y, target_height):
                    for x in range(target_width):
                        target_img.putpixel((x, y), bottom_mode_color)

        return target_img

    def crop_image(self, image, mask, mask_fill, expand_coeff_up, expand_coeff_down, expand_coeff_left, expand_coeff_right,
                  output_size, custom_width, custom_height, multiplier_rounded):
        # Ensure input is a single image
        if image.shape[0] > 1:
            image = image[0:1]
        if mask.shape[0] > 1:
            mask = mask[0:1]

        # Convert tensor to numpy array
        image_np = image[0].cpu().numpy()
        mask_np = mask[0].cpu().numpy()

        original_height, raw_width = image_np.shape[:2]
        total_white_pixels = np.count_nonzero(mask_np == 1.0)
        # Replace before filling holes and cropping; the original mask saved in the seam must also be this full white mask.
        if total_white_pixels < 10:
            mask = torch.ones((1, original_height, raw_width), dtype=mask.dtype, device=mask.device)
            mask_np = mask[0].cpu().numpy()

        # Save filled mask to seam data
        filled_mask_np = mask_np.copy()

        # Process mask based on fill switch
        if mask_fill:
            filled_mask_np = self.fill_mask_holes(mask_np)

        # Find non-zero region boundary of mask (using filled mask)
        non_zero_area = np.where(filled_mask_np > 0.1)  # Use threshold to avoid noise
        min_y, max_y = np.min(non_zero_area[0]), np.max(non_zero_area[0])
        min_x, max_x = np.min(non_zero_area[1]), np.max(non_zero_area[1])
        # np.max returns the maximum index (0-based), actual size needs +1
        mask_w = max_x - min_x + 1
        mask_h = max_y - min_y + 1

        # Calculate the shortest side of the mask
        mask_shortest_side = min(mask_w, mask_h)

        # Calculate expansion amounts for four directions (multiply mask's shortest side pixel value by (expansion coefficient - 1))
        expand_amount_up = int(mask_shortest_side * (expand_coeff_up - 1.0))
        expand_amount_down = int(mask_shortest_side * (expand_coeff_down - 1.0))
        expand_amount_left = int(mask_shortest_side * (expand_coeff_left - 1.0))
        expand_amount_right = int(mask_shortest_side * (expand_coeff_right - 1.0))

        # Limit expansion amount not to exceed original image boundaries
        expand_amount_up = min(expand_amount_up, min_y)  # Upward expansion cannot exceed image top
        expand_amount_down = min(expand_amount_down, original_height - max_y - 1)  # Downward expansion cannot exceed image bottom
        expand_amount_left = min(expand_amount_left, min_x)  # Leftward expansion cannot exceed image left side
        expand_amount_right = min(expand_amount_right, raw_width - max_x - 1)  # Rightward expansion cannot exceed image right side

        # Calculate base crop region (mask_region + expansion amounts in all directions)
        base_top = min_y - expand_amount_up
        base_bottom = max_y + 1 + expand_amount_down
        base_left = min_x - expand_amount_left
        base_right = max_x + 1 + expand_amount_right

        # Determine final crop area based on output size option
        if output_size == "orig_px":
            # Original pixels: mask + expansion amount, then round to multiple
            crop_w = base_right - base_left
            crop_h = base_bottom - base_top

            if multiplier_rounded > 1:
                # Round up to ensure no pixels are cropped; excess filled by edge color
                crop_w = self.calculate_multiple_rounding_up(crop_w, multiplier_rounded)
                crop_h = self.calculate_multiple_rounding_up(crop_h, multiplier_rounded)

            # Keep center point unchanged, adjust_size
            center_x = (base_left + base_right) // 2
            center_y = (base_top + base_bottom) // 2

            final_left = center_x - crop_w // 2
            final_right = final_left + crop_w
            final_top = center_y - crop_h // 2
            final_bottom = final_top + crop_h

        elif output_size == "original_pixel_1_1":
            # Original pixel 1:1: take the minimum bounding square, then round to multiple
            base_width = base_right - base_left
            base_height = base_bottom - base_top
            target_size = max(base_width, base_height)

            if multiplier_rounded > 1:
                target_size = self.calculate_multiple_rounding_up(target_size, multiplier_rounded)

            # Keep center point unchanged, adjust_size
            center_x = (base_left + base_right) // 2
            center_y = (base_top + base_bottom) // 2

            final_left = center_x - target_size // 2
            final_right = final_left + target_size
            final_top = center_y - target_size // 2
            final_bottom = final_top + target_size

        else:  # Custom width and height
            # Calculate the width and height of the expanded mask rectangle
            base_width = base_right - base_left
            base_height = base_bottom - base_top

            # When one is 0 and the other is not, the non-zero value is the long side output size
            if (custom_width == 0 and custom_height != 0) or (custom_width != 0 and custom_height == 0):
                long_side_size = custom_width if custom_width != 0 else custom_height
                if base_width >= base_height:
                    # Width is the long edge
                    target_width = long_side_size
                    target_height = int(long_side_size * base_height / base_width)
                else:
                    # Height is the longer side
                    target_height = long_side_size
                    target_width = int(long_side_size * base_width / base_height)
                # Apply multiple rounding
                if multiplier_rounded > 1:
                    target_width = self.calculate_multiple_rounding(target_width, multiplier_rounded)
                    target_height = self.calculate_multiple_rounding(target_height, multiplier_rounded)
            else:
                # Original logic: first round user input to multiple
                target_width = custom_width
                target_height = custom_height
                if multiplier_rounded > 1:
                    target_width = self.calculate_multiple_rounding(target_width, multiplier_rounded)
                    target_height = self.calculate_multiple_rounding(target_height, multiplier_rounded)

            # Calculate the base aspect ratio and target aspect ratio
            base_aspect_ratio = base_width / base_height
            target_aspect_ratio = target_width / target_height

            # Determine expansion direction
            if base_aspect_ratio < target_aspect_ratio:
                # Needs expansion width
                expanded_width = int(base_height * target_aspect_ratio)
                expanded_height = base_height
            else:
                # Needs expansion height
                expanded_width = base_width
                expanded_height = int(base_width / target_aspect_ratio)

            # Keep center point unchanged, adjust_size
            center_x = (base_left + base_right) // 2
            center_y = (base_top + base_bottom) // 2

            final_left = center_x - expanded_width // 2
            final_right = final_left + expanded_width
            final_top = center_y - expanded_height // 2
            final_bottom = final_top + expanded_height

        # Convert to integer coordinates
        final_left = int(final_left)
        final_right = int(final_right)
        final_top = int(final_top)
        final_bottom = int(final_bottom)

        # Calculate the actual cropping size
        crop_w = final_right - final_left
        crop_h = final_bottom - final_top

        # Convert to PIL for processing
        pil_image = Image.fromarray((image_np * 255).astype(np.uint8))
        pil_mask = Image.fromarray((filled_mask_np * 255).astype(np.uint8))

        # Get crop region (using new padding method)
        crop_image = self.get_edge_pixel_padded_image(pil_image, (final_left, final_top, final_right, final_bottom), raw_width, original_height, is_mask=False)
        crop_mask = self.get_edge_pixel_padded_image(pil_mask, (final_left, final_top, final_right, final_bottom), raw_width, original_height, is_mask=True)

        # Save unscaled crop image and mask for position calculation during restoration
        unscaled_crop_image = crop_image.copy()
        unscaled_crop_mask = crop_mask.copy()

        # For custom width/height mode, need to scale proportionally to target size
        if output_size == "custom_w_h":
            current_width, current_height = crop_image.size
            scale_ratio_width = target_width / current_width
            scale_ratio_height = target_height / current_height
            scale_ratio = min(scale_ratio_width, scale_ratio_height)

            scale_width = int(current_width * scale_ratio)
            scale_height = int(current_height * scale_ratio)

            crop_image = crop_image.resize((scale_width, scale_height), Image.LANCZOS)
            crop_mask = crop_mask.resize((scale_width, scale_height), Image.LANCZOS)

            # Pad to target size if needed
            if scale_width != target_width or scale_height != target_height:
                # Create target size image, filled with black
                final_image = Image.new(crop_image.mode, (target_width, target_height), 0)
                final_mask = Image.new(crop_mask.mode, (target_width, target_height), 0)

                # Calculate the paste position (centered)
                left_offset = (target_width - scale_width) // 2
                top_offset = (target_height - scale_height) // 2

                final_image.paste(crop_image, (left_offset, top_offset))
                final_mask.paste(crop_mask, (left_offset, top_offset))

                crop_image = final_image
                crop_mask = final_mask

                # Save fill information
                fill_info = (left_offset, top_offset, scale_width, scale_height, target_width, target_height)
            else:
                fill_info = None
        else:
            target_width, target_height = crop_image.size
            fill_info = None

        # Convert back to numpy array
        final_image_np = np.array(crop_image).astype(np.float32) / 255.0
        final_mask_np = np.array(crop_mask).astype(np.float32) / 255.0

        # Convert to tensor
        final_image_tensor = torch.from_numpy(final_image_np)[None, ...]
        final_mask_tensor = torch.from_numpy(final_mask_np)[None, ...]

        # Calculate the scaling ratio (for restoration)
        if output_size == "custom_w_h":
            # In custom width/height mode, there are two scaling steps: from crop area to expanded area, then to target size
            original_crop_width = final_right - final_left
            original_crop_height = final_bottom - final_top
            expanded_width = unscaled_crop_image.size[0]
            expanded_height = unscaled_crop_image.size[1]

            scale_ratio_width = expanded_width / original_crop_width
            scale_ratio_height = expanded_height / original_crop_height
            final_scale_width = target_width / expanded_width if output_size == "custom_w_h" else 1.0
            final_scale_height = target_height / expanded_height if output_size == "custom_w_h" else 1.0
        else:
            # In other modes, only one scaling: from crop area to target size
            original_crop_width = final_right - final_left
            original_crop_height = final_bottom - final_top
            scale_ratio_width = target_width / original_crop_width
            scale_ratio_height = target_height / original_crop_height
            final_scale_width = 1.0
            final_scale_height = 1.0

        # Create seam data (containing all necessary information)
        seam_data = {
            "original_image": image,  # Original image tensor
            "original_mask": mask,    # Original mask tensor
            "mask_after_fill": torch.from_numpy(filled_mask_np)[None, ...],
            "orig_px": (original_height, raw_width),
            "crop_area": (final_top, final_bottom, final_left, final_right),
            "target_size": (target_height, target_width),
            "scale_ratio_width": scale_ratio_width,
            "scale_ratio_height": scale_ratio_height,
            "final_scale_width": final_scale_width,
            "final_scale_height": final_scale_height,
            "output_size_mode": output_size,
            "fill_info": fill_info,  # Save fill info for restoration
            "mask_fill": mask_fill,
            "mask_white_area_width": mask_w,
            "mask_white_area_height": mask_h,
            "unscaled_crop_mask": unscaled_crop_mask  # Save unscaled crop mask for restoration
        }

        return (seam_data, final_image_tensor, final_mask_tensor)


class guhai_crop_restore:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "seam": ("SEAM",),
                "crop_image": ("IMAGE",),
                "mask_expansion_percentage": ("INT", {"default": 5, "min": 0, "max": 30, "step": 1}),
                "mask_feather_percentage": ("INT", {"default": 5, "min": 0, "max": 30, "step": 1}),
            },
            "optional": {
                "crop_mask": ("MASK",),
                "background_image": ("IMAGE",),
                "color_restoration_intensity": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.1,
                                     "tooltip": "Compare with the corresponding cropped area of the original image, uniformly correct the brightness and color of the returned cropped image; 0 is off"}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "Restore Image"
    CATEGORY = "💧 Goohai Toolbox/Mask"

    def tensor2pil(self, image):
        """Convert tensor to PIL image"""
        return Image.fromarray(np.clip(255. * image.cpu().numpy().squeeze(), 0, 255).astype(np.uint8))

    def pil2tensor(self, image):
        """Convert PIL image to tensor"""
        return torch.from_numpy(np.array(image).astype(np.float32) / 255.0).unsqueeze(0)

    def image_to_rgb(self, images):
        """Convert image to RGB format"""
        if len(images) > 1:
            tensors = []
            for image in images:
                pil_image = self.tensor2pil(image)
                pil_image = pil_image.convert('RGB')
                tensors.append(self.pil2tensor(pil_image))
            tensors = torch.cat(tensors, dim=0)
            return (tensors, )
        else:
            pil_image = self.tensor2pil(images)
            pil_image = pil_image.convert('RGB')
            return (self.pil2tensor(pil_image), )

    def calculate_pct_pixel_value(self, percentage, mask_w, mask_h):
        """Convert percentage to pixel value, based on average width/height of white mask area"""
        if percentage == 0:
            return 0
        mean_value = (mask_w + mask_h) / 2
        pixel_value = int(mean_value * percentage / 100)
        return max(1, pixel_value)  # Ensure at least 1 pixel to avoid 0

    def create_feathered_mask(self, mask, expand, feather):
        """Float extension with finite radius Gaussian feathering, smoothing kernel tail to zero."""
        if expand == 0 and feather == 0:
            return mask

        # Ensure mask is a single-channel numpy array
        if mask.ndim == 3:
            mask = mask[:, :, 0] if mask.shape[2] > 1 else mask[:, :, 0]

        # Keep float32 from here on. If mask is compressed to uint8 then blurred, at large radii
        # Only 256 grayscale levels, which can easily form visible ripples and banding after pasting back.
        mask_float = np.clip(mask, 0.0, 1.0).astype(np.float32, copy=False)

        # expand_mask. Small radius retains original elliptical expansion; large radius uses distance transform,
        # Avoid creating large structural elements with side length (2*expand+1).
        if expand > 0:
            if expand <= 64:
                kernel_size = max(3, int(expand) * 2 + 1)  # Ensure it is odd
                kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
                mask_float = cv2.dilate(mask_float, kernel, iterations=1)
            else:
                # The time-consuming part of distanceTransform is mainly related to the number of pixels, basically not depending on
                # Expand radius squared growth; use non-zero pixels as original mask area.
                foreground = (mask_float > 1e-6).astype(np.uint8)
                dist_to_foreground = cv2.distanceTransform(1 - foreground, cv2.DIST_L2, 3)
                expand_region = dist_to_foreground <= float(expand)
                mask_float[expand_region] = 1.0

        # Old kernel still has significant weight at radius; after hard truncation, the first step in transparent area will...
        # Jump to non-zero values. Smoothly taper the outer half of the kernel so that slopes at both ends of the transition become zero.
        if feather > 0:
            feather = float(feather)
            original_height, original_width = mask_float.shape[:2]
            shrink_factor = max(1, int(math.ceil(feather / 64.0)))
            working_width = max(1, int(round(original_width / shrink_factor)))
            working_height = max(1, int(round(original_height / shrink_factor)))
            if shrink_factor > 1:
                working_mask = cv2.resize(
                    mask_float, (working_width, working_height), interpolation=cv2.INTER_AREA
                )
            else:
                working_mask = mask_float

            kernel_list = []
            for working_radius in (feather * working_width / original_width, feather * working_height / original_height):
                kernel_radius = max(1, int(math.ceil(working_radius)))
                coords = np.arange(-kernel_radius, kernel_radius + 1, dtype=np.float64)
                # Kernel covers pixel units; half-pixel margin also preserves neighbor weights for 1-pixel feathering.
                distance_ratio = np.abs(coords) / (working_radius + 0.5)
                tail_end = np.clip((distance_ratio - 0.5) * 2.0, 0.0, 1.0)
                smooth_window = 1.0 - tail_end**3 * (tail_end * (tail_end * 6.0 - 15.0) + 10.0)
                kernel = np.exp(-0.5 * (coords / working_radius)**2) * smooth_window
                kernel_list.append(kernel / kernel.sum())
            working_mask = cv2.sepFilter2D(
                working_mask, -1, kernel_list[0], kernel_list[1], borderType=cv2.BORDER_REPLICATE
            )
            if shrink_factor > 1:
                mask_float = cv2.resize(
                    working_mask, (original_width, original_height), interpolation=cv2.INTER_LINEAR
                )
            else:
                mask_float = working_mask

        # Limit numerical range to avoid tiny out-of-bounds values caused by boundary interpolation or floating-point errors.
        return np.clip(mask_float, 0.0, 1.0).astype(np.float32, copy=False)

    def scale_float_mask(self, mask, width, height_cm):
        """Mask scaling does not pass through 8-bit quantization, nor use LANCZOS with ringing."""
        mask = np.clip(mask, 0.0, 1.0).astype(np.float32, copy=False)
        if mask.shape[:2] == (height_cm, width):
            return mask
        interpolation = cv2.INTER_AREA if height_cm <= mask.shape[0] and width <= mask.shape[1] else cv2.INTER_LINEAR
        return cv2.resize(mask, (width, height_cm), interpolation=interpolation)

    def restore_mask_to_original_pos(self, crop_mask, seam):
        """Restore cropped mask to same size and position as un-scaled crop mask"""
        # Get seam data
        original_height, raw_width = seam["orig_px"]
        crop_top_edge, crop_bottom, crop_left_side, crop_right = seam["crop_area"]
        target_height, target_width = seam["target_size"]
        output_size_mode = seam.get("output_size_mode", "orig_px")
        fill_info = seam.get("fill_info", None)

        # Calculate size of original crop region
        original_crop_height = crop_bottom - crop_top_edge
        original_crop_width = crop_right - crop_left_side

        # Convert crop mask to numpy
        crop_mask_np = crop_mask[0].cpu().numpy()
        process_height, process_width = crop_mask_np.shape[:2]

        # Check if sizes match
        if process_height != target_height or process_width != target_width:
            # If not matching, scale to target size first
            crop_mask_np = self.scale_float_mask(crop_mask_np, target_width, target_height)

        # For custom width/height mode, need to restore to expanded size first
        if output_size_mode == "custom_w_h":
            # If padding info exists, remove padding first
            if fill_info is not None:
                left_padding, top_padding, scale_width, scale_height, target_width, target_height = fill_info
                # Extract valid region from processed image (remove padding)
                valid_region = crop_mask_np[top_padding:top_padding+scale_height, left_padding:left_padding+scale_width]
                crop_mask_np = valid_region
                process_height, process_width = crop_mask_np.shape[:2]

        return self.scale_float_mask(crop_mask_np, original_crop_width, original_crop_height)

    def check_mask_all_black(self, mask):
        """Check if mask is all black (almost no white pixels)"""
        if mask is None:
            return True
        # Calculate the proportion of non-zero pixels
        non_zero_pixel_ratio = np.sum(mask > 0.1) / mask.size
        return non_zero_pixel_ratio < 0.001  # If non-zero pixel ratio is less than 0.1%, consider it all black

    def match_crop_color(self, crop, reference, strength):
        """Exclude obvious redraw areas first, then estimate uniform color correction from slightly off-color pixels at the same location."""
        if strength <= 0:
            return crop
        height_cm, width = crop.shape[:2]
        ratio = min(1.0, 256.0 / max(height_cm, width))
        working_size = (max(1, round(width * ratio)), max(1, round(height_cm * ratio)))
        source = cv2.resize(crop, working_size, interpolation=cv2.INTER_AREA)
        target = cv2.resize(reference, working_size, interpolation=cv2.INTER_AREA)

        # Local light/dark structure is largely unaffected by overall color cast; reduce sampling weight for adding/removing contours.
        source_grayscale = cv2.cvtColor(source, cv2.COLOR_RGB2GRAY)
        target_grayscale = cv2.cvtColor(target, cv2.COLOR_RGB2GRAY)
        source_detail = source_grayscale - cv2.GaussianBlur(source_grayscale, (0, 0), 1.5)
        target_detail = target_grayscale - cv2.GaussianBlur(target_grayscale, (0, 0), 1.5)
        structure_weight = 1.0 / (1.0 + ((source_detail - target_detail) / 0.02)**2)
        # Only accepts slight color cast: max difference of 24 levels per RGB channel, max difference of 18 levels in brightness (based on 0~255).
        candidate_region = (np.max(np.abs(target - source), axis=2) <= 24.0 / 255.0)
        candidate_region &= (np.abs(target_grayscale - source_grayscale) <= 18.0 / 255.0) & (structure_weight > 0.8)
        # Avoid boundaries where main subject colors mix into the scaled-down image; sampling does not depend on mask shape or size.
        candidate_region = cv2.erode(candidate_region.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        min_samples = max(16, candidate_region.size * 0.05)
        if np.count_nonzero(candidate_region) < min_samples:
            return crop
        source = source[candidate_region].astype(np.float64)
        target = target[candidate_region].astype(np.float64)
        structure_weight = structure_weight[candidate_region]
        gain = np.ones(3, dtype=np.float64)
        offset = np.median(target - source, axis=0)
        for _ in range(6):
            residual = target - (source * gain + offset)
            center = np.median(residual, axis=0)
            scale = np.maximum(np.median(np.abs(residual - center), axis=0) * 1.4826, 0.004)
            deviation = np.max(np.abs(residual - center) / (4.685 * scale), axis=1)
            weight = np.maximum(1.0 - deviation**2, 0.0)**2 * structure_weight
            weight_sum = weight.sum()
            if weight_sum < max(16, len(source) * 0.1):
                return crop
            weight = weight[:, None] / weight_sum
            source_mean = (source * weight).sum(axis=0)
            target_mean = (target * weight).sum(axis=0)
            variance = ((source - source_mean)**2 * weight).sum(axis=0)
            covariance = ((source - source_mean) * (target - target_mean) * weight).sum(axis=0)
            # Flat background lacks contrast information; gain regression to 1, mainly use offset correction to avoid amplifying noise.
            gain = np.clip((covariance + 1e-4) / (variance + 1e-4), 0.9, 1.1)
            offset = np.clip(target_mean - source_mean * gain, -24.0 / 255.0, 24.0 / 255.0)

        stable_area = (np.max(np.abs(target - (source * gain + offset)), axis=1) < 0.035) & (structure_weight > 0.5)
        if np.count_nonzero(stable_area) < max(min_samples, len(source) * 0.6):
            return crop
        blend_intensity = min(float(strength), 1.0)
        gain = (1.0 + (gain - 1.0) * blend_intensity).astype(np.float32)
        offset = (offset * blend_intensity).astype(np.float32)
        correction = np.empty_like(crop)
        for start_point in range(0, height_cm, 256):
            correction[start_point:start_point+256] = np.clip(crop[start_point:start_point+256] * gain + offset, 0.0, 1.0)
        return correction

    def restore_image(self, seam, crop_image, mask_expand_pct, mask_feather_pct, crop_mask=None, bg_img=None, color_restore_intensity=0.0):
        # Add RGB conversion functionality
        crop_image_rgb = self.image_to_rgb(crop_image)[0]
        if bg_img is not None:
            bg_img_rgb = self.image_to_rgb(bg_img)[0]
        else:
            bg_img_rgb = None

        # Get seam data
        original_height, raw_width = seam["orig_px"]
        crop_top_edge, crop_bottom, crop_left_side, crop_right = seam["crop_area"]
        target_height, target_width = seam["target_size"]
        scale_ratio_width = seam["scale_ratio_width"]
        scale_ratio_height = seam["scale_ratio_height"]
        final_scale_width = seam.get("final_scale_width", 1.0)
        final_scale_height = seam.get("final_scale_height", 1.0)
        output_size_mode = seam.get("output_size_mode", "orig_px")
        raw_image = seam["original_image"]
        mask_fill = seam.get("mask_fill", False)
        mask_white_region_w = seam.get("mask_white_area_width", 0)
        mask_white_region_h = seam.get("mask_white_area_height", 0)
        fill_info = seam.get("fill_info", None)
        unscaled_crop_mask = seam.get("unscaled_crop_mask", None)

        # Use filled mask (if exists and mask filling is enabled), otherwise use original mask
        if mask_fill and "mask_after_fill" in seam:
            original_mask = seam["mask_after_fill"]
        else:
            original_mask = seam["original_mask"]

        # Convert percentage to pixel value
        mask_expand = self.calculate_pct_pixel_value(mask_expand_pct, mask_white_region_w, mask_white_region_h)
        mask_feather = self.calculate_pct_pixel_value(mask_feather_pct, mask_white_region_w, mask_white_region_h)

        # Get background image
        if bg_img_rgb is not None:
            # Check if background image size matches
            bg_height, bg_width = bg_img_rgb.shape[1:3]
            if bg_height != original_height or bg_width != raw_width:
                raise ValueError(f"Background image size ({bg_width}x{bg_height}) does not match original image size ({raw_width}x{original_height})")
            background = bg_img_rgb[0].cpu().numpy()
        else:
            # Use original image from seam as background, also needs conversion to RGB
            raw_image_rgb = self.image_to_rgb(raw_image)[0]
            background = raw_image_rgb[0].cpu().numpy()

        # Convert cropped image to numpy
        crop_np = crop_image_rgb[0].cpu().numpy()
        process_height, process_width = crop_np.shape[:2]

        force_match_size = True  # Hardcoded to True
        if force_match_size and (process_height != target_height or process_width != target_width):
            pil_crop = Image.fromarray((crop_np * 255).astype(np.uint8))
            pil_crop = pil_crop.resize((target_width, target_height), Image.LANCZOS)
            crop_np = np.array(pil_crop).astype(np.float32) / 255.0
            process_height, process_width = crop_np.shape[:2]


        # Check if sizes match (if still mismatch after forced match, use original logic)
        if process_height != target_height or process_width != target_width:
            # If not matching, scale to target size first
            pil_crop = Image.fromarray((crop_np * 255).astype(np.uint8))
            pil_crop = pil_crop.resize((target_width, target_height), Image.LANCZOS)
            crop_np = np.array(pil_crop).astype(np.float32) / 255.0

        # Calculate size of original crop region
        original_crop_height = crop_bottom - crop_top_edge
        original_crop_width = crop_right - crop_left_side

        # For custom width/height mode, need to restore to expanded size first
        if output_size_mode == "custom_w_h":
            # If padding info exists, remove padding first
            if fill_info is not None:
                left_padding, top_padding, scale_width, scale_height, target_width, target_height = fill_info
                # Extract valid region from processed image (remove padding)
                valid_region = crop_np[top_padding:top_padding+scale_height, left_padding:left_padding+scale_width]
                crop_np = valid_region
                process_height, process_width = crop_np.shape[:2]

            # Scale to original crop size
            pil_crop = Image.fromarray((crop_np * 255).astype(np.uint8))
            restored_pil = pil_crop.resize((original_crop_width, original_crop_height), Image.LANCZOS)
            restored_np = np.array(restored_pil).astype(np.float32) / 255.0
        else:
            # Other modes directly scale to original crop size
            pil_crop = Image.fromarray((crop_np * 255).astype(np.uint8))
            restored_pil = pil_crop.resize((original_crop_width, original_crop_height), Image.LANCZOS)
            restored_np = np.array(restored_pil).astype(np.float32) / 255.0

        # Key modification: prioritize using passed-in crop mask if exists and not all black
        if crop_mask is not None and not self.check_mask_all_black(crop_mask[0].cpu().numpy()):
            # Use the passed-in crop mask, restore to original position first
            restore_mask_np = self.restore_mask_to_original_pos(crop_mask, seam)
        else:
            # Use unscaled crop mask to calculate mask position
            if unscaled_crop_mask is not None:
                # Scale unscaled crop mask to original crop size
                unscaled_mask_np = np.array(unscaled_crop_mask).astype(np.float32) / 255.0
                restore_mask_np = self.scale_float_mask(unscaled_mask_np, original_crop_width, original_crop_height)
            else:
                # If unscaled crop mask not saved, use original method
                # Get corresponding region of original mask
                original_mask_np = original_mask[0].cpu().numpy()

                # Calculate the valid area of the mask in the original image
                mask_top = max(0, crop_top_edge)
                mask_bottom = min(original_height, crop_bottom)
                mask_left = max(0, crop_left_side)
                mask_right = min(raw_width, crop_right)

                mask_region = original_mask_np[mask_top:mask_bottom, mask_left:mask_right]

                # Scale mask to restored size
                if mask_region.size > 0:
                    restore_mask_np = self.scale_float_mask(mask_region, original_crop_width, original_crop_height)
                else:
                    restore_mask_np = np.zeros((original_crop_height, original_crop_width), dtype=np.float32)

        # Only calculate feathering within the canvas; black fill outside the canvas should not make the edge mask gray.
        valid_left = max(0, -crop_left_side)
        valid_top = max(0, -crop_top_edge)
        valid_right = min(original_crop_width, raw_width - crop_left_side)
        valid_bottom = min(original_crop_height, original_height - crop_top_edge)
        feather_mask = np.zeros_like(restore_mask_np, dtype=np.float32)
        if valid_right > valid_left and valid_bottom > valid_top:
            valid_mask = self.create_feathered_mask(
                restore_mask_np[valid_top:valid_bottom, valid_left:valid_right], mask_expand, mask_feather
            )
            # Outside the pasted area, there is no processed image to blend; within these artificial boundaries
            # Smoothly decrease to 0. Edges coinciding with the original painting canvas do not need additional fading.
            if mask_feather > 0:
                for axis, low_end, high_end in (
                    (0, crop_top_edge > 0, crop_bottom < original_height),
                    (1, crop_left_side > 0, crop_right < raw_width),
                ):
                    length = valid_mask.shape[axis]
                    position = np.arange(length, dtype=np.float32)
                    weight = np.ones(length, dtype=np.float32)
                    if low_end:
                        weight = np.minimum(weight, position / mask_feather)
                    if high_end:
                        weight = np.minimum(weight, (length - 1 - position) / mask_feather)
                    weight = np.clip(weight, 0.0, 1.0)
                    weight = weight**3 * (weight * (weight * 6.0 - 15.0) + 10.0)
                    valid_mask *= weight[:, None] if axis == 0 else weight[None, :]
            feather_mask[valid_top:valid_bottom, valid_left:valid_right] = valid_mask

        # Ensure mask is 3-channel
        if restored_np.ndim == 3:
            mask_3d = np.stack([feather_mask, feather_mask, feather_mask], axis=-1)
        else:
            mask_3d = feather_mask

        # Blend cropped image into background
        result = background.copy()

        # Calculate the paste position (only paste the part within the original image)
        paste_x = max(0, crop_left_side)
        paste_y = max(0, crop_top_edge)

        # Calculate corresponding region in restored image
        source_x_offset = max(0, -crop_left_side)
        source_y_offset = max(0, -crop_top_edge)
        source_width = min(original_crop_width - source_x_offset, raw_width - paste_x)
        source_height = min(original_crop_height - source_y_offset, original_height - paste_y)

        if source_width > 0 and source_height > 0:
            # Extract area to paste
            paste_area = result[paste_y:paste_y+source_height, paste_x:paste_x+source_width]

            # Extract corresponding restored image area
            restore_region = restored_np[source_y_offset:source_y_offset+source_height, source_x_offset:source_x_offset+source_width]

            if color_restore_intensity > 0:
                # Always reference the same position area in the original image; the passed replacement background does not participate in color estimation.
                reference_area = raw_image[0, paste_y:paste_y+source_height, paste_x:paste_x+source_width, :3].cpu().numpy()
                restore_region = self.match_crop_color(restore_region, reference_area, color_restore_intensity)

            # Extract corresponding mask area
            mask_region = mask_3d[source_y_offset:source_y_offset+source_height, source_x_offset:source_x_offset+source_width]

            # Use mask for blending
            fusion_region = paste_area * (1 - mask_region) + restore_region * mask_region
            if mask_feather > 0:
                # PreviewImage/SaveImage truncates directly to uint8, even very small Gaussian tails will
                # Reduce one level of grayscale for the entire circle. Add deterministic dithering of less than 1/255 in the blending area,
                # Disperse quantization steps; limit between two source images to avoid bright edges or changing base map.
                x_coordinate = np.arange(paste_x, paste_x + source_width, dtype=np.float64)[None, :]
                for row_start in range(0, source_height, 128):
                    row_end = min(row_start + 128, source_height)
                    current_mask = mask_region[row_start:row_end]
                    transition_region = (current_mask > 0.0) & (current_mask < 1.0)
                    if not np.any(transition_region):
                        continue
                    y_coord = np.arange(paste_y + row_start, paste_y + row_end, dtype=np.float64)[:, None]
                    dither = np.mod(52.9829189 * np.mod(x_coordinate * 0.06711056 + y_coord * 0.00583715, 1.0), 1.0)
                    current_blend = fusion_region[row_start:row_end]
                    upper_limit = np.maximum(paste_area[row_start:row_end], restore_region[row_start:row_end])
                    np.minimum(current_blend + (dither / 255.0).astype(np.float32)[..., None], upper_limit,
                               out=current_blend, where=transition_region)
            result[paste_y:paste_y+source_height, paste_x:paste_x+source_width] = fusion_region

        # Back to tensor
        result_tensor = torch.from_numpy(result)[None, ...]

        return (result_tensor,)


# Register node
NODE_CLASS_MAPPINGS = {
    "GH_MaskCropV2": guhai_mask_crop_v2,
    "GH_CropRestore": guhai_crop_restore
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GH_MaskCropV2": "Goohai - Mask Crop V2",
    "GH_CropRestore": "Goohai - Crop Restore"
}
