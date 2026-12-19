import torch
import numpy as np
from PIL import Image, ImageChops, ImageOps
import cv2
from skimage.measure import label, regionprops

class GoohaiDiffToMask:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image1": ("IMAGE",),
                "image2": ("IMAGE",),
                "threshold": ("INT", {"default": 25, "min": 0, "max": 255, "step": 1}),
                "min_area": ("INT", {"default": 100, "min": 0, "max": 102400, "step": 1}),
                "fill_holes": ("BOOLEAN", {"default": True}),
                "mask_expand": ("INT", {"default": 0, "min": -1024, "max": 1024, "step": 1}),
                "mask_feather": ("INT", {"default": 0, "min": 0, "max": 1024, "step": 1}),
            }
        }

    RETURN_TYPES = ("MASK",)
    FUNCTION = "calculate_mask"
    CATEGORY = "💧Goohai Toolbox/Mask"

    def calculate_mask(self, image1, image2, threshold, min_area, fill_holes, mask_expand, mask_feather):
        # Convert tensor to PIL image
        img1 = Image.fromarray(np.clip(image1[0].cpu().numpy()*255, 0, 255).astype(np.uint8))
        img2 = Image.fromarray(np.clip(image2[0].cpu().numpy()*255, 0, 255).astype(np.uint8))

        # Ensure matching sizes
        if img1.size != img2.size:
            img2 = img2.resize(img1.size)

        # Compute difference (color + luma)
        diff_rgb = ImageChops.difference(img1, img2)
        diff_r = diff_rgb.getchannel(0)
        diff_g = diff_rgb.getchannel(1)
        diff_b = diff_rgb.getchannel(2)

        # Luma difference
        gray1 = ImageOps.grayscale(img1)
        gray2 = ImageOps.grayscale(img2)
        diff_l = ImageChops.difference(gray1, gray2)

        # Merge diffs (max)
        final_diff = ImageChops.lighter(
            ImageChops.lighter(
                ImageChops.lighter(diff_r, diff_g),
                diff_b
            ),
            diff_l
        )

        # Apply threshold
        mask = final_diff.point(lambda p: 255 if p > threshold else 0).convert('1')

        # To numpy for processing
        mask_np = np.array(mask).astype(np.uint8)*255

        # Filter small regions (before hole fill)
        if min_area > 0:
            labeled = label(mask_np)
            regions = regionprops(labeled)
            for region in regions:
                if region.area < min_area:
                    mask_np[labeled == region.label] = 0

        # Fill holes
        if fill_holes:
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5,5))
            mask_np = cv2.morphologyEx(mask_np, cv2.MORPH_CLOSE, kernel)

        # Mask expand/shrink
        if mask_expand != 0:
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3))
            iterations = abs(mask_expand)
            if mask_expand > 0:
                mask_np = cv2.dilate(mask_np, kernel, iterations=iterations)
            else:
                mask_np = cv2.erode(mask_np, kernel, iterations=iterations)

        # Mask feather
        if mask_feather > 0:
            mask_np = cv2.GaussianBlur(mask_np, (0, 0), sigmaX=mask_feather)

        # To mask
        mask = Image.fromarray(mask_np).convert("L")
        mask_tensor = torch.from_numpy(np.array(mask).astype(np.float32) / 255.0)
        mask_tensor = mask_tensor.unsqueeze(0)

        return (mask_tensor,)

NODE_CLASS_MAPPINGS = {
    "孤海-图像差异到遮罩": GoohaiDiffToMask
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-图像差异到遮罩": "Goohai - Diff to Mask"
}