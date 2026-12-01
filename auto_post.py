import os
import json
import random
import urllib.parse
import requests

BLOG_ID = "7025519475962044241"
CLIENT_ID = "503317790299-2quvokt29iisgo9am9jiks5shch3qq8g.apps.googleusercontent.com"
CLIENT_SECRET = os.environ["BLOGGER_CLIENT_SECRET"].strip()
REFRESH_TOKEN = os.environ["BLOGGER_REFRESH_TOKEN"].strip()
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"].strip()

TOPICS = [
    "1970s retro gangster pinstripe suit portrait leaning on vintage muscle car at night",
    "Luxury dark monochrome emerald green fashion studio portrait with dramatic rim light",
    "Cinematic action hero portrait standing in rain at night with golden street light",
    "Ultra-realistic luxury supercar driver portrait in tailored suit with moody night bokeh",
    "8K cinematic urban streetwear portrait on neon-lit rooftop at dusk",
    "Royal vintage blazer fashion editorial portrait with warm sunset window shadows",
    "Cyberpunk futuristic leather jacket portrait with glowing orange and teal city lights",
    "Classic black suit luxury mansion entrance portrait with dramatic moody lighting"
]


def get_blogger_access_token():
    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "refresh_token": REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def get_candidate_models():
    list_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
    resp = requests.get(list_url, timeout=25)
    resp.raise_for_status()
    models = resp.json().get("models", [])
    skip = ("embedding", "vision", "aqa", "imagen", "veo", "tts", "robotics", "computer-use")
    valid = [
        m["name"]
        for m in models
        if "generateContent" in m.get("supportedGenerationMethods", [])
        and "gemini" in m["name"]
        and not any(s in m["name"] for s in skip)
    ]
    lite = [m for m in valid if "flash-lite" in m]
    flash = [m for m in valid if "flash" in m and "flash-lite" not in m]
    other = [m for m in valid if "flash" not in m]
    return lite + flash + other


def generate_prompt_post():
    topic = random.choice(TOPICS)
    system_instruction = (
        "You are an expert AI photo prompt writer for 'HSN AI Prompts'. "
        "Create a viral face-swap / identity-preserving photo editing prompt. "
        "Return ONLY valid JSON with keys: "
        "'title' (catchy uppercase-style SEO title, 5-8 words), "
        "'scene_prompt' (detailed 60-90 word cinematic portrait scene description matching the topic, specifying outfit, pose, lighting, camera lens, and mood), "
        "'negative_prompt' (comma-separated negative keywords like CGI appearance, artificial HDR, deformed hands, wrong face, cartoon, watermark), "
        "'image_query' (8-12 word English visual prompt for generating the vertical portrait preview image)."
    )
    payload = {
        "contents": [{"parts": [{"text": f"{system_instruction}\n\nTopic: {topic}"}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9},
    }
    for model_name in get_candidate_models():
        url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={GEMINI_API_KEY}"
        try:
            resp = requests.post(url, json=payload, timeout=25)
            if resp.ok:
                print("Success with model:", model_name)
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(raw_text)
            print(f"Skipping {model_name} ({resp.status_code})")
        except requests.RequestException as e:
            print(f"Timeout/error on {model_name}: {e}")
    raise RuntimeError("No working Gemini model responded in time.")


def build_post_html(data):
    encoded_q = urllib.parse.quote(data["image_query"])
    seed = random.randint(100, 99999)
    image_url = f"https://image.pollinations.ai/prompt/{encoded_q}?width=1024&height=1280&nologo=true&seed={seed}"

    face_lock = (
        "Edit the uploaded photo. This is the same real person. Keep the face 100% identical "
        "to the uploaded photo: same face shape, eyes, nose, lips, jawline, skin tone, hair, "
        "and natural marks. Do not change the face or make them look like anyone else. "
        "Preserve identity completely."
    )

    return (
        f'<div class="separator" style="clear: both; text-align: center;">'
        f'<img src="{image_url}" alt="{data["title"]}" />'
        f'</div>'
        f'<p>{face_lock}</p>'
        f'<p>{data["scene_prompt"]}</p>'
        f'<p>Negative Prompt:<br />{data["negative_prompt"]}</p>'
    )


def publish_to_blogger(access_token, data, html_content):
    url = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    post_body = {
        "kind": "blogger#post",
        "blog": {"id": BLOG_ID},
        "title": data["title"],
        "content": html_content,
        "labels": ["AI Photo", "Trending"],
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
    
