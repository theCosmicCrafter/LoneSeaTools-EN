class IgnoreGroupsGuHai:
    """Ignore multiple Goohai - Control ignore/bypass status of groups in workflow via switch"""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {}}

    RETURN_TYPES = ()
    FUNCTION = "execute"
    CATEGORY = "💧 Goohai Toolbox/Logic"
    OUTPUT_NODE = True

    def execute(self):
        return ()


NODE_CLASS_MAPPINGS = {
    "忽略多组孤海": IgnoreGroupsGuHai,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "忽略多组孤海": "Ignore Multiple Groups Goohai",
}
