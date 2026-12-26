"""
AI-Powered Research & Recommendation Agent
--------------------------------------------
Flask web app that takes a company name, pulls a handful of live web
snippets about it (via DuckDuckGo's HTML endpoint - no API key needed),
and feeds that context to Google's Gemini API (free tier) to generate a
structured intelligence report:

  1. Company Overview
  2. Key Business Information
  3. Potential Business Challenges
  4. AI Opportunities
  5. Personalized CEO Pitch

Setup:
  1. Get a free Gemini API key from https://aistudio.google.com/apikey
  2. Set it as an environment variable before running:
        export GEMINI_API_KEY="your-key-here"
     (On Windows PowerShell:  $env:GEMINI_API_KEY="your-key-here")
  3. pip install flask requests beautifulsoup4
  4. python app.py
  5. Open http://127.0.0.1:5000
"""

import os
import re
import json
import time
import traceback

import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"

# Groq is a free, fast alternative with a generous no-billing-required
# rate limit. If GROQ_API_KEY is set, it's used INSTEAD of Gemini -
# handy if your Gemini project's free-tier quota is 0 (a Google-side
# account/project setting, not a bug in this app).
# Get a free key in ~30 seconds at: https://console.groq.com/keys
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_BASE = "https://api.groq.com/openai/v1"
GROQ_MODEL = os.environ.get("GROQ_MODEL", "").strip() or "openai/gpt-oss-120b"

# Cache of the model name that's confirmed to work, so we don't
# re-probe on every single request.
_WORKING_MODEL = {"name": None}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/122.0 Safari/537.36"
}


def list_available_models():
    """Ask Google which models this API key can actually call."""
    try:
        resp = requests.get(
            f"{GEMINI_BASE}/models",
            params={"key": GEMINI_API_KEY},
            timeout=15,
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        names = []
        for m in data.get("models", []):
            methods = m.get("supportedGenerationMethods", [])
            if "generateContent" in methods:
                names.append(m["name"].split("/", 1)[-1])  # strip "models/" prefix
        return names
    except Exception:
        return []


def resolve_model():
    """
    Return the model name to use. No more slow multi-model probing -
    that was adding 20-160+ seconds to the FIRST request (each of up
    to 8 candidate models was tested one by one with a 20s timeout).

    We just pin a single fast, cheap, reliable model. If you set
    GEMINI_MODEL as an env var, that's used instead.
    """
    if _WORKING_MODEL["name"]:
        return _WORKING_MODEL["name"]

    model_name = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-2.0-flash"
    _WORKING_MODEL["name"] = model_name
    return model_name


# ----------------------------------------------------------------------
# Step 1: Free web research via DuckDuckGo HTML search (no API key)
# ----------------------------------------------------------------------
def web_search(query, max_results=5):
    """
    Scrape DuckDuckGo's lite HTML search results for a query.
    Returns a list of {title, snippet, url} dicts.
    No API key required. If it fails for any reason, returns [].
    """
    results = []
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers=HEADERS,
            timeout=10,
        )
        soup = BeautifulSoup(resp.text, "html.parser")
        for result in soup.select(".result")[:max_results]:
            title_el = result.select_one(".result__title")
            snippet_el = result.select_one(".result__snippet")
            link_el = result.select_one(".result__url")
            title = title_el.get_text(strip=True) if title_el else ""
            snippet = snippet_el.get_text(strip=True) if snippet_el else ""
            url = link_el.get_text(strip=True) if link_el else ""
            if title or snippet:
                results.append({"title": title, "snippet": snippet, "url": url})
    except Exception:
        # Fail silently - the report can still be generated from the
        # model's own knowledge if search is unavailable.
        pass
    return results


def gather_research(company_name):
    """
    Runs a handful of targeted searches to build a context bundle
    for the LLM: overview, news, expansion, and challenges.
    """
    queries = [
        f"{company_name} company overview business",
        f"{company_name} recent news",
    ]

    bundle = []
    for q in queries:
        hits = web_search(q, max_results=4)
        for h in hits:
            line = f"- {h['title']}: {h['snippet']} ({h['url']})"
            bundle.append(line)

    if not bundle:
        return "No live web results could be retrieved. Rely on general knowledge and clearly flag any uncertain or potentially outdated facts."

    # De-duplicate and cap size so we don't blow the prompt budget
    seen = set()
    deduped = []
    for line in bundle:
        if line not in seen:
            seen.add(line)
            deduped.append(line)
    return "\n".join(deduped[:30])


# ----------------------------------------------------------------------
# Step 2: Build the prompt and call Gemini
# ----------------------------------------------------------------------
def build_prompt(company_name, research_context):
    return f"""You are an AI business research analyst preparing an intelligence
report on the company "{company_name}" (likely a real estate / infrastructure
/ or other business - infer the correct industry from the evidence below).

Here is raw web research gathered about the company (may be incomplete or
slightly outdated - use judgement, and do not invent specific numbers you
are not reasonably confident about):

--- RESEARCH CONTEXT START ---
{research_context}
--- RESEARCH CONTEXT END ---

Using this context plus your own general knowledge, produce a structured
report. Be SPECIFIC to this company - never give generic filler that could
apply to any company. If certain details are unavailable, say so briefly
rather than fabricating specifics.

Return your answer as a single valid JSON object with EXACTLY these keys,
and nothing outside the JSON:

{{
  "overview": {{
    "what_they_do": "...",
    "industry": "...",
    "scale": "...",
    "geographic_presence": "..."
  }},
  "key_business_info": {{
    "major_offerings": ["...", "..."],
    "recent_developments": ["...", "..."],
    "expansion_plans": ["...", "..."],
    "important_public_info": ["...", "..."]
  }},
  "challenges": [
    {{"challenge": "...", "reasoning": "..."}},
    {{"challenge": "...", "reasoning": "..."}}
  ],
  "ai_opportunities": [
    {{"area": "...", "recommendation": "...", "why_it_fits_this_company": "..."}},
    {{"area": "...", "recommendation": "...", "why_it_fits_this_company": "..."}}
  ],
  "ceo_pitch": {{
    "subject_line": "...",
    "why_we_reached_out": "...",
    "opportunities_identified": "...",
    "recommended_solutions": "...",
    "closing_call_to_action": "..."
  }}
}}

Guidelines:
- challenges: include 3-5 items, covering operational bottlenecks, sales
  challenges, and customer experience challenges where relevant to this
  specific company. Each must have concrete reasoning tied to evidence
  or well-founded industry logic, not generic statements.
- ai_opportunities: include 4-6 items covering areas like automation,
  customer engagement, sales, operations, analytics, and document
  processing - but ONLY where genuinely relevant to this company's
  business model. Each recommendation must be specific enough that it
  could not be copy-pasted onto an unrelated company.
- ceo_pitch: write it as flowing prose paragraphs (not bullet lists),
  professional and consultative in tone, roughly one page's worth of
  content when combined (350-500 words total across the fields).
- Output ONLY the JSON object. No markdown code fences, no commentary.
"""


def build_compare_prompt(company_a, context_a, company_b, context_b):
    return f"""You are an AI business research analyst comparing two companies
head-to-head for a business development team deciding how to prioritize
outreach: "{company_a}" versus "{company_b}".

Here is raw web research gathered about each company (may be incomplete or
slightly outdated - use judgement, and do not invent specific numbers you
are not reasonably confident about):

--- RESEARCH ON {company_a} ---
{context_a}
--- END RESEARCH ON {company_a} ---

--- RESEARCH ON {company_b} ---
{context_b}
--- END RESEARCH ON {company_b} ---

Using this context plus your own general knowledge, produce a structured
head-to-head comparison. Be SPECIFIC to these two companies - never give
generic filler that could apply to any pair of companies. If certain
details are unavailable, say so briefly rather than fabricating specifics.

Return your answer as a single valid JSON object with EXACTLY these keys,
and nothing outside the JSON:

{{
  "company_a": "{company_a}",
  "company_b": "{company_b}",
  "market_position": {{
    "{company_a}": "...",
    "{company_b}": "...",
    "comparison_summary": "..."
  }},
  "strengths": {{
    "{company_a}": ["...", "..."],
    "{company_b}": ["...", "..."]
  }},
  "weaknesses": {{
    "{company_a}": ["...", "..."],
    "{company_b}": ["...", "..."]
  }},
  "ai_opportunities": {{
    "{company_a}": ["...", "..."],
    "{company_b}": ["...", "..."]
  }},
  "ai_readiness": {{
    "{company_a}": {{"score_out_of_10": 0, "reasoning": "..."}},
    "{company_b}": {{"score_out_of_10": 0, "reasoning": "..."}},
    "more_ai_ready": "...",
    "why": "..."
  }},
  "overall_verdict": "..."
}}

Guidelines:
- market_position: describe each company's positioning (premium vs mass
  market, regional vs national, residential vs mixed-use, etc.) and then
  a 2-3 sentence comparison_summary contrasting the two directly.
- strengths / weaknesses: 3-4 bullet points per company, specific to
  their actual business (scale, project types, brand reputation,
  financial position, geographic footprint, etc.) - not generic
  statements that could apply to any real estate company.
- ai_opportunities: 3-4 bullets per company, specific to gaps or needs
  suggested by their business model and any evidence of current
  digital/tech maturity found in the research.
- ai_readiness: score each company 0-10 based on evidence of existing
  tech adoption (apps, CRM, virtual tours, chatbots, digital sales
  tools, data analytics use) found in the research or reasonably
  inferred from company size/sophistication. Justify each score in
  1-2 sentences. Then state which company is more AI-ready overall
  and why in 2-3 sentences.
- overall_verdict: a 2-3 sentence closing summary of which company
  represents the stronger opportunity and for what reason.
- Output ONLY the JSON object. No markdown code fences, no commentary.
"""

def call_groq(prompt):
    payload = {
        "model": GROQ_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.4,
        "max_tokens": 4096,
    }
    # gpt-oss models reason before answering; keep that short so the
    # JSON report fits within max_tokens.
    if GROQ_MODEL.startswith("openai/gpt-oss"):
        payload["reasoning_effort"] = "low"
    response = requests.post(
        f"{GROQ_BASE}/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        json=payload,
        timeout=90,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Groq API Error: {response.text}")
    data = response.json()
    return data["choices"][0]["message"]["content"]


def call_gemini_only(prompt):
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is not set."
        )

    model_name = resolve_model()

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": prompt
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 8192
        }
    }

    response = requests.post(
        f"{GEMINI_BASE}/models/{model_name}:generateContent?key={GEMINI_API_KEY}",
        json=payload,
        timeout=90
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"Gemini API Error: {response.text}"
        )

    data = response.json()

    return data["candidates"][0]["content"]["parts"][0]["text"]


def call_gemini(prompt):
    """
    Entry point used by the routes. Tries Groq first if GROQ_API_KEY is
    set (fast, free, generous rate limit, no billing setup needed) -
    otherwise falls back to Gemini.
    """
    if GROQ_API_KEY:
        return call_groq(prompt)
    return call_gemini_only(prompt)

def extract_json(text):
    """Strip markdown code fences if present and parse JSON."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned.strip())
    cleaned = re.sub(r"```$", "", cleaned.strip())
    cleaned = cleaned.strip()

    # In case the model added stray text outside the JSON braces
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start:end + 1]

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Common model slip-up: trailing commas before } or ]
        fixed = re.sub(r",\s*([}\]])", r"\1", cleaned)
        return json.loads(fixed)


# ----------------------------------------------------------------------
# Routes
# ----------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/compare")
def compare_page():
    return render_template("compare.html")


@app.route("/api/status")
def api_status():
    """Debug helper: confirms which provider/key is active and which model is being used."""
    if GROQ_API_KEY:
        return jsonify({"provider": "groq", "api_key_set": True, "model": GROQ_MODEL})
    if not GEMINI_API_KEY:
        return jsonify({"provider": None, "api_key_set": False, "model": None})
    try:
        model_name = resolve_model()
        return jsonify({"provider": "gemini", "api_key_set": True, "model": model_name})
    except RuntimeError as e:
        return jsonify({"provider": "gemini", "api_key_set": True, "model": None, "error": str(e)})


@app.route("/api/research", methods=["POST"])
def api_research():
    data = request.get_json(force=True) or {}
    company_name = (data.get("company_name") or "").strip()

    if not company_name:
        return jsonify({"error": "Please provide a company name."}), 400

    try:
        research_context = gather_research(company_name)
        prompt = build_prompt(company_name, research_context)
        raw_text = call_gemini(prompt)
        report = extract_json(raw_text)
        return jsonify({"company_name": company_name, "report": report})

    except json.JSONDecodeError:
        return jsonify({
            "error": "The AI response could not be parsed. Please try again."
        }), 502
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 502
    except Exception:
        traceback.print_exc()
        return jsonify({"error": "Something went wrong generating the report."}), 500


@app.route("/api/compare", methods=["POST"])
def api_compare():
    data = request.get_json(force=True) or {}
    company_a = (data.get("company_a") or "").strip()
    company_b = (data.get("company_b") or "").strip()

    if not company_a or not company_b:
        return jsonify({"error": "Please provide two company names to compare."}), 400
    if company_a.lower() == company_b.lower():
        return jsonify({"error": "Please choose two different companies to compare."}), 400

    try:
        context_a = gather_research(company_a)
        context_b = gather_research(company_b)
        prompt = build_compare_prompt(company_a, context_a, company_b, context_b)
        raw_text = call_gemini(prompt)
        comparison = extract_json(raw_text)
        return jsonify({
            "company_a": company_a,
            "company_b": company_b,
            "comparison": comparison,
        })

    except json.JSONDecodeError:
        return jsonify({
            "error": "The AI response could not be parsed. Please try again."
        }), 502
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 502
    except Exception:
        traceback.print_exc()
        return jsonify({"error": "Something went wrong generating the comparison."}), 500


if __name__ == "__main__":
    if GROQ_API_KEY:
        print(f"\n✅ Using Groq (model: {GROQ_MODEL})\n")
    elif GEMINI_API_KEY:
        print("\n✅ Using Gemini\n")
    else:
        print("\n⚠️  WARNING: No API key is set.")
        print("   Fastest option (free, no billing needed): https://console.groq.com/keys")
        print("   Then run:  set GROQ_API_KEY=your-key-here")
        print("   Or use Gemini instead: https://aistudio.google.com/apikey")
        print("   Then run:  set GEMINI_API_KEY=your-key-here\n")
    app.run(debug=True, host="0.0.0.0", port=5000)
