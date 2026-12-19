import torch
import numpy as np
from PIL import Image
import torchvision.transforms.functional as TF

class GoohaiImageBatchCombine:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "unify_mode": (["crop", "pad"], {"default": "crop"}),
            },
            "optional": {
                "image1": ("IMAGE",),
                "image2": ("IMAGE",),
                "image3": ("IMAGE",),
                "image4": ("IMAGE",),
                "image5": ("IMAGE",),
            }
        }
    
    RETURN_TYPES = ("IMAGE", "BOOLEAN", "INT")
    RETURN_NAMES = ("batch_images", "bool", "batch_total")
    FUNCTION = "combine_images"
    CATEGORY = "💧Goohai Toolbox/Image"

    def combine_images(self, unify_mode="crop", **kwargs):
        valid_images = []
        target_size = None
        batch_count = 0
        
        # Pass 1: collect valid images, fix the target size
        for i in range(1, 6):
            img = kwargs.get(f"image{i}")
            if img is not None and img.numel() > 0:
                valid_images.append(img)
                # First frame of the first valid image sets the target
                if target_size is None:
                    target_size = img[0].shape[:2]  # get (H, W)
                batch_count += img.shape[0]  # accumulate batch count
        
        # No valid images
        if not valid_images:
            black_image = torch.zeros((1, 64, 64, 3), dtype=torch.float32)
            return (black_image, False, 0)
        
        # Pass 2: resize all images
        processed_images = []
        for img_batch in valid_images:
            resized_batch = []
            for img in img_batch:
                # Tensor to PIL
                img_np = img.numpy() * 255.0
                pil_img = Image.fromarray(img_np.astype(np.uint8))
                
                # Original and target size
                orig_width, orig_height = pil_img.size
                target_height, target_width = target_size
                
                # Scale factor per mode
                if unify_mode == "crop":
                    # crop mode: max scale covers the whole area
                    ratio = max(target_width / orig_width, target_height / orig_height)
                else:
                    # pad mode: min scale keeps the whole image visible
                    ratio = min(target_width / orig_width, target_height / orig_height)
                
                # Compute new size
                new_width = int(orig_width * ratio + 0.5)
                new_height = int(orig_height * ratio + 0.5)
                
                # Lanczos resize
                pil_img = pil_img.resize((new_width, new_height), resample=Image.LANCZOS)
                
                if unify_mode == "crop":
                    # crop mode: center crop
                    left = max(0, (new_width - target_width) // 2)
                    top = max(0, (new_height - target_height) // 2)
                    right = left + target_width
                    bottom = top + target_height
                    pil_img = pil_img.crop((left, top, right, bottom))
                else:
                    # pad mode: white background image
                    new_img = Image.new("RGB", (target_width, target_height), (255, 255, 255))
                    # Centered paste position
                    paste_x = max(0, (target_width - new_width) // 2)
                    paste_y = max(0, (target_height - new_height) // 2)
                    # Paste scaled image onto white bg
                    new_img.paste(pil_img, (paste_x, paste_y))
                    pil_img = new_img
                
                # Back to tensor
                img_np = np.array(pil_img).astype(np.float32) / 255.0
                tensor_img = torch.from_numpy(img_np)
                resized_batch.append(tensor_img)
            
            # Merge batches, restore format
            resized_batch = torch.stack(resized_batch, dim=0)
            processed_images.append(resized_batch)
        
        # Combine all processed images
        combined = torch.cat(processed_images, dim=0)
        return (combined, True, batch_count)

# Register node
NODE_CLASS_MAPPINGS = {
    "GoohaiImageBatchCombine": GoohaiImageBatchCombine
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GoohaiImageBatchCombine": "Goohai - Image Batch Combine"
}