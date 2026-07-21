# AI-Powered Research & Recommendation Agent — Documentation

A Flask web application that takes a company name (or two, for
comparison) and generates a structured business intelligence report:
overview, key business information, potential challenges, AI
opportunities, a personalized CEO pitch, and — as a second feature —
a full head-to-head competitor comparison including an AI-readiness
score.

Live pages: **Company Report** (`/`) and **Compare Companies**
(`/compare`), sharing one Flask backend.

---

## 1. Approach

The core design decision was to treat this as a **retrieval-augmented
reasoning problem**, not a pure prompting problem. An LLM asked "tell
me about Sobha" from memory alone will happily produce plausible-
sounding but stale or partially fabricated details — it has no way to
know what changed since its training cutoff, and it has no incentive
to say "I'm not sure" instead of guessing.

So the system is built in two explicit stages, and the reasoning
stage is never allowed to run without first attempting the retrieval
stage:

1. **Retrieve** — before any prompt is sent to the model, the backend
   runs live web searches (via DuckDuckGo's public HTML results, no
   API key required) across four angles: general overview, recent
   news, expansion/projects, and challenges/controversy. This bundle
   of real snippets becomes ground truth the model is told to reason
   over, and is told explicitly not to contradict without cause.
2. **Reason** — the model is given that evidence bundle plus a
   strict output contract (a JSON schema) and instructed to:
   - be specific to *this* company, never generic filler
   - flag uncertainty rather than invent numbers it isn't confident in
   - produce reasoning, not just conclusions, for every challenge and
     every AI opportunity it lists (this directly targets "Problem
     Solving & Reasoning" in the evaluation criteria — the schema has
     a dedicated `reasoning` field for every challenge, and a
     dedicated `why_it_fits_this_company` field for every AI
     recommendation, so the model cannot skip justification even if
     it wanted to)

The same two-stage approach was extended to the comparison feature:
retrieve research on *both* companies independently, then reason
about them *together* in a single call so the model can make relative
judgments (which one is more AI-ready, which one's weakness is the
other's strength) rather than generating two separate reports and
hoping they line up.

A second, deliberate design choice: **the schema is the API
contract.** Every section of the UI is a 1:1 mirror of a JSON key the
model is instructed to fill in. This means the "creative" work (the
actual research and reasoning) lives entirely in the prompt and the
model's output, while the "product" work (rendering, styling,
error states) is completely mechanical and testable independent of
what the model says. This separation made it possible to iterate on
prompt quality and UI polish independently.

---

## 2. Architecture

```
Browser (index.html / compare.html)
        │  fetch() POST
        ▼
Flask routes (app.py)
  ┌─────────────────────────────────────────────┐
  │ /api/research   →  api_research()             │
  │ /api/compare    →  api_compare()               │
  └─────────────────────────────────────────────┘
        │
        ├─► gather_research(company)
        │       └─► web_search(query) × 4   [DuckDuckGo HTML scrape]
        │
        ├─► build_prompt() / build_compare_prompt()
        │       (wraps research + JSON schema instructions)
        │
        ├─► call_gemini(prompt)   [routing entry point — despite the
        │       │                  name, this now decides the provider]
        │       ├─► if GROQ_API_KEY set → call_groq()
        │       │       └─► POST /chat/completions (Groq, OpenAI-compatible)
        │       └─► else → call_gemini_only()
        │               └─► resolve_model()  [picks a working Gemini model]
        │               └─► POST generateContent (Gemini REST API)
        │
        └─► extract_json(raw_text)  [strips markdown fences,
                                      isolates the {...} span]
        │
        ▼
JSON response  →  rendered into styled cards by app.js / compare.js
```

**Stack:**
- **Backend**: Flask (Python), stateless — no database, no sessions
- **Search**: DuckDuckGo's public HTML result page, scraped with
  `requests` + `BeautifulSoup`. Chosen specifically because it
  requires no API key and no billing account, in line with the
  "free tools only" constraint
- **Reasoning/generation**: **Groq** (primary — free, fast,
  OpenAI-compatible `/chat/completions` endpoint, `llama-3.3-70b-versatile`
  by default) with **Google Gemini** as an automatic fallback if no
  Groq key is set. Both are plain REST calls via `requests`, no SDK
  dependency for either.
- **Frontend**: vanilla HTML/CSS/JS, no build step, no framework —
  two pages sharing one stylesheet and one visual design system

**Why no framework/database:** the brief is a reasoning-and-research
tool, not a data-persistence product. Every request is independent
(a new report doesn't need to remember the last one), so a stateless
request/response cycle is the simplest architecture that fully
satisfies the requirements without adding infrastructure that has to
be explained, secured, or maintained for no functional benefit.

**Key architectural resilience feature — provider fallback (Gemini →
Groq):** the project was originally built entirely on Gemini. In
practice, free-tier Gemini access turned out to be inconsistent
across Google accounts — the same code hit `429` zero-quota errors on
one key and `404` model-retired errors on another, entirely outside
this app's control (see Section 4). Rather than depend on a single
provider whose free-tier behavior can't be predicted or fixed from
the client side, **Groq was added as a second, preferred provider**:
- `call_gemini(prompt)` is the single entry point both routes call.
  It checks `GROQ_API_KEY` first and routes to `call_groq()` if
  present; otherwise it falls back to `call_gemini_only()`.
- `call_gemini_only()` still keeps Gemini's `resolve_model()` logic
  (tries `GEMINI_MODEL`, then a sensible default, i.e. the earlier
  auto-detection safety net), so the app works with *either* key
  without any code changes — only an environment variable differs.
- `/api/status` reports which provider is actually live, which made
  it trivial to confirm the switch worked without generating a full
  report.

This dual-provider design was added directly in response to hitting
exactly this class of failure during development (see Section 4 and
5).

---

## 3. AI tools used

- **Groq** (free tier, `llama-3.3-70b-versatile` by default) — the
  **primary** reasoning/generation engine behind every report and
  comparison once it was added. Used via raw REST calls to Groq's
  OpenAI-compatible `/chat/completions` endpoint, no SDK, no paid
  tier.
- **Google Gemini API** (free tier, model auto-detected at runtime —
  see Architecture) — the **original** reasoning/generation engine,
  and still the automatic fallback if no Groq key is present. Used
  via raw REST calls to `generativelanguage.googleapis.com`.
- **Claude (Anthropic)** — used as the pair-programmer for the entire
  build: architecting the two-stage retrieve-then-reason pipeline,
  writing the Flask backend and prompt templates, debugging the live
  Gemini API errors encountered during setup (429 quota, 404 model
  deprecation — see below), adding the Groq fallback once those Gemini
  issues proved unfixable from the app side, designing the visual
  system, and writing this documentation.
- **DuckDuckGo HTML search** — not an "AI tool" in the generative
  sense, but a required part of the AI pipeline: it's the retrieval
  half of the retrieval-augmented approach described in Section 1,
  and was specifically chosen because it needs no API key, keeping
  the entire stack free end-to-end.

No paid API, key, or credit card is required anywhere in this
project's default operation.

---

## 4. Challenges faced

**1. Gemini free-tier model access was inconsistent across accounts.**
During setup, the same API key returned three different failure modes
across three attempts:
- `429`, `"limit": 0` for `gemini-2.0-flash` — quota technically
  exists but reports zero allowance
- `404` "model not found" for `gemini-1.5-flash` — retired/renamed
- `404` "no longer available to new users" for `gemini-2.5-flash` —
  a model that objectively exists (confirmed via `ListModels`) but is
  restricted for that specific account

This meant **hardcoding any single model name was not viable** — the
correct model name is account-specific and can change without
warning, which is a real risk for anyone else trying to run this
project with their own free key. Auto-detection helped, but it
couldn't fix a key whose project genuinely had zero free-tier quota —
that's a Google-account-level setting, not something the app can
route around. That's what ultimately motivated adding **Groq** as a
second provider (see Section 5.1) rather than only hardening Gemini
further.

**2. LLM output reliability for structured data.**
Asking an LLM to "generate a report" produces prose. The product
needs *renderable structured data* — five distinct sections, each
with predictable sub-fields, so the frontend can lay them out
consistently without per-response special-casing.

**3. Avoiding generic, copy-paste-able output.**
An early risk with any "AI opportunities for Company X" prompt is
that the model reaches for boilerplate ("use AI for customer service
automation") that could be pasted onto literally any company brief
without editing — which would fail the evaluation's core distinction
between a working solution with strong reasoning and a polished
solution with weak thinking.

**4. Comparing two companies without cross-contaminating context.**
A comparison isn't two independent reports — it needs the model to
reason about both companies *relative to each other* (who's more
AI-ready, whose weakness is the other's opening), while still keeping
each company's facts cleanly separated so information about Company A
doesn't leak into Company B's section.

**5. Making the UI communicate structure, not just decorate it.**
A generic dark dashboard theme doesn't tell the reader anything about
*why* a section is colored the way it is, or that the tool is meant
to feel like a research/intelligence product rather than a generic
SaaS demo.

---

## 5. How challenges were solved

**1. Model/provider access inconsistency → auto-detection first, then
a second provider (Groq) once that wasn't enough.**
The first fix was runtime model auto-detection: `resolve_model()`
treats "which Gemini model works" as a runtime question, not a
build-time assumption — it tries a prioritized list of candidates,
cross-checks against the live `ListModels` response for that specific
key, and caches the first one that returns HTTP 200. That solved
*model*-level flakiness (retirements, renames), but it couldn't solve
*account*-level flakiness — a key whose project has zero free-tier
quota fails no matter which model name you try. So the real fix was
adding **Groq** as a preferred second provider: `call_gemini()` now
checks for `GROQ_API_KEY` first and only falls back to the Gemini
path (with its auto-detection still intact) if no Groq key is set.
This gave the project a working, reliable free-tier path regardless
of which specific Gemini account quirks show up, and `/api/status`
makes it easy to confirm which provider is actually live at any time.

**2. Structured, reliable output → schema-first prompting with
defensive parsing.**
Rather than asking for "a report," the prompt (`build_prompt()` /
`build_compare_prompt()`) includes the *exact* JSON shape expected,
key by key, with inline examples of what each field should contain.
`extract_json()` then strips markdown code fences the model might add
despite instructions, and isolates the outermost `{...}` span before
parsing — a defensive step that catches the common failure mode of
an LLM adding a stray sentence before or after the JSON block. On the
frontend, every field render has a fallback (`|| "—"`,
`|| "No data available."`) so a missing key degrades gracefully
instead of crashing the page.

**3. Generic output → forcing reasoning fields into the schema
itself.**
Instead of a flat list of challenges or opportunities, the schema
requires a `reasoning` field for every challenge and a
`why_it_fits_this_company` field for every AI recommendation. This
isn't just a formatting choice — it structurally prevents the model
from listing a generic bullet with no justification, because the
justification is a required field the model has to fill in, and the
prompt explicitly instructs that these must be tied to the evidence
gathered or well-founded industry logic specific to that company, not
generic statements. This was the single highest-leverage prompt
design decision for satisfying the "Problem Solving & Reasoning" and
"Practicality of Recommendations" evaluation criteria.

**4. Cross-company contamination → structured dual-context prompting
with named-key output.**
`gather_research()` is called independently for each company,
producing two clearly delimited research blocks
(`--- RESEARCH ON {company_a} ---` ... `--- END RESEARCH ON
{company_a} ---`) that are both included in a single prompt to
`build_compare_prompt()`. The output schema itself uses each
company's literal name as a JSON key (e.g. `"strengths": {"Adani
Realty": [...], "Prestige Group": [...]}`), which forces the model to
keep every fact attributed to the correct company throughout its
response, rather than producing two loosely-labeled blocks of prose
that the frontend would have to guess how to split.

**5. Generic dashboard feel → a deliberate "research terminal" design
system.**
The UI was redesigned around a signal-blue / terminal-mono aesthetic
(IBM Plex Mono for labels, scores, and section markers like `§01`;
Inter for headings and prose) specifically because this is a
due-diligence and competitive-intelligence tool, not a landing page —
the visual language should read as an analyst's terminal, not a
generic AI chatbot skin. Section accent colors are structural, not
decorative: the Challenges section carries an amber left-rail accent,
AI Opportunities carries green, so a reader can visually scan the
page by category. The AI-readiness comparison uses animated progress
bars with a literal winner badge, making the "which company is more
AI-ready" requirement immediately visible rather than buried in text.