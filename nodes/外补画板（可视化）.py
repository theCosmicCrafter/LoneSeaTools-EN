"""Visualize padding canvas: independently processes image, mask, and final output size."""
import json
import math

import torch
import torch.nn.functional as F
from PIL import ImageColor


def _nearest(value):
    return math.floor(value + 0.5)


def _limit_crops(width, height, pads):
    pads = list(pads)
    for first, second, size in ((0, 1, width), (2, 3, height)):
        a, b = max(0, -pads[first]), max(0, -pads[second])
        budget = size - math.ceil(size * 0.1)
        if a + b > budget:
            cropped_first = _nearest(budget * a / (a + b))
            if a:
                pads[first] = -cropped_first
            if b:
                pads[second] = -(budget - cropped_first)
    return pads


def _output_geometry(width, height, pads, maximum, multiple):
    """Consistent with frontend outputGeometry; crops only the padded area if padding exists."""
    total_w = width + pads[0] + pads[1]
    total_h = height + pads[2] + pads[3]
    scale = min(1, maximum / max(total_w, total_h)) if maximum > 0 else 1
    horizontal = pads[0] + pads[1] > 0
    vertical = pads[2] + pads[3] > 0
    if multiple > 0 and horizontal != vertical:
        # For axes without external padding, take integer values via unified scaling; for the other axis, only adjust the external padding color block.
        base = total_h if horizontal else total_w
        target = max(multiple, _nearest(base * scale / multiple) * multiple)
        if maximum > 0 and target / base * max(total_w, total_h) > maximum:
            target = math.floor(base * scale / multiple) * multiple
        if target > 0:
            scale = target / base
    elif multiple > 0 and not horizontal and not vertical:
        scale = max(scale, multiple / min(total_w, total_h))
    scaled_w = max(1, _nearest(total_w * scale))
    scaled_h = max(1, _nearest(total_h * scale))
    adjustments = [0, 0, 0, 0]
    if multiple > 0:
        for first, second, total, original in ((0, 1, scaled_w, total_w), (2, 3, scaled_h, total_h)):
            pad_total = pads[first] + pads[second]
            if not pad_total:
                if not horizontal and not vertical:
                    delta = max(multiple, math.floor(total / multiple) * multiple) - total
                    adjustments[first] = -((-delta) // 2)
                    adjustments[second] = delta - adjustments[first]
                continue
            # Calculate safe crop amount using actual integer scaled dimensions to ensure no overlap with original image.
            safe_first = math.floor(pads[first] * total / original)
            safe_second = math.floor(pads[second] * total / original)
            minimum = math.ceil((total - safe_first - safe_second) / multiple) * multiple
            target = max(multiple, minimum, _nearest(total / multiple) * multiple)
            delta = target - total
            amount = _nearest(abs(delta) * pads[first] / pad_total)
            if delta < 0:
                amount = max(abs(delta) - safe_second, min(safe_first, amount))
            adjustments[first] = -amount if delta < 0 else amount
            adjustments[second] = delta - adjustments[first]
    return {
        "scaled_w": scaled_w, "scaled_h": scaled_h,
        "width": scaled_w + adjustments[0] + adjustments[1],
        "height": scaled_h + adjustments[2] + adjustments[3],
        "adjustments": adjustments,
    }


class guhai_outer_fill_vis:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "unit": (["px", "percent"], {"default": "percent"}),
                "left": ("INT", {"default": 0, "min": -3000, "max": 3000}),
                "right": ("INT", {"default": 0, "min": -3000, "max": 3000}),
                "top": ("INT", {"default": 0, "min": -3000, "max": 3000}),
                "bottom": ("INT", {"default": 0, "min": -3000, "max": 3000}),
                "maximum_output_long_edge": ("INT", {"default": 0, "min": 0, "max": 8192, "step": 128}),
                "divisor": ([0, 8, 16, 32, 64], {"default": 0}),
                "pad_color": ("GHCOLOR", {"default": "#808080"}),
            },
            "optional": {
                "mask": ("MASK",),
                "gh_visual_ratio": ("STRING", {"default": "Free ratio", "socketless": True}),
                "gh_visual_layout": ("STRING", {"default": "", "socketless": True}),
            },
        }

    RETURN_TYPES = ("IMAGE", "MASK", "BOOLEAN")
    RETURN_NAMES = ("image", "mask", "pad_exists")
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Image"

    def process(self, image, unit, left, right, top, bottom, max_output_long_edge, divisor,
           mask=None, outer_fill_color="#808080", gh_visual_ratio="Free ratio", gh_visual_layout=""):
        batch, height, width, channels = image.shape
        raw = [left, right, top, bottom]
        translated = False
        pads = [int(value * (width if index < 2 else height) / 100)
                if unit == "percent" else int(value)
                for index, value in enumerate(raw)]
        try:
            layout = json.loads(gh_visual_layout)
            exact = layout["pads"]
            if (layout["signature"] == [width, height, unit, *raw]
                    and len(exact) == 4
                    and all(isinstance(v, (int, float)) and math.isfinite(v) for v in exact)):
                pads = [_nearest(v) for v in exact]
                translated = layout.get("translated") is True and width + pads[0] + pads[1] > 0 and height + pads[2] + pads[3] > 0
        except (ValueError, TypeError, KeyError):
            pass
        if not translated:
            pads = _limit_crops(width, height, pads)
        ratios = {"1:1", "2:3", "3:2", "3:4", "4:3", "5:7", "9:16", "16:9", "21:9", "1:2", "2:1"}
        if not translated and (gh_visual_ratio in ratios or gh_visual_ratio == "original_ratio"):
            rw, rh = (width, height) if gh_visual_ratio == "original_ratio" else map(int, gh_visual_ratio.split(":"))
            common = math.gcd(rw, rh)
            rw, rh = rw // common, rh // common
            factor = max((width + pads[0] + pads[1]) / rw,
                         (height + pads[2] + pads[3]) / rh)
            if gh_visual_ratio != "original_ratio":
                factor = math.ceil(factor)
            for start, end, total in ((0, 1, _nearest(rw * factor) - width), (2, 3, _nearest(rh * factor) - height)):
                first_crop, second_crop = min(0, pads[start]), min(0, pads[end])
                old_total = max(0, pads[start]) + max(0, pads[end])
                extra = total - first_crop - second_crop
                first = first_crop + (_nearest(extra * max(0, pads[start]) / old_total) if old_total else extra // 2)
                pads[start], pads[end] = first, total - first

        total_w, total_h = width + pads[0] + pads[1], height + pads[2] + pads[3]
        source_x = min(width, max(0, -pads[0]))
        source_y = min(height, max(0, -pads[2]))
        end_x = min(width, max(0, total_w - pads[0]))
        end_y = min(height, max(0, total_h - pads[2]))
        source_image = image[:, source_y:end_y, source_x:end_x]
        cropped_h, cropped_w = source_image.shape[1:3]
        left, top = min(total_w, max(0, pads[0])), min(total_h, max(0, pads[2]))
        pads = [left, total_w - left - cropped_w, top, total_h - top - cropped_h]
        geometry = _output_geometry(cropped_w, cropped_h, pads, max_output_long_edge, divisor)
        left, right, top, bottom = pads
        color = image.new_ones(channels)
        color[:min(3, channels)] = image.new_tensor(ImageColor.getrgb(outer_fill_color)[:min(3, channels)]) / 255
        image = color.expand(batch, cropped_h + top + bottom, cropped_w + left + right, channels).clone()
        if mask is None:
            source_mask = image.new_zeros((batch, height, width))
        else:
            source_mask = mask.to(device=image.device, dtype=image.dtype)
            if source_mask.ndim == 2:
                source_mask = source_mask.unsqueeze(0)
            if source_mask.shape[-2:] != (height, width):
                source_mask = F.interpolate(source_mask.unsqueeze(1), size=(height, width),
                                            mode="bilinear", align_corners=False).squeeze(1)
            indices = torch.arange(batch, device=image.device).clamp(max=source_mask.shape[0] - 1)
            source_mask = source_mask[indices]
        source_mask = source_mask[:, source_y:end_y, source_x:end_x]
        image[:, top:top + cropped_h, left:left + cropped_w] = (source_image if mask is None else torch.lerp(
            source_image, color, source_mask.clamp(0, 1).unsqueeze(-1)))
        mask = image.new_ones((batch, cropped_h + top + bottom, cropped_w + left + right))
        mask[:, top:top + cropped_h, left:left + cropped_w] = source_mask

        size = (geometry["scaled_h"], geometry["scaled_w"])
        if image.shape[1:3] != size:
            image = F.interpolate(image.movedim(-1, 1), size=size, mode="bilinear",
                                  align_corners=False, antialias=True).movedim(1, -1)
            mask = F.interpolate(mask.unsqueeze(1), size=size, mode="bilinear",
                                 align_corners=False, antialias=True).squeeze(1)
        left, right, top, bottom = geometry["adjustments"]
        image = image[:, max(0, -top):size[0] - max(0, -bottom), max(0, -left):size[1] - max(0, -right)]
        mask = mask[:, max(0, -top):size[0] - max(0, -bottom), max(0, -left):size[1] - max(0, -right)]
        if any(value > 0 for value in (left, right, top, bottom)):
            output = color.expand(batch, geometry["height"], geometry["width"], channels).clone()
            output_mask = mask.new_ones((batch, geometry["height"], geometry["width"]))
            x, y = max(0, left), max(0, top)
            output[:, y:y + image.shape[1], x:x + image.shape[2]] = image
            output_mask[:, y:y + mask.shape[1], x:x + mask.shape[2]] = mask
            image, mask = output, output_mask
        return image, mask, any(pads)


NODE_CLASS_MAPPINGS = {"孤海外补画板可视化": guhai_outer_fill_vis}
NODE_DISPLAY_NAME_MAPPINGS = {"孤海外补画板可视化": "External fill canvas (visualization)"}
