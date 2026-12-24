#!/bin/bash
# bash Pipeline/generation/local3d/install.sh code|models|others : the generators of highs, all inside Tools/local3d/ (git ignores it). What it needs: README.md.
#   code     ComfyUI (official repository) and its own Python 3.12 with PyTorch for CUDA 13.0; Tools/mesh-venv and Tools/uv-relax-lib when they are missing
#   models   the weights of TRELLIS.2 packed by Comfy-Org, 13 GB; a file that is there with its full size is not loaded again
#   others   Pixal3D (one picture, and four views) and Direct3D-V3 1.1 as well, 33 GB more: needed for the highs of creatures
# Licences, read in December 2026: Direct3D-V3, Pixal3D and TRELLIS.2 are MIT, their picture encoder DINOv3 has Meta's own licence. Hunyuan3D is left out on purpose: its licence forbids
# the use of the results in the European Union, the United Kingdom and South Korea.
set -e
cd "$(dirname "$0")/../../.."
HOME3D="$PWD/Tools/local3d"
mkdir -p "$HOME3D"
export UV_CACHE_DIR="$PWD/Tools/uv-cache" HF_HOME="$HOME3D/hf" PYTHONUTF8=1

if [ "$1" = code ]; then
  if [ ! -d "$HOME3D/ComfyUI" ]; then                      # the version the scripts were written against (0.50.0): a newer one may name its parts differently
    git init -q "$HOME3D/ComfyUI"
    git -C "$HOME3D/ComfyUI" fetch -q --depth 1 https://github.com/Comfy-Org/ComfyUI.git 25c0ed2844592eb4cf4a49513dd3822c0d4991e5
    git -C "$HOME3D/ComfyUI" checkout -q FETCH_HEAD
  fi
  [ -d "$HOME3D/venv" ] || uv venv --python 3.12 "$HOME3D/venv"
  uv pip install --python "$HOME3D/venv/Scripts/python.exe" torch==2.14.1 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu130
  uv pip install --python "$HOME3D/venv/Scripts/python.exe" -r "$HOME3D/ComfyUI/requirements.txt" trimesh
  if [ ! -d Tools/mesh-venv ]; then                        # these two serve the other prop scripts as well: made only when missing, with the versions the scripts were written with
    uv venv --python 3.13 --seed Tools/mesh-venv
    uv pip install --python Tools/mesh-venv/Scripts/python.exe pymeshlab==2025.7.post1 scikit-image==0.26.0 scipy pillow numpy
  fi
  [ -d Tools/uv-relax-lib ] || uv pip install --python 3.13 --target Tools/uv-relax-lib numba==0.62.1 libigl==2.6.3
  "$HOME3D/venv/Scripts/python.exe" -c "import torch; print('torch', torch.__version__, 'cuda', torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
elif [ "$1" = models ] || [ "$1" = others ]; then
  get() {                                                  # get REPO FILE [NAME]: into the folder of ComfyUI with the same name
    local to="$HOME3D/models/${3:-$2}" url="https://huggingface.co/Comfy-Org/$1/resolve/main/$2"
    local size; size=$(curl -sIL "$url" | tr -d '\r' | awk 'tolower($1)=="content-length:"{n=$2} END{print n}')
    mkdir -p "$(dirname "$to")"
    if [ -f "$to" ] && [ "$(stat -c %s "$to")" = "$size" ]; then echo "there: $2"; return; fi
    curl -sSL --retry 5 --retry-delay 5 -C - -o "$to.part" "$url"
    [ "$(stat -c %s "$to.part")" = "$size" ] || { echo "WRONG SIZE: $2"; return 1; }
    mv "$to.part" "$to"; echo "loaded: $2 ($((size / 1000000)) MB)"
  }
  get TRELLIS.2 diffusion_models/trellis_2_bf16.safetensors
  get TRELLIS.2 clip_vision/dino_v3_vit_l.safetensors
  get TRELLIS.2 vae/trellis_2_shape_vae_bf16.safetensors
  get BiRefNet background_removal/birefnet.safetensors
  if [ "$1" = others ]; then
    for r in 512 1024 1536; do get Direct3D-v3 "diffusion_models/direct3d_v3_1.1_${r}_bf16.safetensors"; done
    get Direct3D-v3 clip_vision/dino_v3_vit_h_bf16.safetensors
    get Pixal3D diffusion_models/pixal3d_bf16.safetensors
    get Pixal3D diffusion_models/pixal3d_multiview_bf16.safetensors           # front, left, back and right in one generation
    get Pixal3D clip_vision/dino_v3_L_naf_fp32.safetensors
    get MoGe geometry_estimation/moge_2_vitl_normal_fp16.safetensors
  fi
  echo "all models are there"
else
  echo "code, models or others"; exit 1
fi
