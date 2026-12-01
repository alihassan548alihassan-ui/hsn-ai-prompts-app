import os
import json
import random
import urllib.parse
import requests
from google.oauth2 import service_account
from google.auth.transport.requests import Request

BLOG_ID = "7025519475962044241"
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
SERVICE_ACCOUNT_INFO = json.loads(os.environ["FIREBASE_SERVICE_ACCOUNT"])

TOPICS = [
    "3D Pixar-style viral character portrait with neon cyberpunk lighting",
    "Ultra-realistic luxury supercar cinematic night street photography",
    "8K hyper-detailed Islamic geometric & futuristic architecture concept",
    "Viral social media 3D miniature world inside a glowing glass sphere",
    "Cinematic action hero portrait in rain with dramatic golden rim light",
    "Aesthetic dark moody anime wallpaper with glowing orange and black tones",
    "Photorealistic product photography for luxury perfume with water splash",
    "Futuristic AI gaming setup room with neon orange LED ambiance"
]


def get_blogger_access_token():
    creds = service_account.Credentials.from_service_account_info(
        SERVICE_ACCOUNT_INFO,
        scopes=["https://www.googleapis.com/auth/blogger"],
    )
    creds.refresh(Request())
    return creds.token


def get_working_gemini_model():
    list_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
    resp = requests.get(list_url, timeout=30)
    resp.raise_for_status()
    models = resp.json().get("models", [])
    valid = [
        m["name"]
        for m in models
        if "generateContent" in m.get("supportedGenerationMethods", [])
        and "gemini" in m["name"]
        and "embedding" not in m["name"]
        and "vision" not in m["name"]
    ]
    for m in valid:
        if "flash" in m:
            return m
    return valid[0]


def generate_prompt_post():
    topic = random.choice(TOPICS)
    model_name = get_working_gemini_model()
    print("Using Gemini model:", model_name)

    system_instruction = (
        "You are an expert AI prompt engineer for the website 'HSN AI Prompts'. "
        "Create a viral, high-demand AI image generation prompt post. "
        "Return ONLY valid JSON with keys: "
        "'title' (catchy SEO blog post title), "
        "'category' (one label like 3D Art, Cinematic, Gaming, Wallpaper, Luxury), "
        "'prompt' (detailed, ready-to-copy Midjourney/Flux/Gemini image prompt, 50-80 words), "
        "'image_query' (short 6-10 word English visual description for thumbnail preview), "
        "'tips' (2 short sentences explaining how to customize the prompt for best results)."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": f"{system_instruction}\n\nTopic idea: {topic}"}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9},
    }

    resp = requests.post(url, json=payload, timeout=60)
    resp.raise_for_status()
    raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(raw_text)


def build_post_html(data):
    encoded_q = urllib.parse.quote(data["image_query"])
    seed = random.randint(100, 99999)
    image_url = f"https://image.pollinations.ai/prompt/{encoded_q}?width=1024&height=576&nologo=true&seed={seed}"

    prompt_escaped = (
        data["prompt"]
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )

    return f"""
<div style="font-family: 'Segoe UI', Roboto, Arial, sans-serif; color: #f5f5f5; background: #111111; border: 1px solid #ff6b00; border-radius: 12px; padding: 18px; max-width: 100%; box-sizing: border-box;">
  <div style="text-align: center; margin-bottom: 16px;">
    <img src="{image_url}" alt="{data['title']}" style="width: 100%; max-height: 480px; object-fit: cover; border-radius: 10px; border: 1px solid #333;" />
  </div>
  <h2 style="color: #ff6b00; font-size: 20px; margin: 0 0 10px 0;">AI Image Prompt</h2>
  <p style="color: #cccccc; font-size: 14px; margin: 0 0 12px 0;">Copy the prompt below and paste it into Gemini, Midjourney, Flux, or Leonardo AI:</p>
  <div id="hsnPromptBox" style="background: #1c1c1c; border-left: 4px solid #ff6b00; color: #ffffff; padding: 14px; border-radius: 8px; font-family: monospace; font-size: 14px; line-height: 1.6; user-select: all; margin-bottom: 12px;">
    {prompt_escaped}
  </div>
  <button onclick="navigator.clipboard.writeText(document.getElementById('hsnPromptBox').innerText); this.innerText='Copied!'; setTimeout(()=>this.innerText='Copy Prompt', 2000);" style="background: #ff6b00; color: #000000; font-weight: bold; border: none; padding: 10px 20px; border-radius: 8px; cursor: pointer; font-size: 14px;">
    Copy Prompt
  </button>
  <div style="margin-top: 18px; padding-top: 14px; border-top: 1px solid #2a2a2a;">
    <h3 style="color: #ff6b00; font-size: 16px; margin: 0 0 6px 0;">Customization Tip</h3>
    <p style="color: #d0d0d0; font-size: 14px; line-height: 1.6; margin: 0;">{data['tips']}</p>
  </div>
</div>
"""


def publish_to_blogger(access_token, data, html_content):
    url = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    post_body = {
        "kind": "blogger#post",
        "blog": {"id": BLOG_ID},
        "title": data["title"],
        "content": html_content,
        "labels": ["AI Prompts", data.get("category", "Featured")],
    }
    resp = requests.post(url, headers=headers, json=post_body, timeout=30)
    resp.raise_for_status()
    return resp.json().get("url")


if __name__ == "__main__":
    token = get_blogger_access_token()
    post_data = generate_prompt_post()
    html = build_post_html(post_data)
    live_url = publish_to_blogger(token, post_data, html)
    print("Published successfully:", live_url)
    
