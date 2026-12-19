import math


class GoohaiRatioAndResolution:
    """Calculate output image size based on target ratio and mode."""

    RATIO_OPTIONS = [
        "original_ratio",
        "1:1",
        "2:3",
        "3:2",
        "3:4",
        "4:3",
        "5:7",
        "9:16",
        "16:9",
        "21:9",
        "1:2",
        "2:1",
        "custom_w_h",
    ]

    MODE_OPTIONS = [
        "fix_long_edge",
        "fix_short_edge",
        "fixed_width",
        "fixed_height",
        "total_pixels",
        "Long Edge (Range)",
    ]

    RATIO_VALUES = {
        "1:1": (1.0, 1.0),
        "2:3": (2.0, 3.0),
        "3:2": (3.0, 2.0),
        "3:4": (3.0, 4.0),
        "4:3": (4.0, 3.0),
        "5:7": (5.0, 7.0),
        "9:16": (9.0, 16.0),
        "16:9": (16.0, 9.0),
        "21:9": (21.0, 9.0),
        "1:2": (1.0, 2.0),
        "2:1": (2.0, 1.0),
    }

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "aspect_ratio": (cls.RATIO_OPTIONS, {"default": "original_ratio"}),
                "mode": (cls.MODE_OPTIONS, {"default": "fix_long_edge"}),
                "fixed_edge_pixels": ("INT", {"default": 1024, "min": 8, "max": 10240, "step": 1}),
                "megapixels": ("FLOAT", {"default": 2.0, "min": 0.2, "max": 50.0, "step": 0.1}),
                "min_long_edge": ("INT", {"default": 512, "min": 8, "max": 10240, "step": 1}),
                "max_long_edge": ("INT", {"default": 2048, "min": 8, "max": 10240, "step": 1}),
                "custom_width": ("INT", {"default": 1024, "min": 8, "max": 10240, "step": 1}),
                "custom_height": ("INT", {"default": 1024, "min": 8, "max": 10240, "step": 1}),
                "round_up_by_multiple": ("INT", {"default": 16, "min": 0, "max": 1024, "step": 1}),
            },
            "optional": {
                "image": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("STRING", "INT", "INT")
    RETURN_NAMES = ("aspect_ratio", "width", "height")
    FUNCTION = "calculate"
    CATEGORY = "💧 Goohai Toolbox/Image"

    @staticmethod
    def _image_size(image):
        """Read the last valid image size of ComfyUI IMAGE."""
        if image is None:
            return 1, 1

        try:
            shape = tuple(image.shape)
        except AttributeError:
            return 1, 1

        # ComfyUI IMAGE is usually [batch, height, width, channels].
        if len(shape) >= 3:
            height = int(shape[-3])
            width = int(shape[-2])
            if width > 0 and height > 0:
                return width, height
        return 1, 1

    @staticmethod
    def _round_to_multiple(value, multiple):
        value = max(1.0, float(value))
        multiple = int(multiple)
        if multiple <= 0:
            return max(1, int(round(value)))

        # Keep size valid: if target value is less than one multiple, still output one multiple, not 0.
        return max(multiple, int(round(value / multiple)) * multiple)

    @staticmethod
    def _round_to_multiple(value, multiple):
        value = max(1.0, float(value))
        multiple = int(multiple)
        if multiple <= 0:
            return max(1, int(round(value)))
        return max(multiple, int(round(value / multiple)) * multiple)

    @classmethod
    def _ratio(cls, ratio, image):
        if ratio == "original_ratio":
            original_width, original_height = cls._image_size(image)
            return float(original_width), float(original_height)
        if ratio == "custom_w_h":
            return None
        return cls.RATIO_VALUES.get(ratio, (1.0, 1.0))

    @staticmethod
    def _simplest_ratio(width, height):
        """Return simplest integer ratio string based on final integer width and height."""
        width = max(1, int(width))
        height = max(1, int(height))
        divisor = math.gcd(width, height)
        return f"{width // divisor}:{height // divisor}"

    def calculate(
        self,
        ratio,
        mode,
        fixed_edge_px,
        megapixels,
        min_long_side,
        max_long_side,
        custom_width_cn2,
        custom_height_cn2,
        multiplier_rounded,
        image=None,
    ):
        if ratio == "custom_w_h":
            width = float(custom_width_cn2)
            height = float(custom_height_cn2)
        else:
            ratio_width, ratio_height = self._ratio(ratio, image)
            ratio_width = max(1.0, float(ratio_width))
            ratio_height = max(1.0, float(ratio_height))

            if mode == "Long Edge (Range)" and ratio != "custom_w_h":
                original_width, original_height = self._image_size(image)
                original_long_side = max(1536, original_width, original_height) if (original_width <= 1 or original_height <= 1) else max(original_width, original_height)
                min_long_edge = max(8, int(min_long_side))
                max_long_edge = max(8, int(max_long_side))
                if min_long_edge > max_long_edge:
                    min_long_edge, max_long_edge = max_long_edge, min_long_edge
                target_long_side = min(max(original_long_side, min_long_edge), max_long_edge)
                scale = float(target_long_side) / max(ratio_width, ratio_height)
                width, height = ratio_width * scale, ratio_height * scale
            elif mode == "fix_long_edge":
                scale = float(fixed_edge_px) / max(ratio_width, ratio_height)
                width, height = ratio_width * scale, ratio_height * scale
            elif mode == "fix_short_edge":
                scale = float(fixed_edge_px) / min(ratio_width, ratio_height)
                width, height = ratio_width * scale, ratio_height * scale
            elif mode == "fixed_width":
                width = float(fixed_edge_px)
                height = width * ratio_height / ratio_width
            elif mode == "fixed_height":
                height = float(fixed_edge_px)
                width = height * ratio_width / ratio_height
            elif mode == "total_pixels":
                # Consistent with ComfyUI official Resolution Selector: MP by 1024²
                # Calculate the target area, then round each side to the nearest multiple by a factor.
                area = max(0.2, float(megapixels)) * 1024.0 * 1024.0
                scale = math.sqrt(area / (ratio_width * ratio_height))
                width, height = ratio_width * scale, ratio_height * scale
            else:
                # Fault tolerance: unknown mode handled as fixed long edge.
                scale = float(fixed_edge_px) / max(ratio_width, ratio_height)
                width, height = ratio_width * scale, ratio_height * scale

        if mode == "total_pixels" and ratio != "custom_w_h":
            final_width = self._round_to_multiple(width, multiplier_rounded)
            final_height = self._round_to_multiple(height, multiplier_rounded)
        else:
            final_width = self._round_to_multiple(width, multiplier_rounded)
            final_height = self._round_to_multiple(height, multiplier_rounded)
        if ratio in ("original_ratio", "custom_w_h"):
            output_ratio = self._simplest_ratio(final_width, final_height)
        else:
            output_ratio = str(ratio)
        final_ratio = round(float(final_width) / float(final_height), 10)
        # Pass actual backend results back to frontend node via UI execution event,
        # This way, when passing through other image nodes and dimensions cannot be read before execution,
        # Real final width and height can still be displayed after execution.
        return {
            "result": (output_ratio, final_width, final_height),
            "ui": {
                "ratio_resolution": [{
                    "width": final_width,
                    "height": final_height,
                    "ratio": final_ratio,
                    "ratio_string": output_ratio,
                }]
            },
        }


NODE_CLASS_MAPPINGS = {
    "GoohaiRatioAndResolution": GoohaiRatioAndResolution,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GoohaiRatioAndResolution": "Aspect Ratio & Resolution",
}
