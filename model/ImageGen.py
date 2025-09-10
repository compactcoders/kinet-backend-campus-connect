# backend/model/ImageGen.py
import os
import hashlib
import math
import re
import requests
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
import wikipedia
from wikipedia.exceptions import DisambiguationError

# ------------------- CONFIG -------------------
HTTP_TIMEOUT = 8
STEM_KEYWORDS = [
    "algorithm", "data", "structure", "queue", "stack", "linked list", "tree", "graph",
    "database", "sql", "index", "join", "normalization", "machine learning", "neural",
    "regression", "classification", "clustering", "nlp", "artificial intelligence",
    "ai", "computer", "network", "protocol", "encryption", "hashing", "blockchain", "operating system"
]

IMAGE_SAVE_DIR = os.path.join(os.getcwd(), "generated_images")
os.makedirs(IMAGE_SAVE_DIR, exist_ok=True)

# ------------------- UTILITY FUNCTIONS -------------------
def is_stem_concept(concept: str) -> bool:
    concept_cleaned = re.sub(r"[^a-zA-Z0-9 ]", "", concept.lower())
    return any(k in concept_cleaned for k in STEM_KEYWORDS)

def get_wikipedia_summary(concept, max_lines=15, max_chars=4000):
    try:
        search_results = wikipedia.search(concept)
        if not search_results:
            return concept, f"No info found for {concept}."

        for result in search_results:
            try:
                page = wikipedia.page(result, auto_suggest=False)
                break
            except DisambiguationError as e:
                page = wikipedia.page(e.options[0])
                break

        raw_text = (page.summary or page.content.split('\n\n')[0]).replace("\n", " ").strip()

        if len(raw_text) > max_chars:
            raw_text = raw_text[:max_chars]

        sentences = re.split(r'(?<=[.!?]) +', raw_text)
        final_sentences, current_lines = [], 0
        for sentence in sentences:
            needed_lines = (len(sentence) // 80) + 1
            if current_lines + needed_lines > max_lines:
                break
            final_sentences.append(sentence)
            current_lines += needed_lines

        summary_text = " ".join(final_sentences).strip()
        return page.title, summary_text

    except Exception:
        return concept, f"No detailed info found for {concept}."

# ------------------- IMAGE GENERATION -------------------
def generate_ai_image(concept: str, summary: str) -> Image.Image:
    try:
        concept_clean = concept.lower().strip()

        if is_stem_concept(concept):
            if "machine learning" in concept_clean or "neural" in concept_clean:
                prompt = "neural network brain neurons artificial intelligence data visualization nodes connections"
            elif "algorithm" in concept_clean:
                prompt = "flowchart algorithm computer code programming logic diagram"
            elif "data" in concept_clean and "structure" in concept_clean:
                prompt = "data structure tree graph nodes programming computer science"
            elif "database" in concept_clean:
                prompt = "database server data storage tables connections technology"
            elif "network" in concept_clean:
                prompt = "computer network servers connections internet technology"
            else:
                tech_terms = [w for w in summary.lower().split() if w in ["algorithm", "data", "computer", "software", "system", "network", "code", "digital", "technology"]]
                prompt = f"{concept_clean} " + " ".join(tech_terms[:3]) + " technical diagram illustration"
        else:
            summary_words = re.findall(r'\b[a-zA-Z]{5,}\b', summary.lower())
            key_words = [w for w in summary_words[:8] if w not in ['which', 'these', 'their', 'there', 'where', 'while', 'through', 'should', 'would', 'could']]
            prompt = f"{concept_clean} " + " ".join(key_words[:4])

        prompt += " professional educational illustration clean modern detailed realistic"

        api_url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(prompt)}?width=512&height=512&model=flux&enhance=true"
        response = requests.get(api_url, timeout=45)
        response.raise_for_status()

        image = Image.open(BytesIO(response.content))
        return image

    except Exception:
        return create_concept_visual(concept, summary)

# ------------------- FALLBACK IMAGE -------------------
def create_concept_visual(concept: str, summary: str) -> Image.Image:
    img = Image.new('RGB', (512, 512), color='#f8fafc')
    draw = ImageDraw.Draw(img)
    concept_hash = hashlib.md5(concept.encode()).hexdigest()
    colors = []

    for i in range(3):
        color_val = int(concept_hash[i*6:(i+1)*6], 16)
        r = max(50, min(200, (color_val >> 16) & 255))
        g = max(50, min(200, (color_val >> 8) & 255))
        b = max(50, min(200, color_val & 255))
        colors.append(f"#{r:02x}{g:02x}{b:02x}")

    primary_color, secondary_color, accent_color = colors
    center_x, center_y = 256, 256

    if is_stem_concept(concept):
        draw.ellipse([center_x-25, center_y-25, center_x+25, center_y+25], fill=primary_color, outline='white', width=3)
        for i in range(6):
            angle = i * 60
            x = center_x + 120 * math.cos(math.radians(angle))
            y = center_y + 120 * math.sin(math.radians(angle))
            draw.line([center_x, center_y, x, y], fill=secondary_color, width=4)
            draw.ellipse([x-20, y-20, x+20, y+20], fill=accent_color, outline='white', width=2)
    else:
        for ring in range(3):
            radius = 80 + ring * 40
            nodes = 8 - ring * 2
            for i in range(nodes):
                angle = i * (360 / nodes) + ring * 30
                x = center_x + radius * math.cos(math.radians(angle))
                y = center_y + radius * math.sin(math.radians(angle))
                size = 30 - ring * 8
                color = colors[ring % 3]
                draw.ellipse([x-size, y-size, x+size, y+size], fill=color, outline='white', width=2)
    return img

# ------------------- MAIN FRONTEND FUNCTION -------------------
def generate_image(concept: str) -> str:
    """
    Generate an image for the given concept and save it to disk.
    Returns a local URL path usable by frontend.
    """
    title, summary = get_wikipedia_summary(concept)
    image_obj = generate_ai_image(concept, summary)

    # Save the image
    filename_hash = hashlib.md5(f"{concept}{summary}".encode()).hexdigest()
    output_path = os.path.join(IMAGE_SAVE_DIR, f"{filename_hash}.png")
    image_obj.save(output_path)

    # Return file path relative to backend root
    return f"/generated_images/{filename_hash}.png"
