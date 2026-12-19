import re
import os

class KontextLoraSwitch:
    """
    Goohai - Kontext LoRA Switch node
    Outputs the LoRA filename and prompt for the selected dropdown entry
    """
    
    # Preset list as multiline string, format: 《title》【lora_file】{prompt}
    OPTIONS_STR = """
《None》【Kontext\ZOEY-kontext angle editor_Beta.safetensors】{ }
《01. One-click Watermark Removal》【Kontext\remove kontext_remove.safetensors】{Remove all watermarks}
《02. Old Photo Restoration》【Kontext\ZOEY-kontext-Old Photo Restoration_Alpha.safetensors】{Restore and colorize the photo while maintaining the same facial features, hairstyle, and expression，while keeping the person in the exact same position, scale, and pose}
《03. Change Angle》【Kontext\ZOEY-kontext_angle_editor_Beta.safetensors】{ATurn to the front}
《04. Remove Person, Keep Clothing》【Kontext\Get clothing KontextLoRA_1.0.safetensors】{Remove the characters, keep the clothing,Remove the facial features and hair of the character.}
《05. Portrait Retouch》【Kontext\kontext-Professional Portrait Retouching_1.0.safetensors】{Adjust the color of the picture, beautify the skin and posture of the characters while keeping the person in the exact same position, scale, and pose}
《06. Universal Retouch》【Kontext\ZOEY-kontext-Universal Retouching, Repair, HD_Alpha.safetensors】{Enhance the details of this damaged item and restore it to high resolution ,making it look like new while keeping the original style.}
《07. Place Anything》【Kontext\Put it here_V4.2.safetensors】{Put it here：Adaptive, automatic light adaptation, 4K, high definition, outstanding picture quality}
《08. Strip It Off》【Kontext\Strip clothes kontext-clothes_remover_v0.safetensors】{Take off the character's clothes}
《09. Dehaze Color Grade》【Kontext\kontexe Portrait Photography Lighting and Color Grading——Aniu_1.safetensors】{Adjust the overall color and lighting of the image to match the quality of the photographic film}
《10. Facade Renovation》【Kontext\kontext-architecture-exterior renovation-new chinese style_1.0.safetensors】{Decorate this building in a Chinese style}
《11. Extract Print Pattern》【Kontext\kontextPattern Extraction Final Version.safetensors】{Just extract the patterns and text on the carpet or clothes. Convert the pattern into a vector and stretch it to cover the entire canvas seamlessly}
《12. Goohai - Product Pattern Extraction》【Kontext\Goohai-Product Pattern Extraction-kontext.safetensors】{Just extract the patterns and text on the product.  stretch it to cover the entire canvas seamlessly}
《13. Extract Clothing to White BG》【Kontext\kontext _ Extract Clothing LoRA_V1.0.safetensors】{Extract the clothes from the image and tilt them flat on a white background, product photography style, keep the clothes style and details unchanged, high-end texture}
《14. Slim & Contour》【Kontext\ZOEY-kontext-photography_slim_contour_Alpha.safetensors】{The person becomes thinner. Retain the original facial expression and outfit,Make the character's body slimmer while keeping the original pose and background while preserving facial features}
《15. Particle Style Transfer》【Kontext\KC-Kontext One-click Particle Redraw_V1.safetensors】{Convert this image into a sketch style composed of luminescent particles. The background is black,while maintaining consistency in character images and similarity in appearance.,}
《16. Makeup Removal》【Kontext\Kontext_remove Makeup Removal_v1.safetensors】{Remove makeup of this person}
《17. Apocalypse Cinematic》【Kontext\Kontext-Apocalypse.safetensors】{remove people, Transform the scene into a P0stAp0calyptic scene while preserving the original composition, proportions and viewing angle. damaged building}
《18. Damaged Photo Effect》【Kontext\kontext-Damaged Photo Effect-lora.safetensors】{make it an old and damaged photo}
《19. Cute Fluffy》【Kontext\Star Dream｜Kontext｜Fluffy｜Fluffy_v1.safetensors】{make this object fluffy}
《20. Watermelon Carving》【Kontext\QY_F.1-Kontext Universal Watermelon Carving Style_V1.0.safetensors】{Transform to Watermelon carving}
《21. Hand-drawn Three-View》【Kontext\Kontext-ThreeViews.safetensors】{Generate four different perspectives of hand-drawn sketches, including front, side, back, and top views, and annotate dimensions to show their size. Keep the main information unchanged.}
《22. Photo Three-View》【Kontext\Kontext-ThreeViews.safetensors】{Generate four different perspectives including front, side, back, and top views, Keep the main information unchanged.}
《23. Felt Style》【Kontext\Phantom Painting Everything Felt-FeltKontextLoRA.safetensors】{Convert to felt style}
《24. Clothing De-wrinkle》【Kontext\kontext-Clothing De-wrinkling Refinement _V1.0.safetensors】{Clothing refinement, removing wrinkles, retaining fabric texture and details, improving clothing surface smoothness, and natural transition of light and shadow}
《25. Realistic Detail Boost》【Kontext\kontext_realistic_girl_photography_detail_boost_V1.safetensors】{Make the photo more detailed}
《26. Cute Pixel Style》【Kontext\ZOEY-kontext-Universal Cute Pixel Style Image Editing_V1.safetensors】{Convert this image into a pixel}
《27. Chibi to Anime-Realistic》【Kontext\Kontext-Q version to anime realistic_2750 steps.safetensors】{converted to a real anime style}
[28. Photo to Irasutoya Illustration][Kontext\Kontext Japanese illustration Irasutoya_Japanese illustration Irasutoya.safetensors]{Turn this image into a Irasutoya style}
《29. Photo to Cartoon》【Kontext\Kontext-Photo_to_Cartoon_Minimalist_Illustration_1.0.safetensors】{turn photos into minimalist cartoon character illustrations}
《30. Photo to Oil Painting》【Kontext\KC-Kontrxt redraw oil painting_V1.safetensors】{convert this image into an oil painting style}
《31. Photo to Chinese Painting》【Kontext\Kontext_chinese_painting_style_transfer_Kontext.safetensors】{Convert the image into Chinese painting style}
[32. 3D Ghibli][Kontext\Kontext-3D Chibi style transfer_v1.safetensors]{transform to 3D Chibi style}
《33. Film Grain Filter》【Kontext\F1-Film grain filter_kontext version V3.safetensors】{Transform the picture to film grain, vintage photo, film texture}
《34. Realistic Photo Noise》【Kontext\Dtpr_RealisticPhoto_Kontext_V1.0.safetensors】{dtpr,trans the images and character into dtpr_photorealistic style,emotional atmosphere, high noise}
《35. Portrait Retouch V2》【Kontext\HuiMeng Kontext Portrait post-processing refinement _Beauty brightening eyes_ Slim face whitening __V1.safetensors】{A professional portrait, with a slimmer face, sharper jawline, fair and smooth skin, larger and brighter eyes, and refined facial features, while keeping the same pose, expression, hairstyle, and accessories. -- Beauty Retouch style}
《36. Vibrant Illustration》【Kontext\Kontext_VibrantIllustration_1.0.safetensors】{Keep the main subject and structure unchanged and transform the image into a vibrant vector-style illustration}
《37. Freeze Everything》【Kontext\Kontext-EverythingCanBeFrost_1.0.safetensors】{Change the image into a frozen state like ice while keeping the main part in the exact same position and scale. In the picture,a [main part] is covered by a thin layer of white frosty mist. It is dotted with ice crystals, as if wrapped in a translucent velvet.The frosty mist accumulates on the outline of the subject, adding a touch of the coldness of winter. Surrounding the subject are plants covered with frost and snow, and the background is a soft light blue, creating a serene and chilly atmosphere. The combination of the subject with the ice and snow elements fully showcases the wonderful visual contrast and the natural elegance.}
《38. Embroidery》【Kontext\kontext-embroidery-e-4-400.safetensors】{Transform into a cartoon embroidery style，Turn the picture into an embroidery style}
《39. Place It Blend》【Kontext\place_it.safetensors】{place it}
《40. Photo to Ghibli》【Kontext\Ghibli_kontext_byJaneB.safetensors】{Convert to Ghibli style}
《41. Mecha Style》【Kontext\mecha_everything-kontext.safetensors】{convert the subject to a robot with white translucent panels and exposed red and black wiring and golden accented metal bits}
《42. Photo to Bronze Statue》【Kontext\kontext-bronze.safetensors】{Convert this image into bronze version}
《43. Photo to Pencil Drawing》【Kontext\kontext-pencil drawing.safetensors】{Convert this image into pencil_drawing art style}
《44. Metallic Texture》【Kontext\kontext-metallic texture.safetensors】{Make it metallic with a black background and a 3D perspective}
《45. Lineart to Realistic》【Kontext\kontext-line art to realistic.safetensors】{Convert this sketch into real life version, }
《46. Goohai - Enamel Badge》【Kontext\Goohai-Badge-kontext.safetensors】{Change the image to an enamel fridge magnet badge.A high-quality enamel refrigerator sticker with the [main pattern] printed on it.The main part is surrounded by exquisite decorative elements, such as flowers, clouds, grass, waves and other cartoon ornaments.The lustrous and brightly colored enamel color blocks, with gold metal wire cutting edges, have a jewel-like detail. The smooth polished surface.An artistic, harmonious and balanced picture with a simple and soft gradient background.All elements are seamlessly integrated, with a high sense of reality and great visual appeal.Best quality, masterpiece, high-definition image, single viewing angle.Modern culture and creative style, perfect for use as souvenirs or collector's stickers.}
《47. Goohai - Ice Glass》【Kontext\Guohai-Ice crystal glass-kontext.safetensors】{Change the image style to the frosted ice glass effect，An ice glass artwork created a beautiful reflection on the ice surface.}
《48. Goohai - One-click Backlight》【Kontext\Guohai-Auto lighting-Backlight-kontext.safetensors】{Just change the lighting of the picture to backlighting while keeping the facial features and composition of the characters unchanged.}
《49. Goohai - Auto Rim-Light Boost》【Kontext\Guohai-Auto lighting-Rim light boost-kontext.safetensors】{Just change the lighting of the picture to backlighting while keeping the facial features and composition of the characters unchanged.}
《50. Goohai - Breast Inflation》【Kontext\Guohai_Double color ball_Inflate_kontext.safetensors】{Change the breasts to huge breasts}
《51. Goohai - Max-Cup Breasts》【Kontext\Guohai_Double color ball_Max cup_kontext.safetensors】{Change the breasts to huge breasts}
《52. Goohai - Defocus HD Repair》【Kontext\Guohai-Out of focus blur repair_kontext.safetensors】{Removing the motion blur from the out-of-focus images makes the picture extremely clear}

"""
    
    # Pre-parsed option list
    OPTION_LIST = None
    
    @classmethod
    def get_options(cls):
        """Return the parsed option list, parsing only once"""
        if cls.OPTION_LIST is None:
            cls.OPTION_LIST = []
            pattern = r"《(.+?)》【(.+?)】{([^}]+)}"
            for line in cls.OPTIONS_STR.splitlines():
                line = line.strip()
                if not line:
                    continue
                match = re.match(pattern, line)
                if match:
                    display = match.group(1).strip()
                    lora = match.group(2).strip()
                    prompt = match.group(3).strip()
                    cls.OPTION_LIST.append((display, lora, prompt))
                else:
                    print(f"[GoohaiTools] Skipping unparseable line: {line}")
        return cls.OPTION_LIST
    
    @classmethod
    def INPUT_TYPES(cls):
        """Define input types"""
        options = cls.get_options()
        
        # Create dropdown options - standard ComfyUI way
        choices = []
        for display, _, _ in options:
            choices.append(display)
        
        return {
            "required": {
                # Standard dropdown definition
                "preset": (choices, {"default": choices[0] if choices else ""}),
            }
        }
    
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("lora", "prompt")
    FUNCTION = "switch"
    CATEGORY = "💧Goohai Toolbox/Model"
    
    def switch(self, preset):
        """Output the lora and prompt for the selection"""
        options = self.get_options()
        for name, lora, prompt in options:
            if name == preset:
                return (lora, prompt)
        
        # Fall back to the first option when no match
        if options:
            return (options[0][1], options[0][2])
        
        return ("", "")  # default: empty strings

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "KontextLoraSwitch": KontextLoraSwitch
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "KontextLoraSwitch": "Goohai - Kontext LoRA Switch"
}
