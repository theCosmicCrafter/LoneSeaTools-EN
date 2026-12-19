import torch
import numpy as np
from PIL import Image
import os
from server import PromptServer
from aiohttp import web


class MarriageRegistrationCloth:
    """Node for Selecting Marriage Registration Photo Attire — Goohai"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "clothing_index": ("INT", {
                    "default": 1,
                    "min": 0,
                    "max": 512,
                    "step": 1,
                    "display": "number",
                }),
            },
            "hidden": {
                "cloth_name": "STRING",
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "execute"
    CATEGORY = "💧 Goohai Toolbox/ID Photo"

    # ── Paths and File List ──────────────────────────────
    @classmethod
    def _image_dir(cls):
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "image", "marriage registration"
        )

    @classmethod
    def _image_files(cls):
        d = cls._image_dir()
        if not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
            return []
        return sorted(
            f for f in os.listdir(d)
            if f.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.webp'))
        )

    # ── Execution ────────────────────────────────────────
    def execute(self, clothing_index, cloth_name=""):
        files = self._image_files()


        if clothing_index == 0:
            # Create solid color image
            img = Image.new('RGB', (1024, 512), '#6c1e27')
            arr = np.array(img, dtype=np.float32) / 255.0
            return (torch.from_numpy(arr).unsqueeze(0),)

        if not files:
            # If no image files, also return solid color image
            img = Image.new('RGB', (1024, 512), '#6c1e27')
            arr = np.array(img, dtype=np.float32) / 255.0
            return (torch.from_numpy(arr).unsqueeze(0),)

        # Normal case: process valid clothing index
        idx = max(0, min(clothing_index - 1, len(files) - 1))
        
        # If cloth_name exists and is in files, prioritize using cloth_name
        if cloth_name and cloth_name in files:
            idx = files.index(cloth_name)

        path = os.path.join(self._image_dir(), files[idx])
        img = Image.open(path).convert("RGB")
        if img.size != (1024, 512):
            img = img.resize((1024, 512), Image.LANCZOS)

        arr = np.array(img, dtype=np.float32) / 255.0
        return (torch.from_numpy(arr).unsqueeze(0),)


# ═══════════════════ API Routes ═══════════════════════
@PromptServer.instance.routes.get("/marriage_registration/list")
async def _api_list(request):
    return web.json_response({
        "images": MarriageRegistrationCloth._image_files()
    })


@PromptServer.instance.routes.get("/marriage_registration/image")
async def _api_image(request):
    name = os.path.basename(request.query.get("name", ""))
    if not name:
        return web.Response(status=400, text="missing name")
    p = os.path.join(MarriageRegistrationCloth._image_dir(), name)
    if not os.path.isfile(p):
        return web.Response(status=404, text="not found")
    return web.FileResponse(p)


# ═══════════════════ Registration ═══════════════════════════
NODE_CLASS_MAPPINGS = {
    "结婚登记照服装_孤海": MarriageRegistrationCloth,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "结婚登记照服装_孤海": "Marriage Registration Photo Attire Goohai",
}
