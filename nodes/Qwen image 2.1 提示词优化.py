from __future__ import annotations

import asyncio
import importlib.metadata
import importlib.util
import json
import platform
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import folder_paths
from aiohttp import web
from server import PromptServer

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _ensure_llm_folder_registry() -> None:
    """Match llama-cpp's LLM registry, while remaining usable without that node."""
    registry = getattr(folder_paths, "folder_names_and_paths", {})
    if "LLM" not in registry:
        roots = [
            str(Path(folder_paths.models_dir) / "LLM"),
            str(Path(folder_paths.models_dir) / "llm"),
        ]
        folder_paths.folder_names_and_paths["LLM"] = (roots, {".gguf"})
    else:
        roots, extensions = registry["LLM"]
        roots = list(roots)
        extensions = set(extensions)
        for root in (
            str(Path(folder_paths.models_dir) / "LLM"),
            str(Path(folder_paths.models_dir) / "llm"),
        ):
            if root not in roots:
                roots.append(root)
        extensions.add(".gguf")
        folder_paths.folder_names_and_paths["LLM"] = (roots, extensions)


_ensure_llm_folder_registry()

_LLAMA_CPP_MIN_VERSION = (0, 3, 48)
_LLAMA_CPP_RELEASES_URL = "https://github.com/JamePeng/llama-cpp-python/releases"
_LLAMA_CPP_API_URL = "https://api.github.com/repos/JamePeng/llama-cpp-python/releases?per_page=100"
_LLAMA_CPP_INSTALL_LOCK = asyncio.Lock()


def _version_tuple(value: str) -> tuple[int, int, int]:
    match = re.match(r"\s*(\d+)\.(\d+)\.(\d+)", str(value or ""))
    return tuple(map(int, match.groups())) if match else (0, 0, 0)


def _llama_install_target() -> dict[str, str | bool]:
    system = platform.system()
    machine = platform.machine().casefold()
    python_tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    result: dict[str, str | bool] = {
        "supported": False,
        "system": system,
        "machine": platform.machine(),
        "python_tag": python_tag,
        "release_url": _LLAMA_CPP_RELEASES_URL,
    }
    if system == "Darwin" and machine in {"arm64", "aarch64"}:
        result.update({
            "supported": True,
            "backend": "metal",
            "tag_marker": "-metal-macos-",
            "wheel_suffix": f"-{python_tag}-{python_tag}-macosx_11_0_arm64.whl",
        })
        return result
    if system == "Windows" and machine in {"amd64", "x86_64"}:
        os_marker, wheel_platform = "-win-", "win_amd64"
    elif system == "Linux" and machine in {"amd64", "x86_64"}:
        os_marker, wheel_platform = "-linux-", "linux_x86_64"
    else:
        result["reason"] = "No official wheel can be auto-selected for this system or CPU architecture."
        return result
    try:
        import torch
        cuda_version = str(torch.version.cuda or "")
    except Exception:
        cuda_version = ""
    cuda_match = re.match(r"(\d+)\.(\d+)", cuda_version)
    if not cuda_match:
        result["reason"] = "No PyTorch CUDA environment detected; cannot safely pick a GPU wheel."
        return result
    backend = f"cu{cuda_match.group(1)}{cuda_match.group(2)}"
    result.update({
        "supported": True,
        "backend": backend,
        "cuda": cuda_version,
        "tag_marker": f"-{backend}{os_marker}",
        "wheel_suffix": f"-{python_tag}-{python_tag}-{wheel_platform}.whl",
    })
    return result


def _llama_dependency_status() -> dict[str, object]:
    target = _llama_install_target()
    try:
        installed_version = importlib.metadata.version("llama-cpp-python")
    except importlib.metadata.PackageNotFoundError:
        installed_version = ""
    reasons: list[str] = []
    if not installed_version:
        reasons.append("llama-cpp-python is not installed")
    elif _version_tuple(installed_version) < _LLAMA_CPP_MIN_VERSION:
        reasons.append(f"Current llama-cpp-python version: {installed_version}")
    if importlib.util.find_spec("diskcache") is None:
        reasons.append("Missing runtime dependency: diskcache")
    return {
        **target,
        "installed_version": installed_version or None,
        "needs_install": bool(reasons),
        "reason": "; ".join(reasons) or "dependencies OK",
        "minimum_version": "0.3.48",
    }


def _find_llama_wheel(target: dict[str, object]) -> tuple[str, str]:
    request = urllib.request.Request(
        _LLAMA_CPP_API_URL,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "Goohaitools-comfyui"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        releases = json.load(response)
    marker = str(target["tag_marker"]).casefold()
    suffix = str(target["wheel_suffix"]).casefold()
    for release in releases:
        if release.get("draft") or release.get("prerelease"):
            continue
        tag = str(release.get("tag_name", ""))
        if marker not in tag.casefold():
            continue
        for asset in release.get("assets", []):
            name = str(asset.get("name", ""))
            url = str(asset.get("browser_download_url", ""))
            if name.casefold().endswith(suffix) and url.startswith(
                "https://github.com/JamePeng/llama-cpp-python/releases/download/"
            ):
                return url, name
    raise RuntimeError("No wheel fully matching this system, Python and CUDA was found on the official release page.")


def _install_llama_cpp() -> dict[str, object]:
    target = _llama_install_target()
    if not target.get("supported"):
        raise RuntimeError(str(target.get("reason") or "This environment does not support auto-install."))
    wheel_url, wheel_name = _find_llama_wheel(target)
    command = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--upgrade",
        "--force-reinstall",
        "--no-deps",
        "--disable-pip-version-check",
        "--no-input",
        "diskcache",
        wheel_url,
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=900,
        check=False,
    )
    output = "\n".join(part.strip() for part in (completed.stdout, completed.stderr) if part.strip())
    if completed.returncode != 0:
        raise RuntimeError(f"pip install failed (exit code {completed.returncode}):\n{output[-4000:]}")
    return {
        "success": True,
        "wheel": wheel_name,
        "message": "llama-cpp-python installed. Fully restart ComfyUI before using this node.",
    }


@PromptServer.instance.routes.get("/goohai/qwen_image_prompt_optimizer/llama_status")
async def qwen_image_llama_status(_request):
    return web.json_response(_llama_dependency_status())


@PromptServer.instance.routes.post("/goohai/qwen_image_prompt_optimizer/install_llama")
async def qwen_image_install_llama(request):
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if payload.get("confirm") is not True:
        return web.json_response({"success": False, "message": "Install request missing user confirmation."}, status=400)
    if _LLAMA_CPP_INSTALL_LOCK.locked():
        return web.json_response({"success": False, "message": "An install task is already running."}, status=409)
    async with _LLAMA_CPP_INSTALL_LOCK:
        try:
            result = await asyncio.to_thread(_install_llama_cpp)
            return web.json_response(result)
        except Exception as error:
            return web.json_response({
                "success": False,
                "message": str(error),
                "release_url": _LLAMA_CPP_RELEASES_URL,
            }, status=500)

from resources.qwen_image_runtime import (
    I2I_SYSTEM_PROMPT,
    REVERSE_SYSTEM_PROMPT,
    T2I_SYSTEM_PROMPT,
    QwenImageRuntime,
    append_transparency,
    collect_images,
    prompt_text_from_result,
    json_text_from_result,
    reverse_prompt_instruction,
    rewrite_user_prompt_for_transparency,
    _rewrite_language_rules,
)


def _models_dir() -> str:
    return str(Path(folder_paths.models_dir))


def _all_choices() -> tuple[list[str], list[str]]:
    all_llms = folder_paths.get_filename_list("LLM")
    return (
        [name for name in all_llms if "mmproj" not in name.casefold()],
        [name for name in all_llms if "mmproj" in name.casefold()],
    )


def _preferred(choices: list[str], marker: str) -> str:
    marker = marker.casefold()
    return next((item for item in choices if marker in item.casefold()), choices[0])


def _resolve(display: str, mmproj: bool) -> str:
    path = folder_paths.get_full_path("LLM", display)
    if path is None:
        raise ValueError(f"Selected model not found: {display}")
    is_mmproj = "mmproj" in Path(display).name.casefold()
    if is_mmproj != bool(mmproj):
        raise ValueError(f"Model type mismatch: {display}")
    return path


class QwenImagePromptOptimizer:
    @classmethod
    def INPUT_TYPES(cls):
        t2i, mmproj = _all_choices()
        if not t2i:
            t2i = ["No GGUF models found"]
        if not mmproj:
            mmproj = ["No mmproj GGUF models found"]
        return {
            "required": {
                "user_prompt": ("STRING", {"default": "", "multiline": True, "dynamicPrompts": False}),
                "t2i_model": (t2i, {"default": _preferred(t2i, "PE-T2I")}),
                "i2i_model": (t2i, {"default": _preferred(t2i, "PE-I2I")}),
                "vision_model": (mmproj, {"default": _preferred(mmproj, "PE-I2I")}),
                "output_language": (["auto", "Chinese", "English"], {"default": "auto"}),
                "transparent_bg": ("BOOLEAN", {"default": False}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFF}),
                "seed_mode": (["fixed", "random"], {"default": "fixed"}),
                "unload_mode": (["auto", "keep loaded", "unload after run", "unload before+after run"], {"default": "auto"}),
            },
            "optional": {
                **{f"image_{index:02d}": ("IMAGE",) for index in range(1, 11)},
                "custom_skill": ("STRING", {
                    "forceInput": True,
                    "tooltip": "Connect a custom skill or a simple requirement as the system prompt; when unconnected or empty the built-in system prompt is used. Output format is handled by the node; output language and transparent background are still node-controlled.",
                }),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
                "goohai_bypass": ("BOOLEAN", {"default": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "BOOLEAN")
    RETURN_NAMES = ("prompt", "json", "is_reverse")
    FUNCTION = "optimize"
    CATEGORY = "💧Goohai Toolbox/Prompt"

    @classmethod
    def IS_CHANGED(cls, seed=0, **kwargs):
        return max(0, min(0xFFFFFFFF, int(seed)))

    def optimize(
        self,
        user_prompt,
        t2i_model,
        i2i_model,
        vision_model,
        output_language,
        transparent_bg,
        seed,
        seed_mode="fixed",
        unload_mode="auto",
        unique_id=None,
        custom_skill=None,
        goohai_bypass=False,
        **kwargs,
    ):
        if goohai_bypass:
            user_prompt = "" if user_prompt is None else str(user_prompt)
            return (user_prompt, user_prompt, False)

        if isinstance(unload_mode, bool):
            unload_mode = "unload after run" if unload_mode else "keep loaded"
        images = collect_images(kwargs)
        has_images = bool(images)
        reverse_mode = has_images and not str(user_prompt or "").strip()
        if reverse_mode:
            model_display = t2i_model
            base_system = REVERSE_SYSTEM_PROMPT
            prompt_input = reverse_prompt_instruction(bool(transparent_bg))
        elif has_images:
            model_display = i2i_model
            base_system = I2I_SYSTEM_PROMPT
            prompt_input = str(user_prompt or "").strip()
        else:
            model_display = t2i_model
            base_system = T2I_SYSTEM_PROMPT
            prompt_input = str(user_prompt or "").strip()

        if transparent_bg and not reverse_mode:
            prompt_input = rewrite_user_prompt_for_transparency(user_prompt, True)

        custom_system = str(custom_skill or "")
        normalized_skill = " ".join(custom_system.lstrip("\ufeff").split())
        if normalized_skill and normalized_skill != " ".join(base_system.split()):
            base_system = (
                "Optimize the image prompt using these requirements:\n\n"
                + custom_system
                + "\n\nNODE OUTPUT CONTRACT (overrides conflicting format instructions): "
                'Return only JSON: {"rewritten_prompt":"complete final image prompt",'
                '"wh_ratio":"requested width:height ratio or empty string"'
                + (',"ratio_follow":"canvas image tag, e.g. <image1>, or empty string"'
                   if has_images and not reverse_mode else "")
                + "}. rewritten_prompt must be non-empty. No analysis or Markdown fences. "
                + ("ratio_follow is the exact tag of the supplied canvas image, such as "
                   "<image1>, whose aspect ratio should be followed when no explicit ratio "
                   "is requested. Never fill both wh_ratio and ratio_follow; leave "
                   "ratio_follow empty if wh_ratio is specified or no canvas image applies. "
                   if has_images and not reverse_mode else "")
                + "Put all requested content inside rewritten_prompt."
            )
        system_prompt = _rewrite_language_rules(
            base_system,
            output_language,
            str(user_prompt or ""),
            transparent_background=bool(transparent_bg),
            reverse_mode=reverse_mode,
        )
        model_path = _resolve(model_display, mmproj=False)
        mmproj_path = _resolve(vision_model, mmproj=True)

        seed = max(0, min(0xFFFFFFFF, int(seed)))

        result = QwenImageRuntime.complete(
            model_path=model_path,
            mmproj_path=mmproj_path,
            system_prompt=system_prompt,
            user_prompt=prompt_input,
            images=images,
            prompt_mode="I2I" if (has_images and not reverse_mode) else "T2I",
            seed=seed,
            unload_mode=unload_mode,
            reverse_mode=reverse_mode,
            output_language=output_language,
            original_user_prompt=str(user_prompt or ""),
            transparent_background=bool(transparent_bg),
        )
        return {
            "ui": {"seed": [seed]},
            "result": (
                prompt_text_from_result(result, bool(transparent_bg)),
                json_text_from_result(result, bool(transparent_bg)),
                reverse_mode,
            ),
        }


NODE_CLASS_MAPPINGS = {"QwenImagePromptOptimizer": QwenImagePromptOptimizer}
NODE_DISPLAY_NAME_MAPPINGS = {"QwenImagePromptOptimizer": "Qwen Image 2.1 Prompt Optimizer"}
