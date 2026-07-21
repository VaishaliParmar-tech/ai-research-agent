# AI Research & Recommendation Agent

A Flask web app with two pages:
1. **Company Report** (`/`) — takes a company name and generates a
   structured business intelligence report: overview, key business
   info, potential challenges, AI opportunities, and a personalized
   CEO pitch.
2. **Compare Companies** (`/compare`) — takes two company names and
   generates a head-to-head comparison: market position, strengths,
   weaknesses, AI opportunities, and which company is more AI-ready.

No paid APIs are used anywhere in this project.

**Note on the LLM provider:** this project was originally built against
Google's **Gemini API**. During development, the Gemini free-tier key
kept hitting `429`/zero-quota and `404`/model-retired errors that
weren't fixable from the app side (see Troubleshooting), so **Groq**
was added as a second provider. The app now tries **Groq first** (if
`GROQ_API_KEY` is set) and **falls back to Gemini** automatically
otherwise — both code paths are still in `app.py` and fully working.

> **Looking for the project write-up (approach, architecture, AI
> tools used, challenges faced, and how they were solved)?** See
> [`DOCUMENTATION.md`](./DOCUMENTATION.md). This README covers setup
> and how to edit the code; `DOCUMENTATION.md` covers the reasoning
> and design decisions behind it.

---

## 1. Quickstart (for a human running this locally)

1. **Get a free Groq API key (recommended)**
   Go to https://console.groq.com/keys, sign in, click "Create API
   key". Takes about 30 seconds, no billing/card needed, and the free
   rate limit is generous.

   *Alternative: Gemini.* You can use Google's Gemini API instead —
   go to https://aistudio.google.com/apikey, sign in with a Google
   account, click "Create API key". Free tier, no card required for
   most accounts (some accounts require adding a billing method to
   unlock free-tier quota — see Troubleshooting below). If both keys
   are set, **Groq is used first**; Gemini is only used as a fallback
   when `GROQ_API_KEY` is not set.

2. **Install dependencies**
   ```bash
   pip install flask requests beautifulsoup4
   ```

3. **Set your API key as an environment variable**

   macOS/Linux (Groq):
   ```bash
   export GROQ_API_KEY="paste-your-key-here"
   ```
   Windows PowerShell (Groq):
   ```powershell
   $env:GROQ_API_KEY="paste-your-key-here"
   ```

   Using Gemini instead? Set `GEMINI_API_KEY` the same way:
   ```bash
   export GEMINI_API_KEY="paste-your-key-here"
   ```

   Optional: pin a specific model (otherwise sensible defaults are
   used — see Architecture below):
   ```bash
   export GROQ_MODEL="llama-3.3-70b-versatile"
   export GEMINI_MODEL="gemini-2.0-flash"
   ```

4. **Run the app**
   ```bash
   python app.py
   ```

5. Open **http://127.0.0.1:5000** for the single-company report, or
   **http://127.0.0.1:5000/compare** for the head-to-head comparison.
   A nav bar at the top of both pages links between them. Generating
   a report on the home page also shows a "Compare with another
   company" button that jumps to `/compare` with company A prefilled.

6. To sanity-check your API key/model without generating a full
   report, visit **http://127.0.0.1:5000/api/status** — it returns
   JSON showing whether the key is set and which Gemini model is
   currently being used.

---

## 2. Project structure

```
research_agent/
├── app.py                 # Flask backend: search, prompt building, Gemini calls, both routes
├── templates/
│   ├── index.html          # Page 1: single-company report (form + report container)
│   └── compare.html        # Page 2: two-company comparison (dual form + comparison container)
├── static/
│   ├── style.css           # Shared dark-themed styling for both pages, incl. nav bar and comparison layout
│   ├── app.js               # Fetches /api/research, renders the single-company report
│   └── compare.js           # Fetches /api/compare, renders the two-company comparison
└── README.md                # This file
```

There is no database, no build step, no frontend framework — plain
Flask + vanilla JS + Jinja templating. Both pages share the same
`style.css`. Any edit tool can treat this as a simple multi-page
project with two independent JS modules.

---

## 3. How the system works (read this before editing)

### Page 1: Company Report — request flow
1. User submits a company name via the form in `index.html`.
2. `app.js` POSTs `{ "company_name": "..." }` to `/api/research`.
3. In `app.py`, `api_research()`:
   a. Calls `gather_research(company_name)` → runs 4 DuckDuckGo HTML
      searches (no API key needed) and returns a deduplicated text
      bundle of snippets.
   b. Calls `build_prompt(company_name, research_context)` → wraps
      that bundle into an instruction prompt telling Gemini to return
      **strict JSON** matching a fixed schema (see below).
   c. Calls `call_gemini(prompt)` → resolves a working model name via
      `resolve_model()`, POSTs to the Gemini `generateContent`
      endpoint, and returns the raw text response.
   d. Calls `extract_json(raw_text)` → strips markdown code fences if
      present and `json.loads()`s the result.
   e. Returns `{ "company_name": ..., "report": {...} }` as JSON.
4. `app.js` renders each top-level key of `report` into its own
   styled card, and adds a "Compare with another company" button
   that navigates to `/compare?a=<companyName>`.

### Page 2: Compare Companies — request flow
1. User submits two company names via the dual-input form in
   `compare.html`. If arriving from the report page's "Compare with"
   button, `compare.js` reads `?a=` from the URL and prefills company
   A automatically.
2. `compare.js` POSTs `{ "company_a": "...", "company_b": "..." }` to
   `/api/compare`.
3. In `app.py`, `api_compare()`:
   a. Validates both names are present and different (returns 400 if
      not).
   b. Calls `gather_research()` **twice**, once per company, reusing
      the exact same search function as the single-report flow.
   c. Calls `build_compare_prompt(company_a, context_a, company_b,
      context_b)` → wraps both research bundles into an instruction
      prompt telling Gemini to return **strict JSON** with a
      comparison schema keyed by each company's literal name (see
      below).
   d. Calls `call_gemini(prompt)` and `extract_json(raw_text)` exactly
      as the single-report flow does — these two functions are shared
      between both features.
   e. Returns `{ "company_a": ..., "company_b": ..., "comparison": {...} }`.
4. `compare.js` renders each section as side-by-side two-column cards,
   plus an AI-readiness section with a 0-10 progress bar per company
   and a "more AI-ready" winner badge.

### The single-report JSON schema (defined in `build_prompt`)
```json
{
  "overview": {
    "what_they_do": "string",
    "industry": "string",
    "scale": "string",
    "geographic_presence": "string"
  },
  "key_business_info": {
    "major_offerings": ["string", "..."],
    "recent_developments": ["string", "..."],
    "expansion_plans": ["string", "..."],
    "important_public_info": ["string", "..."]
  },
  "challenges": [
    {"challenge": "string", "reasoning": "string"}
  ],
  "ai_opportunities": [
    {"area": "string", "recommendation": "string", "why_it_fits_this_company": "string"}
  ],
  "ceo_pitch": {
    "subject_line": "string",
    "why_we_reached_out": "string",
    "opportunities_identified": "string",
    "recommended_solutions": "string",
    "closing_call_to_action": "string"
  }
}
```

**If you change this schema, you must update three places in sync:**
1. The JSON template inside `build_prompt()` in `app.py`
2. The rendering logic in `renderReport()` in `static/app.js`
3. Optionally the CSS class names in `static/style.css` if you add
   new visual sections

### The comparison JSON schema (defined in `build_compare_prompt`)
```json
{
  "company_a": "string (echoes the input name)",
  "company_b": "string (echoes the input name)",
  "market_position": {
    "<company_a name>": "string",
    "<company_b name>": "string",
    "comparison_summary": "string"
  },
  "strengths": {
    "<company_a name>": ["string", "..."],
    "<company_b name>": ["string", "..."]
  },
  "weaknesses": {
    "<company_a name>": ["string", "..."],
    "<company_b name>": ["string", "..."]
  },
  "ai_opportunities": {
    "<company_a name>": ["string", "..."],
    "<company_b name>": ["string", "..."]
  },
  "ai_readiness": {
    "<company_a name>": {"score_out_of_10": 0, "reasoning": "string"},
    "<company_b name>": {"score_out_of_10": 0, "reasoning": "string"},
    "more_ai_ready": "string (one of the two company names)",
    "why": "string"
  },
  "overall_verdict": "string"
}
```

**Important quirk:** the JSON object's keys inside `strengths`,
`weaknesses`, `ai_opportunities`, `market_position`, and
`ai_readiness` are the *literal company names as typed by the user*
(e.g. `"Adani Realty"`, `"Prestige Group"`), not fixed keys like
`"company_a_strengths"`. This is intentional — `build_compare_prompt`
interpolates the actual names into the schema template it sends to
Gemini, and `compare.js` looks up `strengths[companyA]` /
`strengths[companyB]` by that same literal string returned from the
API response (`data.company_a`, `data.company_b`). If you ever
normalize or rename the company inputs (e.g. trimming/casing) between
the request and the prompt, you must apply the exact same
normalization before using them as lookup keys in `compare.js`, or the
lookups will silently return "No data available."

**If you change this schema, you must update three places in sync:**
1. The JSON template inside `build_compare_prompt()` in `app.py`
2. The rendering logic in `renderComparison()` in `static/compare.js`
3. Optionally the CSS classes (`.two-col`, `.col-block`, `.readiness-*`,
   `.verdict-box`) in `static/style.css` if you add new visual sections

The frontend does NOT validate either schema defensively beyond
`|| "—"` / empty-array fallbacks / `safeScore()` clamping — if the
LLM omits a key, that field renders as an em-dash, "No data
available," or a 0/10 bar rather than crashing.

### LLM provider: Groq first, Gemini fallback (`call_gemini()` in `app.py`)
This project switched providers mid-build. It started on **Gemini
only**; free-tier Gemini keys turned out to be inconsistent across
Google accounts (`429` zero-quota on some keys, `404` model-retired
on others — see Troubleshooting), so **Groq** was added as a faster,
more reliable free option. The routing logic in `call_gemini()`:

1. If `GROQ_API_KEY` is set → calls `call_groq()`, which hits Groq's
   OpenAI-compatible `/chat/completions` endpoint with `GROQ_MODEL`
   (default `llama-3.3-70b-versatile`). This is the recommended path.
2. Otherwise → falls back to `call_gemini_only()`, which uses
   `resolve_model()` to pick a working Gemini model name (checks
   `GEMINI_MODEL` env var first, else defaults to
   `gemini-2.0-flash`) and calls Gemini's `generateContent` endpoint.
3. `/api/status` reports which provider is actually active
   (`"provider": "groq"` or `"provider": "gemini"`), which is the
   fastest way to confirm which key the app picked up.

Both routes (`/api/research` and `/api/compare`) call the same
`call_gemini()` entry point, so switching providers is just a matter
of which environment variable is set — no code changes needed.

### Web search (`web_search()` / `gather_research()` in `app.py`)
- Uses `https://html.duckduckgo.com/html/` via a POST request scraped
  with BeautifulSoup — this is DuckDuckGo's plain HTML result page,
  not an official API, and requires no key.
- `gather_research()` is called once per company — so a comparison
  request calls it twice (once per company), meaning `/api/compare`
  does roughly double the search + generation work of `/api/research`
  and will typically take longer to respond (the UI's loading message
  reflects this: "30-60s" vs "15-30s").
- This endpoint can occasionally rate-limit or change its HTML
  structure (the CSS selectors `.result`, `.result__title`,
  `.result__snippet`, `.result__url` may need updating if DuckDuckGo
  changes their markup).
- If search fails entirely, `gather_research()` falls back to a
  message telling the LLM to rely on its own knowledge and flag
  uncertainty — the app does not crash if search is unavailable.

---

## 4. Routes reference

| Route              | Method | Purpose                                              |
|---------------------|--------|-------------------------------------------------------|
| `/`                 | GET    | Renders the single-company report page (`index.html`) |
| `/compare`          | GET    | Renders the two-company comparison page (`compare.html`) |
| `/api/status`       | GET    | Debug: confirms API key is set + which model is in use |
| `/api/research`     | POST   | Body: `{"company_name": "..."}` → single-company report |
| `/api/compare`      | POST   | Body: `{"company_a": "...", "company_b": "..."}` → comparison |

---

## 5. Environment variables

| Variable          | Required | Default                     | Purpose                                             |
|--------------------|----------|------------------------------|------------------------------------------------------|
| `GROQ_API_KEY`     | One of these two must be set | none (empty string) | Your free Groq API key — used **first** if present   |
| `GROQ_MODEL`       | No       | `llama-3.3-70b-versatile`   | Pin a different Groq model                          |
| `GEMINI_API_KEY`   | Used only if `GROQ_API_KEY` is not set | none (empty string) | Your free Gemini API key (fallback provider)        |
| `GEMINI_MODEL`     | No       | `gemini-2.0-flash`          | Pin a specific Gemini model                          |

---

## 6. Error handling behavior

Both `api_research()` and `api_compare()` catch the same three cases
and return appropriate HTTP status codes as JSON `{"error": "..."}`:
- `json.JSONDecodeError` → 502, "response could not be parsed"
- `RuntimeError` (raised by `call_gemini`, `resolve_model`, or missing
  API key) → 502, with the actual error message surfaced to the user
- any other `Exception` → 500, generic message, full traceback
  printed server-side via `traceback.print_exc()`

`api_compare()` additionally returns 400 if either company name is
missing, or if both names are identical (case-insensitive) — there's
no point comparing a company to itself, so this is rejected before
any search or Gemini calls are made.

Both `app.js` and `compare.js` display whatever `error` string comes
back directly in their respective status areas — so error messages in
`app.py` should be written as complete, user-readable sentences, not
just codes.

---

## 7. Known constraints / things NOT to change casually

- **No localStorage/sessionStorage** — the app has no client-side
  persistence at all; every request is stateless, on both pages.
- **No database** — reports and comparisons are not saved. If you add
  persistence, you'll need to add a storage layer (SQLite would be
  simplest) and wire up new routes.
- **Single JSON parse pass** — `extract_json()` finds the first `{`
  and last `}` in the response. If Gemini ever wraps the JSON in
  explanatory prose despite instructions, this heuristic could grab
  the wrong span. This function is shared by both the report and
  comparison flows. If you see parsing failures, first check the raw
  Gemini response by temporarily logging `raw_text` in `call_gemini`.
- **Comparison lookups are keyed by literal company name strings** —
  see the "Important quirk" note under the comparison schema above.
  Don't refactor `build_compare_prompt` or `compare.js` to use fixed
  keys like `"a"`/`"b"` without changing both sides together.
- **`debug=True`** is set in `app.run()` — fine for local use, should
  be turned off (`debug=False`) before any public/production
  deployment, along with binding to `127.0.0.1` instead of `0.0.0.0`.

---

## 8. Troubleshooting (common errors seen in practice)

- **App still shows `"provider": "gemini"` even though you set a Groq
  key** → double-check `GROQ_API_KEY` was exported in the *same*
  terminal session you're running `python app.py` from, then hit
  `/api/status` again — Groq always wins over Gemini when both are
  set.
- **"GEMINI_API_KEY is not set"** → the env var wasn't exported in the
  same terminal session you're running `python app.py` from.
- **HTTP 429 "You exceeded your current quota... limit: 0"** → the
  API key's Google Cloud project doesn't have free-tier quota active
  for that model. Try a different model (auto-detection should
  already handle this), or check
  https://aistudio.google.com/apikey → "Set up billing" (adding a
  card does not incur charges on free-tier usage, but some
  accounts/regions require it on file to unlock the quota).
- **HTTP 404 "model X is not found" / "no longer available to new
  users"** → Google retired or restricted that model name for new
  accounts. `resolve_model()` should skip past it automatically to
  the next candidate — if ALL candidates fail, check
  `GET /v1beta/models?key=YOUR_KEY` directly in a browser to see
  the live list of models actually available to your key, and add
  any missing ones to `MODEL_CANDIDATES` in `app.py`.
- **Search results look thin / report leans heavily on general
  knowledge** → DuckDuckGo's HTML scrape may be getting rate-limited
  or blocked from your IP. The app still works without search, just
  with less current information.
- **Comparison page shows "No data available" for a company's
  strengths/weaknesses/etc. even though the request succeeded** →
  usually means the LLM returned a company name in its JSON keys that
  doesn't exactly match the name sent in the request (extra
  whitespace, different capitalization, or Gemini "correcting" the
  name). If this happens repeatedly, add a stricter instruction in
  `build_compare_prompt()` telling Gemini to use the exact company
  name strings verbatim as JSON keys.
- **`/api/compare` takes noticeably longer than `/api/research`** →
  expected — it runs two full research + search cycles (one per
  company) before a single larger Gemini call, roughly double the
  work of a single-company report.