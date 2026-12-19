import re
import os
import urllib.parse
import sys

class GuhaiCustomChildrenStickerLong:
    """
    Goohai Custom-Children Collage Template-Long
    Output corresponding image path and size based on two dropdown selections
    """
    
    # Use raw string to avoid escape issues
    TEMPLATE_STYLES = r"""
【01. Rainbow small plane round+long】{image_display\PNG long\01. Rainbow small plane round+long.png}
【02. Pink little bear】{image_display\PNG long\02. Pink little bear.png}
【03. Pink star round+long】{image_display\PNG long\03. Pink star round+long.png}
【04. Yellow white round+long】{image_display\PNG long\04. Yellow white round+long.png}
【05. Blue little bear】{image_display\PNG long\05. Blue little bear.png}
【06. Green little bear】{image_display\PNG long\06. Green little bear.png}
【07. Green round+long】{image_display\PNG long\07. Green round+long.png}
【08. Little bee round+long】{image_display\PNG long\08. Little bee round+long.png}
【09. Small sun moon round+long】{image_display\PNG long\09. Small sun moon round+long.png}
【10. Long heart house】{image_display\PNG long\10. Long heart house.png}
【11. Long rainbow sun】{image_display\PNG long\11. Long rainbow sun.png}
【12. Long sea ship】{image_display\PNG long\12. Long sea ship.png}
【13. Long bow】{image_display\PNG long\13. Long bow.png}
【14. Long rocket】{image_display\PNG long\14. Long rocket.png}
【15. Long whale】{image_display\PNG long\15. Long whale.png}
【16. Long macaron star】{image_display\PNG long\16. Long macaron star.png}
【17. Long little house】{image_display\PNG long\17. Long little house.png}
【18. Long little sea lion】{image_display\PNG long\18. Long little sea lion.png}
【19. Long little chicken】{image_display\PNG long\19. Long little chicken.png}
【20. Long little rabbit】{image_display\PNG long\20. Long little rabbit.png}
【21. Long little snail】{image_display\PNG long\21. Long little snail.png}
【22. Long star】{image_display\PNG long\22. Long star.png}
【23. Long cherry】{image_display\PNG long\23. Long cherry.png}
【24. Purple little bear】{image_display\PNG long\24. Purple little bear.png}
【25. Purple round+long】{image_display\PNG long\25. Purple round+long.png}
    """
    
    # Size list also uses original string
    LAYOUT_SIZES = r"""
【Small size 78 stickers】{Small size 78 stickers}
【Medium size 60 stickers】{Medium size 60 stickers}
【Large size 44 stickers】{Large size 44 stickers}
【Extra large size 30 stickers】{Extra large size 30 stickers}
【Super large size 20 stickers】{Super large size 20 stickers}
【(Small) Small 36 sheets】{(Small) Small 36 sheets}
【(Small) Medium 30 sheets】{(Small) Medium 30 sheets}
【(Small) Large 20 sheets】{(Small) Large 20 sheets}
【(Combo) Large 24 + Medium 30】{(Combo) Large 24 + Medium 30}
【(Combo) Large 16 + Medium 20 + Small 24】{(Combo) Large 16 + Medium 20 + Small 24}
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
    "GuhaiCustomChildrenStickerLong": GuhaiCustomChildrenStickerLong
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuhaiCustomChildrenStickerLong": "Goohai Custom - Kids Sticker Template - Long"
}
