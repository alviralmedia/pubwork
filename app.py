"""
Restaurant Article Generator & WordPress Publisher
A beginner-friendly web app that:
1. Researches a restaurant using web search
2. Generates a professional article using Claude AI
3. Publishes it directly to your WordPress site
"""

from flask import Flask, render_template, request, jsonify
import anthropic
import requests
from duckduckgo_search import DDGS

app = Flask(__name__)


# ── Homepage ──────────────────────────────────────────────────────────────────

@app.route("/")
def home():
    return render_template("index.html")


# ── Generate & Publish ────────────────────────────────────────────────────────

@app.route("/generate", methods=["POST"])
def generate():
    data = request.json

    # Grab form values
    restaurant_name = data.get("restaurant_name", "").strip()
    article_title = data.get("article_title", "").strip()
    claude_api_key = data.get("claude_api_key", "").strip()
    wp_url = data.get("wp_url", "").strip().rstrip("/")
    wp_username = data.get("wp_username", "").strip()
    wp_app_password = data.get("wp_app_password", "").strip()
    publish = data.get("publish", False)

    if not restaurant_name or not article_title or not claude_api_key:
        return jsonify({"error": "Restaurant name, article title, and Claude API key are required."}), 400

    # ── Step 1: Research the restaurant ───────────────────────────────────
    try:
        research = search_restaurant(restaurant_name)
    except Exception as e:
        return jsonify({"error": f"Research failed: {str(e)}"}), 500

    # ── Step 2: Generate the article ──────────────────────────────────────
    try:
        article_html = generate_article(claude_api_key, restaurant_name, article_title, research)
    except Exception as e:
        return jsonify({"error": f"Article generation failed: {str(e)}"}), 500

    # ── Step 3: Publish to WordPress (if requested) ───────────────────────
    wp_result = None
    if publish:
        if not wp_url or not wp_username or not wp_app_password:
            return jsonify({
                "article": article_html,
                "error": "WordPress credentials are required to publish."
            }), 400
        try:
            wp_result = publish_to_wordpress(
                wp_url, wp_username, wp_app_password,
                article_title, article_html
            )
        except Exception as e:
            return jsonify({
                "article": article_html,
                "error": f"Publishing failed: {str(e)}"
            }), 500

    return jsonify({
        "article": article_html,
        "published": wp_result
    })


# ── Helper: Search for restaurant info ────────────────────────────────────────

def search_restaurant(name):
    """Search the web for restaurant information using DuckDuckGo."""
    results = []
    with DDGS() as ddgs:
        # Run two searches for broader coverage
        for query in [f"{name} restaurant", f"{name} menu reviews"]:
            for r in ddgs.text(query, max_results=8):
                results.append(f"- {r['title']}: {r['body']}")

    return "\n".join(results)


# ── Helper: Generate article with Claude ──────────────────────────────────────

def generate_article(api_key, restaurant_name, article_title, research):
    """Use Claude AI to write a news/editorial article in HTML."""
    client = anthropic.Anthropic(api_key=api_key)

    prompt = f"""You are a professional food journalist. Write a news/editorial style article about the restaurant below.

RESTAURANT NAME: {restaurant_name}
ARTICLE TITLE: {article_title}

RESEARCH DATA:
{research}

RULES:
- Write in a journalistic, news/editorial tone
- Output ONLY the inner HTML content (no <html>, <head>, <body>, or <article> tags)
- Start with the article title as an <h1>
- Use <h2> for section headings and <p> for paragraphs
- Include factual details: location, hours, menu highlights, owner backstory, what makes it special
- Include real reviewer quotes if found in the research
- End with the restaurant address and phone number
- Do NOT make up facts that are not in the research data
- Keep it between 500-800 words
"""

    message = client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}]
    )

    return message.content[0].text


# ── Helper: Publish to WordPress ──────────────────────────────────────────────

def publish_to_wordpress(wp_url, username, app_password, title, content):
    """Publish an article to WordPress using the REST API."""
    endpoint = f"{wp_url}/wp-json/wp/v2/posts"

    response = requests.post(
        endpoint,
        auth=(username, app_password),
        json={
            "title": title,
            "content": content,
            "status": "publish"
        },
        timeout=30
    )

    if response.status_code == 201:
        post_data = response.json()
        return {
            "id": post_data["id"],
            "url": post_data["link"],
            "status": post_data["status"]
        }
    else:
        raise Exception(f"WordPress returned status {response.status_code}: {response.text}")


# ── Run the app ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(debug=True, port=5000)
