import re
import os
import urllib.parse
import sys

class GuhaiCustomChildrenStickerRound:
    """
    Goohai Custom-Children Collage Template-Long
    Output corresponding image path and size based on two dropdown selections
    """
    
    # Use raw string to avoid escape issues
    TEMPLATE_STYLES = r"""
【01. Pink round】{image_display\PNG round\Pink round.png}
【02. Blue round】{image_display\PNG round\Blue round.png}
【03. Green round】{image_display\PNG round\Green round.png}
【04. Round ice cream】{image_display\PNG round\Round ice cream.png}
【05. Round planet】{image_display\PNG round\Round planet.png}
【06. Round unicorn】{image_display\PNG round\Round unicorn.png}
【07. Round plane】{image_display\PNG round\Round plane.png}
【08. Round flying heart】{image_display\PNG round\Round flying heart.png}
【09. Round flower】{image_display\PNG round\Round flower.png}
【10. Round hot air balloon】{image_display\PNG round\Round hot air balloon.png}
【11. Round little monster】{image_display\PNG round\Round little monster.png}
    """
    
    # Size list also uses original string
    LAYOUT_SIZES = r"""
【2.5cm 63 stickers】{2.5cm 63 stickers}
【3.0cm 42 stickers】{3.0cm 42 stickers}
【3.5cm 35 stickers】{3.5cm 35 stickers}
【4.0cm 24 stickers】{4.0cm 24 stickers}
【5.0cm 15 stickers】{5.0cm 15 stickers}
【2.5cm 10 stickers】{2.5cm 10 stickers}
    """
    
    # Pre-parsed list
    _parsed_templates = None
    _parsed_sizes = None
    
    @classmethod
    def _parse_list(cls, text):
        """Parse Manifest Text, Return List of (Display Text, Corresponding Value)"""
        parsed = []
        pattern = r"【(.+?)】{([^}]+)}"
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            match = re.match(pattern, line)
            if match:
                display = match.group(1).strip()
                value = match.group(2).strip()
                parsed.append((display, value))
            else:
                print(f"[Goohai] Skipping unparseable line: {line}")
        return parsed
    
    @classmethod
    def get_template_styles(cls):
        """Get parsed template style list"""
        if cls._parsed_templates is None:
            cls._parsed_templates = cls._parse_list(cls.TEMPLATE_STYLES)
        return cls._parsed_templates
    
    @classmethod
    def get_layout_sizes(cls):
        """Get parsed layout size list"""
        if cls._parsed_sizes is None:
            cls._parsed_sizes = cls._parse_list(cls.LAYOUT_SIZES)
        return cls._parsed_sizes
    
    @classmethod
    def INPUT_TYPES(cls):
        """Define Input Type"""
        templates = cls.get_template_styles()
        sizes = cls.get_layout_sizes()
        
        # Create dropdown menu options
        template_choices = [display for display, _ in templates]
        size_choices = [display for display, _ in sizes]
        
        return {
            "required": {
                "template_style": (template_choices, {"default": template_choices[0] if template_choices else ""}),
                "impose_size": (size_choices, {"default": size_choices[0] if size_choices else ""}),
            }
        }
    
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("image_path", "size")
    FUNCTION = "get_selected"
    CATEGORY = "💧 Goohai Toolbox/Layout"
    
    def get_selected(self, template_style, layout_size):
        """Output the selected image path (auto path separators) and size"""
        # Get selected template path
        selected_path = ""
        for display, path in self.get_template_styles():
            if display == template_style:
                # Directly use the original path, no further escaping processing
                selected_path = path
                
                # Check if URL; URLs do not convert path separators
                if not urllib.parse.urlparse(path).scheme:  # Only handle local paths
                    # Key optimization: automatically convert path separators based on OS
                    if sys.platform.startswith('win'):
                        # Windows systems keep backslashes
                        selected_path = path.replace('/', '\\')
                    else:
                        # Linux/macOS systems use forward slashes
                        selected_path = path.replace('\\', '/')
                break
        
        # Get selected size
        selected_size = ""
        for display, size in self.get_layout_sizes():
            if display == layout_size:
                selected_size = size
                break
        
        return (selected_path, selected_size)

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "GuhaiCustomChildrenStickerRound": GuhaiCustomChildrenStickerRound
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuhaiCustomChildrenStickerRound": "Goohai Custom - Kids Sticker Template - Round"
}
