from PIL import Image
import numpy as np
import torch
from collections import Counter
import math

class image_scale_v2_guhai:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "width": ("INT", {"default": 512, "min": 0, "max": 100000}),
                "height": ("INT", {"default": 512, "min": 0, "max": 100000}),
                "scale_method": (["fit_long_edge", "fit_short_edge", "custom_w_h"], {"default": "fit_long_edge"}),
                "scale_edge_to": ("INT", {"default": 1024, "min": 64, "max": 100000}),
                "interpolation": (["bilinear", "bicubic", "area", "nearest_exact", "Lanczos"], {"default": "Lanczos"}),
                "scale_mode": (["stretch", "crop", "fill_custom", "fill_border", "fill_edge_px", "total_px_scaled"], {"default": "crop"}),
                "fixed_direction": (["center", "top", "bottom", "left", "right"], {"default": "center"}),
                "exec_condition": (["always", "when_long_gt", "when_short_lt"], {"default": "always"}),
                "fill_color": ("GHCOLOR", {"default": "#364254"}),
                "divisor": ("INT", {"default": 0, "min": 0, "max": 256}),
            },
            "optional": {
                "image": ("IMAGE",),
                "mask": ("MASK",),
            }
        }

    RETURN_TYPES = ("IMAGE", "INT", "INT", "MASK")
    RETURN_NAMES = ("image", "width", "height", "mask")
    FUNCTION = "do_scale"
    CATEGORY = "💧 Goohai Toolbox/Image"

    def execute_scaling(self, image=None, scale_method="fit_long_edge", width=512, height=512,
              scale_edge_to=1024, scale_interpolation="Lanczos", scale_mode="crop",
              fixed_direction="center", execution_condition="always", fill_color="#364254", divisor=0,
              mask=None):
        if image is not None:
            batch_size = image.shape[0]
            original_height, original_width = image.shape[1], image.shape[2]
        elif mask is not None:
            if mask.ndim < 3:
                raise ValueError("When no image connected, mask must include batch, height and width")
            batch_size = mask.shape[0]
            original_height, original_width = mask.shape[-2], mask.shape[-1]
            # IMAGE is a fixed output port; use a black placeholder image to retain mask processing capability when no image is present.
            image = torch.zeros((batch_size, original_height, original_width, 3), dtype=torch.float32)
        else:
            return (None, 0, 0, None)

        if mask is not None:
            mask_batch_size = mask.shape[0]
            if mask_batch_size != batch_size:
                if mask_batch_size == 1:
                    mask = mask.repeat(batch_size, 1, 1)
                else:
                    raise ValueError(f"Mask batch size ({mask_batch_size}) does not match image batch size ({batch_size})")
        else:
            mask = torch.zeros((batch_size, original_height, original_width), dtype=torch.float32)

        processed_images = []
        processed_masks = []
        final_width, final_height = 0, 0

        for i in range(batch_size):
            img_tensor = image[i].unsqueeze(0)
            mask_tensor = mask[i].unsqueeze(0) if mask is not None else None

            result = self.process_single_image(
                img_tensor, mask_tensor, scale_method, width, height, scale_edge_to,
                scale_interpolation, scale_mode, fixed_direction, execution_condition, fill_color, divisor
            )

            processed_images.append(result[0])
            processed_masks.append(result[3])

            if i == 0:
                final_width, final_height = result[1], result[2]

        output_images = torch.cat(processed_images, dim=0)
        output_masks = torch.cat(processed_masks, dim=0)

        return (output_images, final_width, final_height, output_masks)

    def process_single_image(self, image, mask, scale_method, width, height, scale_edge_to, scale_interpolation, scale_mode, fixed_direction, execution_condition, fill_color, divisor):
        """Processing logic for single image scaling"""
        img = self.tensor2pil(image)
        original_width, original_height = img.size

        if mask is not None:
            mask_pil = self.tensor2mask(mask)
            if mask_pil.size != (original_width, original_height):
                mask_pil = mask_pil.resize((original_width, original_height), Image.NEAREST)
        else:
            mask_pil = Image.new("L", (original_width, original_height), 0)

        # Execute conditional judgment
        longest_edge = max(original_width, original_height)
        shortest_edge = min(original_width, original_height)
        need_scale = True

        if scale_method == "custom_w_h":
            if width != 0 and height != 0:
                # Compare the long/short sides of the original image with the corresponding custom axes.
                if original_width >= original_height:
                    original_long_side, target_long_side = original_width, width
                    original_short_side, target_short_side = original_height, height
                else:
                    original_long_side, target_long_side = original_height, height
                    original_short_side, target_short_side = original_width, width
                if execution_condition == "when_long_gt" and original_long_side <= target_long_side:
                    need_scale = False
                elif execution_condition == "when_short_lt" and original_short_side >= target_short_side:
                    need_scale = False
            elif width != 0:
                if execution_condition == "when_long_gt" and original_width <= width:
                    need_scale = False
                elif execution_condition == "when_short_lt" and original_width >= width:
                    need_scale = False
            elif height != 0:
                if execution_condition == "when_long_gt" and original_height <= height:
                    need_scale = False
                elif execution_condition == "when_short_lt" and original_height >= height:
                    need_scale = False
        else:
            if execution_condition == "when_long_gt" and longest_edge <= scale_edge_to:
                need_scale = False
            elif execution_condition == "when_short_lt" and shortest_edge >= scale_edge_to:
                need_scale = False

        def nearest_division(size):
            """Round size to nearest multiple of divisor, keeping at least one divisor."""
            if divisor <= 1:
                return size
            return max(divisor, int(math.floor(size / divisor + 0.5)) * divisor)

        # All scaling modes uniformly use the nearest integer divisor multiple.
        def apply_division(target_width, target_height):
            if divisor > 1:
                target_width = nearest_division(target_width)
                target_height = nearest_division(target_height)
            return target_width, target_height

        def divide_by_mode(size):
            """When Scaling Proportionally, Select Integer Division Direction Based on Final Mode."""
            if divisor <= 1:
                return size
            if scale_mode == "stretch":
                return nearest_division(size)
            if scale_mode in ("crop", "total_px_scaled"):
                return max(divisor, (size // divisor) * divisor)
            return max(divisor, ((size + divisor - 1) // divisor) * divisor)

        def process_target_ratio(image_width, image_height):
            """Process completed integer-proportional target size according to selected scaling mode."""
            if scale_mode == "stretch":
                return self.adjust_size(img, mask_pil, image_width, image_height, scale_interpolation)
            if scale_mode in ("crop", "total_px_scaled"):
                aspect_ratio = image_width / original_width
                height_ratio = image_height / original_height
                cover_ratio = max(aspect_ratio, height_ratio)
                cover_width = max(round(original_width * cover_ratio), image_width)
                cover_height = max(round(original_height * cover_ratio), image_height)
                img_out, mask_out = self.adjust_size(
                    img, mask_pil, cover_width, cover_height, scale_interpolation
                )
                left_edge, top_edge, right_side, bottom_edge = self.calculate_crop_region(
                    cover_width, cover_height, image_width, image_height, fixed_direction
                )
                return (
                    img_out.crop((left_edge, top_edge, right_side, bottom_edge)),
                    mask_out.crop((left_edge, top_edge, right_side, bottom_edge)),
                )
            if scale_mode == "fill_custom":
                return self.smart_fill(
                    img, mask_pil, image_width, image_height, scale_interpolation, fill_color, fixed_direction
                )
            if scale_mode == "fill_border":
                return self.border_color_fill(
                    img, mask_pil, image_width, image_height, scale_interpolation, fixed_direction
                )
            return self.edge_pixel_padding(
                img, mask_pil, image_width, image_height, scale_interpolation, fixed_direction
            )

        def calculate_proportional_target(target_edge, by_long_edge):
            """Calculate other side after snapping long/short side, maintaining current snap direction."""
            # Specified fixed edge always rounds nearest, other edge rounds according to scaling mode.
            target_edge = nearest_division(target_edge)
            if by_long_edge:
                if longest_edge == original_width:
                    target_width = target_edge
                    target_height = round(original_height * (target_edge / original_width))
                else:
                    target_height = target_edge
                    target_width = round(original_width * (target_edge / original_height))
            else:
                if shortest_edge == original_width:
                    target_width = target_edge
                    target_height = round(original_height * (target_edge / original_width))
                else:
                    target_height = target_edge
                    target_width = round(original_width * (target_edge / original_height))
            return divide_by_mode(target_width), divide_by_mode(target_height)

        def custom_zero_size_handling():
            """When both width and height are 0, keep original size; or adapt to nearest divisible multiple."""
            if divisor <= 1:
                return img, mask_pil, original_width, original_height

            target_width_cn = nearest_division(original_width)
            target_height_cn = nearest_division(original_height)
            if (target_width_cn, target_height_cn) == (original_width, original_height):
                return img, mask_pil, original_width, original_height
            if scale_mode == "stretch":
                new_image, new_mask = self.adjust_size(img, mask_pil, target_width_cn, target_height_cn, scale_interpolation)
            elif scale_mode in ("crop", "total_px_scaled"):
                new_image, new_mask = self.center_crop(
                    img, mask_pil, target_width_cn, target_height_cn, scale_interpolation, fixed_direction
                )
            elif scale_mode == "fill_custom":
                new_image, new_mask = self.smart_fill(
                    img, mask_pil, target_width_cn, target_height_cn, scale_interpolation, fill_color, fixed_direction
                )
            elif scale_mode == "fill_border":
                new_image, new_mask = self.border_color_fill(
                    img, mask_pil, target_width_cn, target_height_cn, scale_interpolation, fixed_direction
                )
            else:
                new_image, new_mask = self.edge_pixel_padding(
                    img, mask_pil, target_width_cn, target_height_cn, scale_interpolation, fixed_direction
                )
            return new_image, new_mask, target_width_cn, target_height_cn

        # crop/fill mode: take the nearest multiple of the divisor, maintain aspect ratio via cropping
        def crop_division_handling(image_width, image_height, original_width, original_height, img_in, mask_in):
            if divisor <= 1:
                return img_in, mask_in, image_width, image_height
            target_width, target_height = image_width, image_height
            target_width = nearest_division(target_width)
            target_height = nearest_division(target_height)
            # Scale cover target area proportionally
            aspect_ratio = target_width / original_width
            height_ratio = target_height / original_height
            cover_ratio = max(aspect_ratio, height_ratio)
            cover_width = round(original_width * cover_ratio)
            cover_height = round(original_height * cover_ratio)
            cover_width = max(cover_width, target_width)
            cover_height = max(cover_height, target_height)
            img_out, mask_out = self.adjust_size(img_in, mask_in, cover_width, cover_height, scale_interpolation)
            left_edge, top_edge, right_side, bottom_edge = self.calculate_crop_region(cover_width, cover_height, target_width, target_height, fixed_direction)
            img_out = img_out.crop((left_edge, top_edge, right_side, bottom_edge))
            mask_out = mask_out.crop((left_edge, top_edge, right_side, bottom_edge))
            return img_out, mask_out, target_width, target_height

        if need_scale:
            if scale_method == "fit_long_edge":
                ratio = scale_edge_to / longest_edge
                new_width = round(original_width * ratio)
                new_height = round(original_height * ratio)

                if divisor > 1:
                    new_width, new_height = calculate_proportional_target(scale_edge_to, True)
                    img, mask_pil = process_target_ratio(new_width, new_height)
                else:
                    img, mask_pil = self.adjust_size(img, mask_pil, new_width, new_height, scale_interpolation)

            elif scale_method == "fit_short_edge":
                ratio = scale_edge_to / shortest_edge
                new_width = round(original_width * ratio)
                new_height = round(original_height * ratio)

                if divisor > 1:
                    new_width, new_height = calculate_proportional_target(scale_edge_to, False)
                    img, mask_pil = process_target_ratio(new_width, new_height)
                else:
                    img, mask_pil = self.adjust_size(img, mask_pil, new_width, new_height, scale_interpolation)

            else:  # Custom width and height mode
                if width == 0 and height == 0:
                    img, mask_pil, new_width, new_height = custom_zero_size_handling()
                elif width == 0 and height != 0:
                    ratio = height / original_height
                    new_width = round(original_width * ratio)
                    new_height = height
                elif height == 0 and width != 0:
                    ratio = width / original_width
                    new_width = width
                    new_height = round(original_height * ratio)
                else:
                    new_width, new_height = width, height

                if not (width == 0 and height == 0):
                    new_width, new_height = apply_division(new_width, new_height)

                if width == 0 and height == 0:
                    pass
                elif scale_mode == "stretch":
                    img, mask_pil = self.adjust_size(img, mask_pil, new_width, new_height, scale_interpolation)
                elif scale_mode == "crop":
                    img, mask_pil = self.center_crop(img, mask_pil, new_width, new_height, scale_interpolation, fixed_direction)
                elif scale_mode == "fill_custom":
                    img, mask_pil = self.smart_fill(img, mask_pil, new_width, new_height, scale_interpolation, fill_color, fixed_direction)
                elif scale_mode == "fill_border":
                    img, mask_pil = self.border_color_fill(img, mask_pil, new_width, new_height, scale_interpolation, fixed_direction)
                elif scale_mode == "fill_edge_px":
                    img, mask_pil = self.edge_pixel_padding(img, mask_pil, new_width, new_height, scale_interpolation, fixed_direction)
                else:  # Total pixels proportional
                    if width == 0 or height == 0:
                        raise ValueError("In total pixels proportional mode, while maintaining original aspect ratio, new image width x height ≈ custom width x height, so input width and height cannot be 0, please re-enter")
                    img, mask_pil, new_width, new_height = self.total_pixels_ratio(img, mask_pil, width, height, scale_interpolation, divisor)
        else:
            # When no scaling is needed, directly apply integer division requirements
            new_width, new_height = original_width, original_height
            if scale_method == "custom_w_h" and width == 0 and height == 0:
                img, mask_pil, new_width, new_height = custom_zero_size_handling()
            elif divisor > 1:
                divided_width = nearest_division(original_width)
                divided_height = nearest_division(original_height)

                if divided_width > original_width or divided_height > original_height:
                    if scale_mode == "stretch":
                        img, mask_pil = self.adjust_size(img, mask_pil, divided_width, divided_height, scale_interpolation)
                    elif scale_mode in ("crop", "total_px_scaled"):
                        img, mask_pil = self.center_crop(
                            img, mask_pil, divided_width, divided_height, scale_interpolation, fixed_direction
                        )
                    elif scale_mode == "fill_custom":
                        img, mask_pil = self.smart_fill(
                            img, mask_pil, divided_width, divided_height, scale_interpolation, fill_color, fixed_direction
                        )
                    elif scale_mode == "fill_border":
                        img, mask_pil = self.border_color_fill(
                            img, mask_pil, divided_width, divided_height, scale_interpolation, fixed_direction
                        )
                    else:
                        img, mask_pil = self.edge_pixel_padding(
                            img, mask_pil, divided_width, divided_height, scale_interpolation, fixed_direction
                        )
                    new_width, new_height = divided_width, divided_height
                elif divided_width < original_width or divided_height < original_height:
                    left_edge, top_edge, right_side, bottom_edge = self.calculate_crop_region(original_width, original_height, divided_width, divided_height, fixed_direction)
                    img = img.crop((left_edge, top_edge, right_side, bottom_edge))
                    mask_pil = mask_pil.crop((left_edge, top_edge, right_side, bottom_edge))
                    new_width, new_height = divided_width, divided_height

        img_tensor = self.pil2tensor(img)
        mask_tensor = self.pil2mask(mask_pil)

        return (img_tensor, new_width, new_height, mask_tensor)

    def adjust_size(self, img, mask, width, height, interpolation_method):
        interpolation_map = {
            "bilinear": Image.BILINEAR,
            "bicubic": Image.BICUBIC,
            "nearest_exact": Image.NEAREST,
            "Lanczos": Image.LANCZOS,
            "area": Image.BOX
        }
        return (
            img.resize((width, height), interpolation_map.get(interpolation_method, Image.LANCZOS)),
            mask.resize((width, height), interpolation_map.get(interpolation_method, Image.NEAREST))
        )

    def calculate_crop_region(self, original_width, original_height, target_width_cn, target_height_cn, fixed_direction):
        """Calculate Crop Area Based on Fixed Direction"""
        if fixed_direction == "center":
            left_edge = (original_width - target_width_cn) // 2
            top_edge = (original_height - target_height_cn) // 2
        elif fixed_direction == "top":
            left_edge = (original_width - target_width_cn) // 2
            top_edge = 0
        elif fixed_direction == "bottom":
            left_edge = (original_width - target_width_cn) // 2
            top_edge = original_height - target_height_cn
        elif fixed_direction == "left":
            left_edge = 0
            top_edge = (original_height - target_height_cn) // 2
        elif fixed_direction == "right":
            left_edge = original_width - target_width_cn
            top_edge = (original_height - target_height_cn) // 2

        right_side = left_edge + target_width_cn
        bottom_edge = top_edge + target_height_cn
        return left_edge, top_edge, right_side, bottom_edge

    def calculate_fill_position(self, target_width_cn, target_height_cn, image_width, image_height, fixed_direction):
        """Calculate Fill Position Based on Fixed Direction"""
        if fixed_direction == "center":
            left_edge = (target_width_cn - image_width) // 2
            top_edge = (target_height_cn - image_height) // 2
        elif fixed_direction == "top":
            left_edge = (target_width_cn - image_width) // 2
            top_edge = 0
        elif fixed_direction == "bottom":
            left_edge = (target_width_cn - image_width) // 2
            top_edge = target_height_cn - image_height
        elif fixed_direction == "left":
            left_edge = 0
            top_edge = (target_height_cn - image_height) // 2
        elif fixed_direction == "right":
            left_edge = target_width_cn - image_width
            top_edge = (target_height_cn - image_height) // 2

        return left_edge, top_edge

    def center_crop(self, img, mask, target_width_cn, target_height_cn, interpolation_method, fixed_direction):
        aspect_ratio = target_width_cn / img.width
        height_ratio = target_height_cn / img.height
        ratio = max(aspect_ratio, height_ratio)

        scale_width_cn = round(img.width * ratio)
        scale_height_cn = round(img.height * ratio)

        img_scaled = img.resize((scale_width_cn, scale_height_cn), self.get_interpolation_method(interpolation_method))
        mask_scaled = mask.resize((scale_width_cn, scale_height_cn), self.get_interpolation_method(interpolation_method))

        left_edge, top_edge, right_side, bottom_edge = self.calculate_crop_region(scale_width_cn, scale_height_cn, target_width_cn, target_height_cn, fixed_direction)

        return (
            img_scaled.crop((left_edge, top_edge, right_side, bottom_edge)),
            mask_scaled.crop((left_edge, top_edge, right_side, bottom_edge))
        )

    def smart_fill(self, img, mask, target_width_cn, target_height_cn, interpolation_method, color, fixed_direction):
        aspect_ratio = target_width_cn / img.width
        height_ratio = target_height_cn / img.height
        ratio = min(aspect_ratio, height_ratio)

        new_width = round(img.width * ratio)
        new_height = round(img.height * ratio)

        img_scaled = img.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))
        mask_scaled = mask.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))

        new_img = Image.new("RGB", (target_width_cn, target_height_cn), color=color)
        new_mask = Image.new("L", (target_width_cn, target_height_cn), color=0)

        left_edge, top_edge = self.calculate_fill_position(target_width_cn, target_height_cn, new_width, new_height, fixed_direction)

        new_img.paste(img_scaled, (left_edge, top_edge))
        new_mask.paste(mask_scaled, (left_edge, top_edge))

        return new_img, new_mask

    def border_color_fill(self, img, mask, target_width_cn, target_height_cn, interpolation_method, fixed_direction):
        aspect_ratio = target_width_cn / img.width
        height_ratio = target_height_cn / img.height
        ratio = min(aspect_ratio, height_ratio)

        new_width = round(img.width * ratio)
        new_height = round(img.height * ratio)

        img_scaled = img.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))
        mask_scaled = mask.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))

        left_edge, top_edge = self.calculate_fill_position(target_width_cn, target_height_cn, new_width, new_height, fixed_direction)

        need_pad_left_edge = left_edge > 0
        need_pad_right_edge = left_edge + new_width < target_width_cn
        need_pad_top_edge = top_edge > 0
        need_pad_bottom_edge = top_edge + new_height < target_height_cn

        fill_color = self.calculate_border_color(img_scaled, need_pad_left_edge, need_pad_right_edge, need_pad_top_edge, need_pad_bottom_edge)

        new_img = Image.new("RGB", (target_width_cn, target_height_cn), color=fill_color)
        new_mask = Image.new("L", (target_width_cn, target_height_cn), color=0)

        new_img.paste(img_scaled, (left_edge, top_edge))
        new_mask.paste(mask_scaled, (left_edge, top_edge))

        return new_img, new_mask

    def calculate_border_color(self, img, need_pad_left_edge, need_pad_right_edge, need_pad_top_edge, need_pad_bottom_edge):
        """Calculate Border Color, Average Edge Color of Fill Side"""
        img_array = np.array(img)
        height, width, _ = img_array.shape

        # Collect edge pixels, convert to native Python int using tolist() to avoid uint8 overflow
        edge_pixels = []

        if need_pad_left_edge:
            edge_pixels.extend([tuple(row) for row in img_array[:, 0, :].tolist()])
        if need_pad_right_edge:
            edge_pixels.extend([tuple(row) for row in img_array[:, -1, :].tolist()])
        if need_pad_top_edge:
            edge_pixels.extend([tuple(row) for row in img_array[0, :, :].tolist()])
        if need_pad_bottom_edge:
            edge_pixels.extend([tuple(row) for row in img_array[-1, :, :].tolist()])

        if not edge_pixels:
            return "#ffffff"

        # calculate_main_color (remove outliers)
        primary_color = self.calculate_main_color(edge_pixels)

        return "#{:02x}{:02x}{:02x}".format(primary_color[0], primary_color[1], primary_color[2])

    def calculate_main_color(self, rgb_pixels):
        """Calculate Dominant Color, Remove Outliers"""
        if not rgb_pixels:
            return (255, 255, 255)

        # Calculate the frequency of occurrence for each color
        color_count = Counter(rgb_pixels)

        # Take the top 20% of colors with highest frequency
        primary_color_count = max(1, len(color_count) // 5)
        primary_color_list = color_count.most_common(primary_color_count)

        # Calculate the weighted average of these main colors (rgb_pixels has been converted to Python int via tolist, no risk of overflow)
        r_sum, g_sum, b_sum = 0, 0, 0
        total_weight = 0

        for (r, g, b), count in primary_color_list:
            r_sum += r * count
            g_sum += g * count
            b_sum += b * count
            total_weight += count

        if total_weight == 0:
            return (255, 255, 255)

        return (
            int(r_sum / total_weight),
            int(g_sum / total_weight),
            int(b_sum / total_weight)
        )

    def edge_pixel_padding(self, img, mask, target_width_cn, target_height_cn, interpolation_method, fixed_direction):
        aspect_ratio = target_width_cn / img.width
        height_ratio = target_height_cn / img.height
        ratio = min(aspect_ratio, height_ratio)

        new_width = round(img.width * ratio)
        new_height = round(img.height * ratio)

        img_scaled = img.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))
        mask_scaled = mask.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))

        left_edge, top_edge = self.calculate_fill_position(target_width_cn, target_height_cn, new_width, new_height, fixed_direction)

        new_img = Image.new("RGB", (target_width_cn, target_height_cn))
        new_mask = Image.new("L", (target_width_cn, target_height_cn), color=0)

        new_img.paste(img_scaled, (left_edge, top_edge))
        new_mask.paste(mask_scaled, (left_edge, top_edge))

        new_img = self.expand_edge_px(new_img, left_edge, top_edge, new_width, new_height)

        return new_img, new_mask

    def expand_edge_px(self, img, left_edge, top_edge, image_width, image_height):
        """Expand Edge Pixels, Extending Each Edge Pixel Outward"""
        img_array = np.array(img)
        target_height_cn, target_width_cn, _ = img_array.shape

        extended_img = img_array.copy()

        # Expand left edge
        if left_edge > 0:
            for x in range(left_edge):
                for y in range(top_edge, top_edge + image_height):
                    if y < target_height_cn:
                        extended_img[y, x] = img_array[y, left_edge]

        # Expand right edge
        right_side = left_edge + image_width
        if right_side < target_width_cn:
            for x in range(right_side, target_width_cn):
                for y in range(top_edge, top_edge + image_height):
                    if y < target_height_cn:
                        extended_img[y, x] = img_array[y, right_side - 1]

        # Expand top edge
        if top_edge > 0:
            for y in range(top_edge):
                for x in range(left_edge, left_edge + image_width):
                    if x < target_width_cn:
                        extended_img[y, x] = img_array[top_edge, x]

        # Expand bottom edge
        bottom_edge = top_edge + image_height
        if bottom_edge < target_height_cn:
            for y in range(bottom_edge, target_height_cn):
                for x in range(left_edge, left_edge + image_width):
                    if x < target_width_cn:
                        extended_img[y, x] = img_array[bottom_edge - 1, x]

        return Image.fromarray(extended_img)

    def total_pixels_ratio(self, img, mask, target_width_cn, target_height_cn, interpolation_method, divisor):
        """
        Total pixels proportional scaling mode (only effective in custom width/height mode)
        The total pixels of the scaled image width*height are close to the user-defined width*height total pixels
        Maintain original aspect ratio, no stretching or padding
        When divisor>0: take the nearest multiple of the divisor, maintain aspect ratio without distortion via cropping
        """
        original_width, original_height = img.size
        original_ratio = original_width / original_height
        target_total_pixels = target_width_cn * target_height_cn

        # Calculate target size maintaining original aspect ratio
        new_height = int(math.sqrt(target_total_pixels / original_ratio))
        new_width = int(new_height * original_ratio)

        # Check if calculated total pixels are close to target total pixels
        calculate_total_pixels = new_width * new_height

        # If calculated total pixels differs significantly from target total pixels, try adjusting
        if abs(calculate_total_pixels - target_total_pixels) > target_total_pixels * 0.1:
            candidate_size = []
            for h_offset in [-1, 0, 1]:
                candidate_height = new_height + h_offset
                if candidate_height <= 0:
                    continue
                candidate_width = int(candidate_height * original_ratio)
                if candidate_width <= 0:
                    continue
                candidate_total_px = candidate_width * candidate_height
                candidate_size.append((candidate_width, candidate_height, abs(candidate_total_px - target_total_pixels)))

            candidate_size.sort(key=lambda x: x[2])
            new_width, new_height, _ = candidate_size[0]

        # Integer division handling: take nearest multiple, maintain aspect ratio via cropping
        if divisor > 1:
            new_width = max(divisor, int(math.floor(new_width / divisor + 0.5)) * divisor)
            new_height = max(divisor, int(math.floor(new_height / divisor + 0.5)) * divisor)

            # Scale cover target area proportionally (use larger ratio to ensure full coverage)
            aspect_ratio = new_width / original_width
            height_ratio = new_height / original_height
            cover_ratio = max(aspect_ratio, height_ratio)

            scale_width_cn = round(original_width * cover_ratio)
            scale_height_cn = round(original_height * cover_ratio)
            # Ensure coverage is not less than target
            scale_width_cn = max(scale_width_cn, new_width)
            scale_height_cn = max(scale_height_cn, new_height)

            img_scaled = img.resize((scale_width_cn, scale_height_cn), self.get_interpolation_method(interpolation_method))
            mask_scaled = mask.resize((scale_width_cn, scale_height_cn), self.get_interpolation_method(interpolation_method))

            # Center crop to target divisible size
            left_edge = (scale_width_cn - new_width) // 2
            top_edge = (scale_height_cn - new_height) // 2
            right_side = left_edge + new_width
            bottom_edge = top_edge + new_height

            left_edge = max(0, left_edge)
            top_edge = max(0, top_edge)
            right_side = min(scale_width_cn, right_side)
            bottom_edge = min(scale_height_cn, bottom_edge)

            img_scaled = img_scaled.crop((left_edge, top_edge, right_side, bottom_edge))
            mask_scaled = mask_scaled.crop((left_edge, top_edge, right_side, bottom_edge))

            # Final ensure correct size
            if img_scaled.size != (new_width, new_height):
                img_scaled = img_scaled.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))
                mask_scaled = mask_scaled.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))
        else:
            # Do not apply integer division, keep original logic
            aspect_ratio = new_width / original_width
            height_ratio = new_height / original_height
            ratio = min(aspect_ratio, height_ratio)

            scale_width_cn = round(original_width * ratio)
            scale_height_cn = round(original_height * ratio)

            img_scaled = img.resize((scale_width_cn, scale_height_cn), self.get_interpolation_method(interpolation_method))
            mask_scaled = mask.resize((scale_width_cn, scale_height_cn), self.get_interpolation_method(interpolation_method))

            if scale_width_cn != new_width or scale_height_cn != new_height:
                left_edge = (scale_width_cn - new_width) // 2
                top_edge = (scale_height_cn - new_height) // 2
                right_side = left_edge + new_width
                bottom_edge = top_edge + new_height

                left_edge = max(0, left_edge)
                top_edge = max(0, top_edge)
                right_side = min(scale_width_cn, right_side)
                bottom_edge = min(scale_height_cn, bottom_edge)

                img_scaled = img_scaled.crop((left_edge, top_edge, right_side, bottom_edge))
                mask_scaled = mask_scaled.crop((left_edge, top_edge, right_side, bottom_edge))

            if img_scaled.size != (new_width, new_height):
                img_scaled = img_scaled.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))
                mask_scaled = mask_scaled.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))

        return img_scaled, mask_scaled, new_width, new_height

    def get_interpolation_method(self, interpolation_name):
        interpolation_map = {
            "bilinear": Image.BILINEAR,
            "bicubic": Image.BICUBIC,
            "nearest_exact": Image.NEAREST,
            "Lanczos": Image.LANCZOS,
            "area": Image.BOX
        }
        return interpolation_map.get(interpolation_name, Image.LANCZOS)

    def tensor2pil(self, image):
        """Convert batch and single image tensors to PIL"""
        if len(image.shape) == 4:
            image = image[0]
        image_np = image.cpu().numpy()
        image_np = np.clip(255. * image_np, 0, 255).astype(np.uint8)
        return Image.fromarray(image_np)

    def tensor2mask(self, mask):
        """Convert batch and single mask tensors to PIL"""
        if len(mask.shape) == 3:
            mask = mask[0]
        elif len(mask.shape) == 4:
            mask = mask[0, 0] if mask.shape[1] == 1 else mask[0]
        mask_np = mask.cpu().numpy()
        mask_np = np.clip(255. * mask_np, 0, 255).astype(np.uint8)
        return Image.fromarray(mask_np, mode='L')

    def pil2tensor(self, image):
        """PIL Image to Tensor Conversion"""
        image_np = np.array(image).astype(np.float32) / 255.0
        return torch.from_numpy(image_np).unsqueeze(0)

    def pil2mask(self, image):
        """PIL Mask to Tensor Conversion"""
        image_np = np.array(image.convert("L")).astype(np.float32) / 255.0
        return torch.from_numpy(image_np).unsqueeze(0)


class long_short_side:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "image": ("IMAGE",),
                "width": ("INT", {"forceInput": True}),
                "height": ("INT", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("INT", "INT", "FLOAT")
    RETURN_NAMES = ("long_edge", "short_edge", "Ratio")
    FUNCTION = "calculate"
    CATEGORY = "💧 Goohai Toolbox/Image"

    @staticmethod
    def _safe_int(value):
        try:
            if hasattr(value, "item"):
                value = value.item()
            return max(0, int(value))
        except (TypeError, ValueError, OverflowError, RuntimeError):
            return None

    def calculate(self, image=None, width=None, height=None):
        try:
            image_width = image_height = None
            single_value_input = False
            if image is not None:
                try:
                    shape = tuple(image.shape)
                    if len(shape) >= 3:
                        image_height = self._safe_int(shape[-3])
                        image_width = self._safe_int(shape[-2])
                except (AttributeError, TypeError, ValueError, IndexError):
                    pass

            if image_width is not None and image_height is not None:
                final_width, final_height = image_width, image_height
            else:
                input_width = self._safe_int(width)
                input_height = self._safe_int(height)
                if input_width is None and input_height is None:
                    final_width = final_height = 0
                elif input_width is None:
                    final_width = final_height = input_height
                    single_value_input = True
                elif input_height is None:
                    final_width = final_height = input_width
                    single_value_input = True
                elif input_width == 0 and input_height > 0:
                    final_width = final_height = input_height
                    single_value_input = True
                elif input_height == 0 and input_width > 0:
                    final_width = final_height = input_width
                    single_value_input = True
                else:
                    final_width, final_height = input_width, input_height

            long_side = max(final_width, final_height)
            short_side = min(final_width, final_height)
            ratio_value = float(final_width / final_height) if final_height and not single_value_input else 0.0
            return (int(long_side), int(short_side), ratio_value)
        except Exception:
            # When the node acts as a fallback for dimensions, any anomaly returns stable zero values.
            return (0, 0, 0.0)


NODE_CLASS_MAPPINGS = {
    "图像缩放V2_孤海": image_scale_v2_guhai,
    "长边短边": long_short_side,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "图像缩放V2_孤海": "Image scaling V2 Goohai",
    "长边短边": "Long side short side",
}
