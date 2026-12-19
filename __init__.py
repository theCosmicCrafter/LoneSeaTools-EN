import os
import importlib.util
import logging
import sys
from pathlib import Path

# Get the current package directory path
current_dir = Path(__file__).parent
nodes_dir = current_dir / "nodes"

# Set the WEB directory path - key configuration
WEB_DIRECTORY = "./web"

# Initialize global mapping dictionaries
NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}

# Iterate over all Python files in the nodes directory
for file_path in nodes_dir.glob("*.py"):
    # Skip the __init__.py file
    if file_path.name == "__init__.py":
        continue
        
    # Extract module name (without .py suffix)
    module_name = file_path.stem
    
    # Dynamically load module with importlib
    spec = importlib.util.spec_from_file_location(f"goohaitools.nodes.{module_name}", file_path)
    module = importlib.util.module_from_spec(spec)
    
    try:
        # Execute module code
        spec.loader.exec_module(module)
        
        # Check and merge NODE_CLASS_MAPPINGS
        if hasattr(module, 'NODE_CLASS_MAPPINGS'):
            NODE_CLASS_MAPPINGS.update(module.NODE_CLASS_MAPPINGS)
            
        # Check and merge NODE_DISPLAY_NAME_MAPPINGS
        if hasattr(module, 'NODE_DISPLAY_NAME_MAPPINGS'):
            NODE_DISPLAY_NAME_MAPPINGS.update(module.NODE_DISPLAY_NAME_MAPPINGS)
            
    except Exception as e:
        print(f"Error loading node module {module_name}: {str(e)}")
        continue

__all__ = ['NODE_CLASS_MAPPINGS', 'NODE_DISPLAY_NAME_MAPPINGS', 'WEB_DIRECTORY']

# Print loading info
logging.info(
    '\033[1m[GoohaiTools] %s nodes loaded | ColorWidget enabled\033[0m',
    len(NODE_CLASS_MAPPINGS),
    extra={"color": "cyan"},
)
