"""
image_gen.py - Pollinations.ai Image Generation (FREE, no API key)
"""
import os
import re
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def generate_image(
    prompt: str,
    save_path: Path,
    width: int = 1024,
    height: int = 576,
) -> bool:
    """
    Generate image using Pollinations.ai (FREE, no API key needed).
    """
    try:
        # Pollinations.ai URL - works with any prompt
        encoded_prompt = prompt.replace(' ', '%20').replace('?', '%3F').replace('&', '%26')
        url = f"https://image.pollinations.ai/prompt/{encoded_prompt}"
        url += f"?width={width}&height={height}&nologo=true"
        
        print(f"📸 Generating: {prompt[:50]}...")
        
        response = requests.get(url, timeout=60)
        
        if response.status_code == 200:
            save_path.parent.mkdir(parents=True, exist_ok=True)
            with open(save_path, 'wb') as f:
                f.write(response.content)
            print(f"✅ Image saved: {save_path}")
            return True
        else:
            print(f"❌ Image generation failed: {response.status_code}")
            return False

    except Exception as e:
        print(f"❌ Image generation error: {e}")
        return False


def safe_filename(title: str, ext: str = ".png") -> str:
    """Generate safe filename from title"""
    s = title.strip().lower()
    s = re.sub(r"[^a-z0-9 _-]+", "", s)
    s = re.sub(r"\s+", "_", s).strip("_")
    return (s or "image") + ext