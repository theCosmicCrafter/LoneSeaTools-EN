class BoolGuHai:
    """Boolean Goohai — Boolean Node with Custom Switch UI"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "switch": ("BOOLEAN", {"default": True}),
            }
        }

    RETURN_TYPES = ("BOOLEAN",)
    RETURN_NAMES = ("bool",)
    FUNCTION = "execute"
    CATEGORY = "💧 Goohai Toolbox/Logic"

    def execute(self, switch):
        return (switch,)


NODE_CLASS_MAPPINGS = {
    "布尔孤海": BoolGuHai,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "布尔孤海": "Boolean Goohai",
}
