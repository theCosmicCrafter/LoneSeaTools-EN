# LoneSeaTools-EN — English fork of Goohaitools-ComfyUI

> English-language fork of **[Goohaitools-comfyui](https://github.com/goohai/Goohaitools-comfyui)** by **goohai**.
> All credit for the nodes goes to the original author; this fork carries the
> English translation of UI labels, options, comments, and docs, plus minor
> consistency fixes. Licensed under **GPL v3** like the original (see `LICENSE`).
> Node type keys are unchanged, so workflows saved against the original pack
> keep working here.

# Guhai Toolbox (Original README follows)

[![GitHub](https://img.shields.io/badge/GitHub-Goohaitools--comfyui-1E90FF?style=flat-square)](https://github.com/goohai/Goohaitools-comfyui)
[![Bilibili](https://img.shields.io/badge/Bilibili-GuHaiFOTO-FF69B4?style=flat-square&logo=bilibili)](https://space.bilibili.com/1194488958)

## 🎬 Video Tutorials

### 👉 [Click to visit my Bilibili homepage to watch all tutorials](https://space.bilibili.com/1194488958)

[![Bilibili Video Tutorial](https://img.shields.io/badge/Bilibili-Video_Tutorial-FF69B4?style=for-the-badge&logo=bilibili)](https://space.bilibili.com/1194488958)

---
## 🧩 RunningHub Workflow

### 👉 [Click to visit my RunningHub personal homepage](https://www.runninghub.cn/user-center/1959241033525714946/webapp?inviteCode=rh-v1557)

<a href="https://vibex.runninghub.cn/p/app-5b97e951de8d47aab61ce3e9731f50a9/?inviteCode=rh-v1557" target="_blank">
  <img src="https://www.runninghub.cn/assets/images/logo.png" alt="RunningHub" height="28" align="middle" />
  <span style="display:inline-block;margin-left:8px;font-size:15px;font-weight:600;color:#1E90FF;vertical-align:middle;">RH Vibex Homepage · Run AI Apps Online</span>
</a>

---

Goohai (Goohai) ComfyUI Utility Collection, containing **70+** practical nodes, covering: folder batch processing for fast image reading, automatic saving with specified DPI, multi-functional mask analysis and operations, face auto-correction/alignment, ID photo & ID card auto-upright collage, automatic image layout, practical frontend JS, color picker, digital blending operations, ID photo visual clothing/hair selection, etc. Suitable for ID photos/portraits/batch processing production scenarios.

---

## 📦 Node Overview

All nodes are located under the `💧Goohai Toolbox/` category, with a few nodes grouped into subcategories by function: `ID Photo`, `Image`, `Layout`, `Mask`, etc.

### 📂 Load & Folders & Batch Processing

| Node Name | Description |
|---------|------|
| **Load Image** | Enhanced single image loading |
| **Load Batch Images** | Batch load images from folder, supports batch processing workflow |
| **📁 Folder Image Statistics** | Count images in folder |
| **Folder Count Statistics** | Count number of subfolders |
| **Folder Index** | Read specified image in folder by index |
| **Recognize Size by Filename** | Auto parse image width/height from filename |
| **Batch Processing Switch** | Used to switch/aggregate parameters in batch processing flow |
| **Batch Progress Bar 🐋** | Real-time progress visualization for batch tasks |
| **Auto Create Folder** | Auto create output directory by rules |
| **Auto Switch Forward/Backward Slash** | Windows / Mac / Linux path slash auto compatibility |
| **Ignore Multiple Groups** | Ignore extra branch outputs in workflow |
| **String Split by Type** | Split mixed string by type |

### 💾 Save & Output

| Node Name | Description |
|---------|------|
| **Save Image JPG** | Lightweight JPG format save, reduce waiting time |
| **Image Save** | Advanced image save (advanced parameters) born for batch processing |

### 📐 size & scale & crop

| Node Name | Description |
|---------|------|
| **preset_size** | Common size quick options (ID photos/social media/printing etc.) |
| **Image Scale V2** | Image scaling V2 enhanced version |
| **Image Scale by Pixels** | Scale by target total pixel count |
| **Image Scale (Range)** | Adaptive scaling within specified width/height range |
| **Image Crop by Ratio** | Crop by aspect ratio |
| **Image Crop (Subject Protection)** | Intelligent crop based on mask protecting subject |
| **Image Rotation** | Image rotation (common angle selection) |
| **Outer Canvas Expansion (By Target Width/Height)** | Three-in-one outer canvas expansion —— By target width/height |
| **Outer Canvas Expansion (By Ratio)** | Three-in-one outer canvas expansion —— By ratio |
| **Outer Canvas Expansion (By Direction)** | Three-in-one outer canvas expansion —— By direction |

### 🎨 Layout & Collage

| Node Name | Description |
|---------|------|
| **Single Size Layout** | Single size grid/ID photo layout |
| **Multi-size Mixed Layout** | Mixed layout of different size images |
| **Batch Auto Layout** | Batch auto layout to specified paper size/DPI |
| **ID Card Auto Upright and Layout** | ID card auto rotate upright and layout |
| **Image Embedding** | Embed image into specified position of PNG template (watermark/frame scenarios) |

### 🎭 mask（Mask）process

| Node Name | Description |
|---------|------|
| **Mask Detection** | Auto detect image to generate mask |
| **Mask Analysis** | Output mask bounding box, area, center etc. info |
| **Mask Ratio Calculation** | Calculate proportion of mask in image |
| **Mask Alignment v2** | Mask alignment with target position V2 |
| **Mask Center Alignment** | Align by mask center |
| **Mask Crop** | Crop image based on mask |
| **Mask Crop V2** | Crop via mask and paste back to solve sampling pixel offset issue |
| **Crop Recovery** | Restore cropped image to original coordinates |
| **Mask Blur Expansion by Ratio** | Expand/shrink mask by ratio blur |
| **Mask Mixed Operations** | Mask add/subtract/multiply/intersection/union/complement etc. operations |
| **Head Top Mask** | Auto generate head top expansion mask (ID photo outfit/hair scenarios) |
| **Mask Corner Rounding Removal** | Remove black edges caused by mask corner rounding |
| **Seg Order Filter** | Seg segmentation order filter |
| **Image and Mask Preview** | image + mask real-time preview |
| **Image and Mask Stroke** | Draw stroke along mask edge |

### 🖼️ Image Processing

| Node Name | Description |
|---------|------|
| **Image Comparison Video Comparison Guhai** | image/video sliding comparison, auto dual-splice, left-right dual-splice, top-bottom dual-splice, supports batch selection |
| **Remove Image Background Keeping Mask Area** | Keep area inside mask, remove external background |
| **Remove Solid Color Background v2** | Auto recognize and remove solid color background |
| **Image Merge (mask)** | Composite two images based on mask |
| **Image Difference to Mask** | Generate mask from difference between two images |
| **Add Watermark to Image** | Batch add text/image watermark |
| **Image Combination Batch** | Merge multiple batches of images |
| **Auto Segment Image** | Auto cut image based on subject/blank space |
| **Image Brightness Comparison** | Compare image brightness, output brighter/darker branch |
| **Skin Tone Difference** | Calculate image skin tone difference, can be used for skin tone consistency judgment |
| **Main Color Extraction (Multi-version Compatible)** | Extract main color tone of image |
| **Color Conversion** | HSV/RGB/LAB etc. color space conversion |
| **Common Colors Goohai** | Quick selection of common colors |
| **🎨 Color Picker / Goohai Color Picker (Dual)** | Image color picker (single/dual color) |
| **custom_color** | Custom color output |

### 👤 Face & ID Photo

| Node Name | Description |
|---------|------|
| **👤 Face Auto-Correction** | Automatically correct face angle based on keypoints |
| **Face Alignment** | Align eyes horizontally, standard face alignment |
| **ID Photo Crop** | Auto crop according to ID photo standards (head/shoulder ratio/position) |
| **ID Photo Outfit and Hair** | ID photo outfit/hair switch (built-in dozens of templates for men's/women's suits, vests, shirts, age-reducing tops etc.) |
| **Marriage Registration Photo Outfit** | Marriage registration photo outfit switch template |
| **ID Photo Simple Prompt** | One-click generate common ID photo prompts |
| **ID Info** | ID card text information node |
| **ID Card Generator** | ID card image generation/layout node |


### 🧰 General Utilities

| Node Name | Description |
|---------|------|
| **Guhai Universal Slider** | General integer/floating point slider, dynamic range |
| **Guhai-Floating Point Slider / Guhai-Floating Point Slider 0-2** | Floating point slider (0–1 / 0–2) |
| **boolean Guhai** | Boolean switch |
| **Guhai-Effect Switch** | Multi-effect branch switch (N choose 1) |
| **Math Operations Guhai** | Add/subtract/multiply/divide/mixed math operations/supports ternary expression |

---

## ✨ Feature Overview

### 📁 Folder Batch Processing
- Quickly load all images in a folder, automatic indexing, automatic statistics
- Works with **Batch Processing Progress Bar 🐋** to intuitively display current processing progress
- Automatically creates output directory, automatically corrects path slashes across platforms

### 💾 Smart Save
- Supports **JPG specified DPI** (commonly 300dpi for printing/ID photos)
- Advanced save supports custom compression, metadata, naming rules

### 🎨 Automatic Layout
- Three layout modes: **Single Size / Multi-Size Mixed / Batch Automatic**
- Adapts to paper sizes like A4/A5/6-inch, automatically layouts to print specifications
- Automatic ID card straightening and layout onto standard ID card templates

### 👤 Face & ID Photo Production Workflow
- Face detection → Facial alignment → ID photo cropping → Clothing/Hairstyle replacement → Automatic layout in one go
- Built-in **dozens of clothing templates** including women's suits/vests/shirts/youthful tops, marriage registration photos, etc. (see `image/ID_Photo/` directory)
- Automatic face correction + skin tone difference adjustment + top-of-head mask expansion to ensure natural clothing/hairstyle changes

### 🎭 Mask Suite
- Detection → Analysis → Growth → Blur → Alignment → crop → Restore → Mixed operations, covering most mask scenarios
- Advanced capabilities such as subject protection cropping, background removal retaining masked areas, and image difference mask generation

### 🌈 color & color_pick
- Color picker, common palettes, color space conversion, primary color extraction; commonly used for color matching/color cast correction scenarios

### 🖼️ Image/Video Comparison
- Supports sliding comparison, automatic dual-pane, left-right dual-pane, top-bottom dual-pane
- Supports image and video preview, video play/pause and progress control
- Dual-pane mode supports Alt+Scroll for zooming, Alt+Left Click for panning within the box; video supports fullscreen comparison
- Batch input allows selecting the first 10 images for individual comparison
- Automatically calls input files for preview, no need to add new files in the temp directory

---

## ⚙️ Installation

### Method 1: Git Clone (Recommended, facilitates future updates)

```bash
cd ComfyUI/custom_nodes/
git clone https://github.com/goohai/Goohaitools-comfyui.git
cd Goohaitools-comfyui
pip install -r requirements.txt
```
Restart ComfyUI to apply.


### Method 2: Manual Download

Download Goohaitools-comfyui ZIP package
Extract to ComfyUI/custom_nodes/ directory, ensure directory name is Goohaitools-comfyui
Enter this directory and execute pip install -r requirements.txt
Restart ComfyUI

requirements.txt Main dependencies:

opencv-python / scipy / scikit-image / matplotlib: core image processing
mediapipe>=0.10.20: face/keypoint detection
dlib-bin>=19.24.6: Face 5-point landmark model (repository already includes shape_predictor_5_face_landmarks.dat)
If using domestic network pip installation is slow, requirements has default configured Tsinghua mirror source (-i https://pypi.tuna.tsinghua.edu.cn/simple).

## 🔧 Frontend Extension Components

This plugin provides multiple frontend Widget enhancements under web/js/:

BOOLEAN.js Boolean Switch Component
GoohaiNote.js Node Notes/Notes
colorWidget.js Color Picker Widget
goohai_universal_slider.js Universal slider frontend interaction
gh_image_video_comparer.js Image/Video comparison preview
id_photo_clothing.js / marry.js ID photo, marriage registration photo clothing selection frontend component
When enabled, some nodes (color picker, universal slider, clothing switch, etc.) will have a more user-friendly UI.


## 📝 License

This project is released under an open-source license. Star, Fork, and PR are welcome.

💬 Feedback & Communication
📺 Bilibili (Video Tutorials / Workflow Demos): GuhaiB
🐛 GitHub Issues: Report Bugs & Requests
💡 If you have any questions, want to add new features or node suggestions, feel free to open an Issue on GitHub or send a private message on Bilibili; if you find it useful, please consider starring the repository ⭐.
