import cv2
import numpy as np
import torch
import dlib
import os
from math import atan2, degrees

class GoohaiFaceAutoCorrect:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "enable_correction": ("BOOLEAN", {"default": True}),
                "edge_crop": ("INT", {"default": 2, "min": 1, "max": 5, "step": 1}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("corrected_image",)
    FUNCTION = "process_image"
    CATEGORY = "💧Goohai Toolbox/ID Photo"

    def full_rotate(self, img, angle):
        """Full image rotation (no crop, no fill)"""
        if angle == 90:
            return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        elif angle == 270:
            return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
        elif angle == 180:
            return cv2.rotate(img, cv2.ROTATE_180)
        return img.copy()

    def multi_angle_detect(self, img):
        """Improved multi-angle detection (keeps the full image)"""
        for angle in [0, 90, 180, 270]:
            rotated = self.full_rotate(img, angle)
            gray = cv2.cvtColor(rotated, cv2.COLOR_BGR2GRAY)
            faces = self.face_detector(gray, 0)
            if len(faces) > 0:
                return rotated, angle
        return img, 0

    def process_image(self, **kwargs):
        image = kwargs["image"]
        enable_correction = kwargs["enable_correction"]
        crop_factor = kwargs["edge_crop"]

        # Get the parent directory of this file
        current_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(current_dir)
        model_path = os.path.join(parent_dir, "shape_predictor_5_face_landmarks.dat")
        if not os.path.exists(model_path):
            return (image, )

        self.face_detector = dlib.get_frontal_face_detector()
        shape_predictor = dlib.shape_predictor(model_path)

        output_images = []
        for img_tensor in image:
            try:
                if not enable_correction:
                    output_images.append(img_tensor)
                    continue

                orig_img = (img_tensor.numpy() * 255).astype(np.uint8)
                orig_img = cv2.cvtColor(orig_img, cv2.COLOR_RGB2BGR)
                
                # First full-rotation detection
                rotated_img, pre_angle = self.multi_angle_detect(orig_img)
                current_img = rotated_img.copy()

                # Compute target aspect ratio
                orig_h, orig_w = orig_img.shape[:2]
                if pre_angle in [90, 270]:
                    target_w, target_h = orig_h, orig_w
                else:
                    target_w, target_h = orig_w, orig_h

                # Angle correction
                gray = cv2.cvtColor(current_img, cv2.COLOR_BGR2GRAY)
                faces = self.face_detector(gray, 0)
                a = 0  # init crop angle
                if faces:
                    largest_face = max(faces, key=lambda rect: rect.width() * rect.height())
                    keypoints = shape_predictor(current_img, largest_face)

                    # Compute eye angle
                    left_eye = np.mean([(keypoints.part(i).x, keypoints.part(i).y) for i in [2,3]], axis=0)
                    right_eye = np.mean([(keypoints.part(i).x, keypoints.part(i).y) for i in [0,1]], axis=0)
                    dy = right_eye[1] - left_eye[1]
                    dx = right_eye[0] - left_eye[0]
                    eye_angle = degrees(atan2(dy, dx))

                    # Angle correction logic
                    if eye_angle > 45:
                        eye_angle -= 90
                    elif eye_angle < -45:
                        eye_angle += 90

                    # Apply rotation
                    (h, w) = current_img.shape[:2]
                    M = cv2.getRotationMatrix2D((w//2, h//2), eye_angle, 1)
                    current_img = cv2.warpAffine(
                        current_img, M, (w, h),
                        flags=cv2.INTER_LANCZOS4,
                        borderMode=cv2.BORDER_REPLICATE
                    )

                    # Compute crop angle a
                    a_abs = abs(eye_angle)
                    a_abs = a_abs % 90
                    if a_abs > 45:
                        a_abs = 90 - a_abs
                    a = a_abs

                # Center crop
                final_h, final_w = current_img.shape[:2]
                y_start = max(0, (final_h - target_h) // 2)
                x_start = max(0, (final_w - target_w) // 2)
                final_img = current_img[y_start:y_start+target_h, x_start:x_start+target_w]

                # Edge-crop by angle a
                if a > 0:
                    h_crop, w_crop = final_img.shape[:2]
                    crop_v = max(0, int(h_crop * (a ** 0.8) / 100 / crop_factor))
                    crop_h = max(0, int(w_crop * (a ** 0.8) / 100 / crop_factor))
                    
                    # Compute post-crop size
                    new_h = h_crop - 2 * crop_v
                    new_w = w_crop - 2 * crop_h
                    
                    if new_h > 0 and new_w > 0:
                        final_img = final_img[crop_v:crop_v+new_h, crop_h:crop_h+new_w]

                # Convert back to RGB
                final_image = cv2.cvtColor(final_img, cv2.COLOR_BGR2RGB)
                final_image = torch.from_numpy(final_image.astype(np.float32) / 255.0)
                output_images.append(final_image)
            except Exception as e:
                output_images.append(img_tensor)

        return (torch.stack(output_images), )

NODE_CLASS_MAPPINGS = {"孤海-人脸自动矫正": GoohaiFaceAutoCorrect}
NODE_DISPLAY_NAME_MAPPINGS = {"孤海-人脸自动矫正": "👤 Goohai - Face Auto-Correction"}