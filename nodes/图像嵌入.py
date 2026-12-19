import torch
import numpy as np
from PIL import Image, ImageOps
import math

class guhai_image_embed:
    """
    Node for embedding images into background according to mask
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "background_image": ("IMAGE",),
                "embedded_image": ("IMAGE",),
                "embed_mask": ("MASK",),
                "embed_method": (["stretch", "crop", "fill_white", "fill_black", "fill_edge"], {"default": "crop"}),
                "embed_into": (["top", "bottom"], {"default": "top"}),
                "output_channels": (["follow_input", "RGBA", "RGB"], {"default": "follow_input"}),
            }
        }
    
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "process_image"
    CATEGORY = "💧 Goohai Toolbox/Image"
    DESCRIPTION = "Embed image into background according to mask area"

    def process_image(self, bg_image, embedded_image, embedding_mask, embedding_mode, embed_to, output_channels):
        # Normalize input tensor shape
        bg_image = self.standardize_image_tensor(bg_image)
        embedded_image = self.standardize_image_tensor(embedded_image)
        embedding_mask = self.standardize_mask_tensor(embedding_mask)
        
        # Get batch size
        batch_size = min(bg_image.shape[0], embedded_image.shape[0], embedding_mask.shape[0])
        results = []
        
        for i in range(batch_size):
            # Get tensor of current batch
            bg_tensor = bg_image[i] if bg_image.shape[0] > 1 else bg_image[0]
            embed_tensor = embedded_image[i] if embedded_image.shape[0] > 1 else embedded_image[0]
            mask_tensor = embedding_mask[i] if embedding_mask.shape[0] > 1 else embedding_mask[0]
            
            # Check if background image and mask sizes are the same
            bg_height, bg_width = bg_tensor.shape[0], bg_tensor.shape[1]
            mask_height, mask_width = mask_tensor.shape[0], mask_tensor.shape[1]
            
            if bg_height != mask_height or bg_width != mask_width:
                # If sizes do not match, resize mask to match background image
                mask_tensor = self.resize_mask(mask_tensor, bg_width, bg_height)
            
            # Convert to PIL
            bg_pil = self.tensor_to_pil(bg_tensor)
            embed_pil = self.tensor_to_pil(embed_tensor)
            
            # Process mask
            mask_pil = Image.fromarray((mask_tensor.cpu().numpy() * 255).astype(np.uint8))
            mask_array = np.array(mask_pil)
            
            # Get bounding box of non-zero mask region
            non_zero_indices = np.where(mask_array > 0)
            if len(non_zero_indices[0]) == 0:
                # Mask is all 0, directly return background image
                result_pil = bg_pil.copy()
            else:
                y_min, y_max = np.min(non_zero_indices[0]), np.max(non_zero_indices[0])
                x_min, x_max = np.min(non_zero_indices[1]), np.max(non_zero_indices[1])
                
                mask_width = x_max - x_min + 1
                mask_height = y_max - y_min + 1
                
                # Handle embedded image based on embedding method
                processed_embed_pil = self.process_embed_image(embed_pil, mask_width, mask_height, embedding_mode)
                
                # Create result image
                if embed_to == "top":
                    result_pil = self.embed_on_background(bg_pil, processed_embed_pil, mask_array, x_min, y_min)
                else:  # lower layer
                    result_pil = self.embed_under_background(bg_pil, processed_embed_pil, mask_array, x_min, y_min)
            
            # Process output channel
            result_pil = self.process_output_channels(result_pil, bg_pil, output_channels)
            
            # Back to tensor
            result_tensor = self.pil_to_tensor(result_pil)
            results.append(result_tensor)
        
        # Merge batch results
        if len(results) > 1:
            output = torch.cat(results, dim=0)
        else:
            output = results[0]
        
        return (output,)
    
    def standardize_image_tensor(self, tensor):
        """Normalize image tensor shape to (batch, height, width, channels)"""
        if len(tensor.shape) == 3:
            # Shape is (H, W, C) or (C, H, W)
            if tensor.shape[0] in [1, 3, 4] and tensor.shape[2] not in [1, 3, 4]:
                # Shape is (C, H, W), convert to (H, W, C)
                tensor = tensor.permute(1, 2, 0)
            # Add batch dimension
            tensor = tensor.unsqueeze(0)
        elif len(tensor.shape) == 4 and tensor.shape[1] in [1, 3, 4]:
            # Shape is (batch, C, H, W), convert to (batch, H, W, C)
            tensor = tensor.permute(0, 2, 3, 1)
        
        # Ensure within 0-1 range
        if tensor.max() > 1.0:
            tensor = tensor / 255.0
        
        return tensor
    
    def standardize_mask_tensor(self, tensor):
        """Normalize mask tensor shape to (batch, height, width)"""
        if len(tensor.shape) == 2:
            # Shape is (H, W), add batch dimension
            tensor = tensor.unsqueeze(0)
        elif len(tensor.shape) == 3 and tensor.shape[0] in [1, 3, 4]:
            # Shape is (C, H, W) or (1, H, W)
            if tensor.shape[0] == 1:
                # Shape is (1, H, W), convert to (H, W)
                tensor = tensor.squeeze(0)
            else:
                # Shape is (C, H, W), convert to (H, W)
                tensor = tensor[0]
            # Add batch dimension
            tensor = tensor.unsqueeze(0)
        elif len(tensor.shape) == 4:
            # Shape is (batch, 1, H, W), convert to (batch, H, W)
            tensor = tensor.squeeze(1)
        
        # Ensure within 0-1 range
        if tensor.max() > 1.0:
            tensor = tensor / 255.0
        
        return tensor
    
    def resize_mask(self, mask_tensor, target_width, target_height):
        """Resize Mask to Match Target Size"""
        # Convert to PIL
        mask_np = (mask_tensor.cpu().numpy() * 255).astype(np.uint8)
        mask_pil = Image.fromarray(mask_np)
        
        # Resize
        resized_mask = mask_pil.resize((target_width, target_height), Image.Resampling.LANCZOS)
        
        # Convert back to tensor
        resized_np = np.array(resized_mask).astype(np.float32) / 255.0
        resized_tensor = torch.from_numpy(resized_np)
        
        return resized_tensor
    
    def tensor_to_pil(self, tensor):
        """Convert tensor to PIL image"""
        # Ensure tensor is in (H, W, C) format
        if len(tensor.shape) == 3:
            if tensor.shape[2] in [1, 3, 4]:
                # Already in (H, W, C) format
                pass
            elif tensor.shape[0] in [1, 3, 4]:
                # Is (C, H, W) format, convert
                tensor = tensor.permute(1, 2, 0)
        
        # Convert to numpy array
        if tensor.max() <= 1.0:
            tensor_np = (tensor.cpu().numpy() * 255.0).clip(0, 255).astype(np.uint8)
        else:
            tensor_np = tensor.cpu().numpy().clip(0, 255).astype(np.uint8)
        
        # Create image based on channel count
        if tensor_np.shape[2] == 4:
            return Image.fromarray(tensor_np, 'RGBA')
        elif tensor_np.shape[2] == 3:
            return Image.fromarray(tensor_np, 'RGB')
        elif tensor_np.shape[2] == 1:
            return Image.fromarray(tensor_np[:, :, 0], 'L')
        else:
            # Default conversion to RGB
            if tensor_np.shape[2] == 2:
                # If 2 channels, take only the first channel
                return Image.fromarray(tensor_np[:, :, 0], 'L')
            else:
                # If > 4 channels, take only first 3
                return Image.fromarray(tensor_np[:, :, :3], 'RGB')
    
    def process_embed_image(self, embed_pil, target_width, target_height, embed_method):
        """Process embedded image based on embedding method"""
        if target_width <= 0 or target_height <= 0:
            return embed_pil
            
        embed_width, embed_height = embed_pil.size
        
        if embed_method == "stretch":
            # Directly stretch to target size
            return embed_pil.resize((target_width, target_height), Image.Resampling.LANCZOS)
        
        elif embed_method == "crop":
            # Scale proportionally, then crop
            if embed_width == 0 or embed_height == 0:
                return embed_pil
                
            scale = max(target_width / embed_width, target_height / embed_height)
            new_width = int(embed_width * scale)
            new_height = int(embed_height * scale)
            scaled_pil = embed_pil.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # center_crop
            left = (new_width - target_width) // 2
            top = (new_height - target_height) // 2
            right = left + target_width
            bottom = top + target_height
            
            return scaled_pil.crop((left, top, right, bottom))
        
        elif embed_method in ["fill_white", "fill_black", "fill_edge"]:
            # Scale proportionally, then pad
            if embed_width == 0 or embed_height == 0:
                return embed_pil
                
            scale = min(target_width / embed_width, target_height / embed_height)
            new_width = int(embed_width * scale)
            new_height = int(embed_height * scale)
            
            if new_width == 0 or new_height == 0:
                return embed_pil
                
            scaled_pil = embed_pil.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # Determine fill color
            if embed_method == "fill_white":
                fill_color = (255, 255, 255, 255)
            elif embed_method == "fill_black":
                fill_color = (0, 0, 0, 255)
            else:  # fill edge color
                fill_color = self.get_edge_color(embed_pil)
            
            # Create new image and paste
            if scaled_pil.mode in ['RGBA', 'LA'] and len(fill_color) == 4:
                new_image = Image.new('RGBA', (target_width, target_height), fill_color)
            else:
                if len(fill_color) == 4:
                    fill_color = fill_color[:3]  # Remove alpha channel
                new_image = Image.new('RGB', (target_width, target_height), fill_color)
                scaled_pil = scaled_pil.convert('RGB')
            
            # Center paste
            paste_x = (target_width - new_width) // 2
            paste_y = (target_height - new_height) // 2
            
            if scaled_pil.mode in ['RGBA', 'LA'] and new_image.mode == 'RGBA':
                new_image.paste(scaled_pil, (paste_x, paste_y), scaled_pil)
            else:
                new_image.paste(scaled_pil, (paste_x, paste_y))
            
            return new_image
        
        return embed_pil
    
    def get_edge_color(self, image_pil):
        """Get main edge color of image"""
        width, height = image_pil.size
        
        if width == 0 or height == 0:
            return (128, 128, 128, 255)  # Default gray
        
        # Convert to RGB or RGBA for processing
        if image_pil.mode not in ['RGB', 'RGBA']:
            image_pil = image_pil.convert('RGB')
            
        image_np = np.array(image_pil)
        
        # Get pixels on four edges
        edge_pixels = []
        
        # top_edge
        if height > 0:
            edge_pixels.extend(image_np[0, :])
        # bottom_edge
        if height > 1:
            edge_pixels.extend(image_np[-1, :])
        # left_edge
        if width > 0:
            edge_pixels.extend(image_np[:, 0])
        # right_side
        if width > 1:
            edge_pixels.extend(image_np[:, -1])
        
        if not edge_pixels:
            return (128, 128, 128, 255)  # Default gray
            
        edge_pixels = np.array(edge_pixels)
        
        if image_pil.mode == 'RGBA' and edge_pixels.shape[1] == 4:
            # Take only pixels with opacity greater than 128
            alpha_mask = edge_pixels[:, 3] > 128
            if np.any(alpha_mask):
                edge_pixels = edge_pixels[alpha_mask, :3]
            else:
                edge_pixels = edge_pixels[:, :3]
        
        if len(edge_pixels) == 0:
            return (128, 128, 128, 255)  # Default gray
        
        # Calculate the average color
        mean_color = np.mean(edge_pixels, axis=0)
        
        if image_pil.mode == 'RGBA':
            return tuple(int(c) for c in mean_color[:3]) + (255,)
        else:
            return tuple(int(c) for c in mean_color) + (255,)
    
    def embed_on_background(self, bg_pil, embed_pil, mask_array, x, y):
        """Place embedded image on top layer of background"""
        result_pil = bg_pil.copy()
        if result_pil.mode != 'RGBA':
            result_pil = result_pil.convert('RGBA')
        
        # Create temporary layer
        temp_layer = Image.new('RGBA', result_pil.size, (0, 0, 0, 0))
        
        # Ensure embedded image size does not exceed background image
        embed_width, embed_height = embed_pil.size
        bg_width, bg_height = result_pil.size
        
        if x + embed_width > bg_width:
            embed_width = bg_width - x
        if y + embed_height > bg_height:
            embed_height = bg_height - y
            
        if embed_width > 0 and embed_height > 0:
            if embed_width != embed_pil.width or embed_height != embed_pil.height:
                embed_pil = embed_pil.resize((embed_width, embed_height), Image.Resampling.LANCZOS)
            
            if embed_pil.mode == 'RGBA':
                temp_layer.paste(embed_pil, (x, y), embed_pil)
            else:
                temp_layer.paste(embed_pil, (x, y))
        
        # Create a mask image
        mask_image = Image.fromarray(mask_array).convert('L')
        
        # Apply mask
        result_pil = Image.composite(temp_layer, result_pil, mask_image)
        
        return result_pil
    
    def embed_under_background(self, bg_pil, embed_pil, mask_array, x, y):
        """Place embedded image on bottom layer of background"""
        # Get background image size
        bg_width, bg_height = bg_pil.size
        
        # Create bottom layer first
        if bg_pil.mode == 'RGBA':
            under_layer = Image.new('RGBA', (bg_width, bg_height), (0, 0, 0, 0))
        else:
            under_layer = Image.new('RGB', (bg_width, bg_height), (0, 0, 0))
        
        # Ensure embedded image size does not exceed background image
        embed_width, embed_height = embed_pil.size
        
        if x + embed_width > bg_width:
            embed_width = bg_width - x
        if y + embed_height > bg_height:
            embed_height = bg_height - y
            
        if embed_width > 0 and embed_height > 0:
            if embed_width != embed_pil.width or embed_height != embed_pil.height:
                embed_pil = embed_pil.resize((embed_width, embed_height), Image.Resampling.LANCZOS)
            
            # Paste embedded image
            if under_layer.mode == 'RGBA' and embed_pil.mode == 'RGBA':
                under_layer.paste(embed_pil, (x, y), embed_pil)
            else:
                under_layer.paste(embed_pil, (x, y))
        
        # Create a mask image
        mask_image = Image.fromarray(mask_array).convert('L')
        
        # Invert mask (background image displays in masked area)
        inverted_mask = Image.eval(mask_image, lambda x: 255 - x)
        
        # Merge layers
        if bg_pil.mode == 'RGBA':
            result = Image.composite(bg_pil, under_layer, inverted_mask)
        else:
            # If background image is RGB, convert to RGBA first
            bg_rgba = bg_pil.convert('RGBA')
            result = Image.composite(bg_rgba, under_layer, inverted_mask)
        
        return result
    
    def process_output_channels(self, image_pil, bg_pil, output_mode):
        """Output channel mode processing"""
        if output_mode == "RGBA":
            if image_pil.mode != 'RGBA':
                return image_pil.convert('RGBA')
        elif output_mode == "RGB":
            if image_pil.mode != 'RGB':
                return image_pil.convert('RGB')
        else:  # Follow input
            if bg_pil.mode == 'RGBA' and image_pil.mode != 'RGBA':
                return image_pil.convert('RGBA')
            elif bg_pil.mode == 'RGB' and image_pil.mode != 'RGB':
                return image_pil.convert('RGB')
        
        return image_pil
    
    def pil_to_tensor(self, image_pil):
        """Convert PIL image to tensor"""
        image_np = np.array(image_pil).astype(np.float32) / 255.0
        
        # If single channel image, add channel dimension
        if len(image_np.shape) == 2:
            image_np = np.expand_dims(image_np, axis=-1)
        
        # Ensure shape is (H, W, C)
        if len(image_np.shape) == 3 and image_np.shape[-1] in [1, 3, 4]:
            pass
        else:
            # If channel count not as expected, take only first 3 channels
            if image_np.shape[-1] > 4:
                image_np = image_np[:, :, :3]
        
        # Convert to tensor and add batch dimension
        image_tensor = torch.from_numpy(image_np).unsqueeze(0)
        
        return image_tensor


# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "孤海-图像嵌入": guhai_image_embed
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-图像嵌入": "Goohai - image embedding"
}
