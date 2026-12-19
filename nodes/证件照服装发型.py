import os
import json
from pathlib import Path

try:
    from server import PromptServer
    from aiohttp import web
    _HAS_SERVER = True
except ImportError:
    _HAS_SERVER = False


class idphoto_clothing_selector_gu_hai:
    """ID Photo Clothing and Hairstyle Selection Node"""

    _templates_data = {}
    _categories = []
    _file_index = {}
    _initialized = False

    @classmethod
    def _scan_templates(cls):
        """Scan all subfolders and template images under image/ID_Photo, load prompts from JSON"""
        if cls._initialized:
            return

        node_dir = Path(__file__).parent.parent
        image_dir = node_dir / "image" / "ID_Photo"

        categories = []
        templates = {}
        prompt_map = {}
        file_index = {}  # {category: {stem_lower: actual_filename}}

        # Load prompt data
        data_json = image_dir / "id_photo_data.json"
        if data_json.exists():
            try:
                with open(data_json, "r", encoding="utf-8") as f:
                    data = json.load(f)
                prompt_map = data.get("prompts", {})
            except Exception:
                prompt_map = {}

        if image_dir.exists():
            for d in sorted(image_dir.iterdir()):
                if d.is_dir() and not d.name.startswith("."):
                    categories.append(d.name)
                    templates[d.name] = []
                    cat_prompts = prompt_map.get(d.name, {})
                    cat_index = {}
                    
                    for img_file in sorted(d.iterdir()):
                        if img_file.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
                            stem = img_file.stem
                            filename = img_file.name
                            ext = img_file.suffix
                            
                            # Build short title index for old filename compatibility
                            cat_index[stem.lower()] = filename
                            
                            # Get prompt from JSON mapping, compatible with old version parsing from filename
                            if stem in cat_prompts:
                                prompt = cat_prompts[stem]
                                title = stem
                            elif "-" in stem:
                                title, prompt = stem.split("-", 1)
                                title = title.strip()
                                prompt = prompt.strip()
                            else:
                                title = stem
                                prompt = ""
                            
                            templates[d.name].append({
                                "title": title,
                                "prompt": prompt,
                                "filename": filename,
                                "category": d.name,
                            })
                    
                    file_index[d.name] = cat_index

        if not categories:
            categories = ["No data"]

        cls._categories = categories
        cls._templates_data = templates
        cls._file_index = file_index
        cls._initialized = True

    @classmethod
    def INPUT_TYPES(cls):
        cls._scan_templates()
        cats = list(cls._categories)

        return {
            "required": {
                "style_type": (cats,),
                "prompt_output": ("STRING", {"default": "", "multiline": True}),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("Prompt",)
    FUNCTION = "execute"
    CATEGORY = "💧 Goohai Toolbox/ID Photo"

    def execute(self, style_type, prompt_output="", unique_id=None):
        return (prompt_output,)


# ============ API Routes ============

def _resolve_image(img_dir, category, filename, file_index):
    """Compatible with old long filenames: old format is 'ShortTitle-Prompt.Extension', auto-parses short title to match new file."""
    img_path = img_dir / filename
    if img_path.is_file():
        return img_path
    
    cat_idx = file_index.get(category, {})
    stem = Path(filename).stem
    
    # Old format: short title - prompt
    if "-" in stem:
        short_title = stem.split("-", 1)[0].strip()
        target = cat_idx.get(short_title.lower())
        if target:
            candidate = img_dir / target
            if candidate.is_file():
                return candidate
    
    return None


if _HAS_SERVER:
    @PromptServer.instance.routes.get("/goohai/id_photo_templates")
    async def _api_get_templates(request):
        """Return All Classifications and Template Metadata (JSON)"""
        idphoto_clothing_selector_gu_hai._scan_templates()
        return web.json_response({
            "categories": idphoto_clothing_selector_gu_hai._categories,
            "templates": idphoto_clothing_selector_gu_hai._templates_data,
        })

    @PromptServer.instance.routes.get("/goohai/id_photo_image/{category}/{filename}")
    async def _api_serve_image(request):
        """Return template images by category and filename, compatible with old long filenames"""
        from urllib.parse import unquote
        category = unquote(request.match_info["category"])
        filename = unquote(request.match_info["filename"])
        node_dir = Path(__file__).parent.parent
        img_dir = node_dir / "image" / "ID_Photo" / category
        
        img_path = _resolve_image(img_dir, category, filename, idphoto_clothing_selector_gu_hai._file_index)
        
        if img_path and img_path.is_file():
            return web.FileResponse(img_path)
        return web.Response(status=404, text="Not found")


# ============ Node Registration Mapping ============

NODE_CLASS_MAPPINGS = {
    "IDPhotoClothingSelector_孤海": idphoto_clothing_selector_gu_hai,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "IDPhotoClothingSelector_孤海": "ID Photo Clothing and Hairstyle_Goohai",
}
