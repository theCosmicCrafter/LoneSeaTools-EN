import torch
try:
    from comfy_execution.graph import ExecutionBlocker
except Exception:
    ExecutionBlocker = ()


class AnyType(str):
    def __ne__(self, value):
        return False

    def __eq__(self, value):
        return True

    def __str__(self):
        return "*"


ANY = AnyType("*")
MASK_VISIBLE_THRESHOLD = 0.02


class GoohaiAnyExists:
    """Detect whether an Any input exists, providing a lightweight placeholder for empty values."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "optional": {"Any": (ANY,)},
            "hidden": {"gh_input_type": ("STRING", {"default": "ANY"})},
        }

    RETURN_TYPES = (ANY, "BOOLEAN")
    RETURN_NAMES = ("Any", "boolean")
    FUNCTION = "check"
    CATEGORY = "💧Goohai Toolbox/Logic"

    @classmethod
    def VALIDATE_INPUTS(cls, input_types):
        return True

    @staticmethod
    def _is_black_tensor(value):
        try:
            return hasattr(value, "numel") and value.numel() > 0 and not bool(torch.any(value != 0).item())
        except Exception:
            return False

    @staticmethod
    def _clean_mask_tensor(value):
        """Remove near-black mask noise that is not visually distinguishable."""
        if not torch.is_tensor(value) or value.numel() == 0:
            return value
        return torch.where(value > MASK_VISIBLE_THRESHOLD, value, torch.zeros_like(value))

    @classmethod
    def _is_empty(cls, value, input_type):
        if value is None or (ExecutionBlocker and isinstance(value, ExecutionBlocker)):
            return True
        if input_type == "MASK":
            # A pure-black or near-invisible-residual MASK counts as empty.
            return cls._is_black_tensor(value)
        if input_type == "LATENT" and isinstance(value, dict) and "samples" in value:
            return cls._is_black_tensor(value.get("samples"))
        if isinstance(value, str):
            return value == ""
        if isinstance(value, (list, tuple, dict, set)):
            return len(value) == 0
        return False  # both 0 and False are valid content

    @staticmethod
    def _placeholder(input_type):
        t = str(input_type or "ANY").upper()
        if t == "IMAGE":
            return torch.zeros((1, 64, 64, 3), dtype=torch.float32)
        if t == "MASK":
            return torch.zeros((1, 64, 64), dtype=torch.float32)
        if t == "STRING":
            return ""
        if t in ("INT", "INTEGER"):
            return 0
        if t in ("FLOAT", "DOUBLE"):
            return 0.0
        if t == "BOOLEAN":
            return False
        if t == "LATENT":
            return {"samples": torch.zeros((1, 4, 1, 1), dtype=torch.float32)}
        if t in ("CONDITIONING", "CONDITION"):
            return []
        # MODEL / CLIP / VAE and unknown complex types cannot be fabricated.
        return None

    @staticmethod
    def _runtime_type(value, declared_type):
        t = str(declared_type or "ANY").upper()
        if t not in ("ANY", "*") or value is None:
            return "ANY" if t == "*" else t
        if torch.is_tensor(value):
            if value.ndim >= 4 and value.shape[-1] in (1, 3, 4):
                return "IMAGE"
            if value.ndim in (2, 3):
                return "MASK"
        if isinstance(value, dict) and "samples" in value:
            return "LATENT"
        if isinstance(value, bool):
            return "BOOLEAN"
        if isinstance(value, int):
            return "INT"
        if isinstance(value, float):
            return "FLOAT"
        if isinstance(value, str):
            return "STRING"
        return "ANY"

    def check(self, Any=None, gh_input_type="ANY", **kwargs):
        # The frontend may localize slot display names (e.g. image/mask); ComfyUI
        # uses that name as the execution param name, so dynamic names are handled.
        if Any is None and kwargs:
            for key, value in kwargs.items():
                if key != "gh_input_type":
                    Any = value
                    if str(gh_input_type).upper() == "ANY":
                        gh_input_type = {
                            "image": "IMAGE", "mask": "MASK", "audio": "AUDIO",
                            "video": "VIDEO", "model": "MODEL", "CLIP": "CLIP",
                            "VAE": "VAE", "STRING": "STRING", "CONDITIONING": "CONDITIONING",
                            "Latent": "LATENT", "int": "INT", "float": "FLOAT",
                            "BOOLEAN": "BOOLEAN", "ANY": "ANY",
                        }.get(key, key)
                    break
        input_type = self._runtime_type(Any, gh_input_type)
        if input_type == "MASK":
            # Qwen Image 2.1 RGBA outputs can reload as masks containing tiny
            # alpha residuals (for example 1/255 to 3/255). Remove values that
            # still look black in a mask preview before testing or forwarding.
            Any = self._clean_mask_tensor(Any)
        empty = self._is_empty(Any, input_type)
        if not empty:
            return (Any, True)
        # Empty MASK keeps the cleaned original-size object; None gets a 64x64 black mask.
        if input_type == "MASK" and Any is not None:
            return (Any, False)
        if Any is None and input_type == "ANY":
            return (None, False)
        return (self._placeholder(input_type), False)


class GoohaiRouteBlocker:
    """Pass through, emit null, or silently block an Any-typed line by toggle."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "block": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "label_on": "Block",
                        "label_off": "Pass",
                    },
                ),
                "block_mode": (
                    ["output null only", "interrupt downstream"],
                    {"default": "output null only"},
                ),
            },
            "optional": {
                "any": (ANY,),
            }
        }

    RETURN_TYPES = (ANY,)
    RETURN_NAMES = ("any",)
    FUNCTION = "route"
    CATEGORY = "💧Goohai Toolbox/Logic"

    @classmethod
    def VALIDATE_INPUTS(cls, input_types):
        return True

    @staticmethod
    def route(any=None, block=False, block_mode="output null only"):
        if not block:
            return (any,)
        # Plain None output: downstream still runs and handles the null itself.
        if block_mode == "output null only":
            return (None,)
        # Native ComfyUI silent block, equivalent to Ctrl+M muting downstream.
        if isinstance(ExecutionBlocker, type):
            return (ExecutionBlocker(None),)
        return (None,)


NODE_CLASS_MAPPINGS = {
    "GoohaiAnyExists": GoohaiAnyExists,
    "GoohaiRouteBlocker": GoohaiRouteBlocker,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "GoohaiAnyExists": "Universal Any-Exists (GH)",
    "GoohaiRouteBlocker": "Route Blocker",
}
