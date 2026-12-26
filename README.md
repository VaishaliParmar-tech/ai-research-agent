# AI Research & Recommendation Agent

Enter a company name and get a research-backed intelligence report, powered by live web search and Groq.

**Live demo:** https://ai-research-agent-djrf.onrender.com/

## Features

- **Company overview** based on live web search
- **Business challenges** the company faces
- **AI opportunity map** showing where AI could help
- **Personalized CEO pitch**
- **Company comparison** on the [Compare Companies](https://ai-research-agent-djrf.onrender.com/compare) page

## How to use

1. Open the [live demo](https://ai-research-agent-djrf.onrender.com/).
2. Enter a company name, for example *Brigade Group* or *Unada Labs*.
3. Click **Generate Report**.

## Run it locally

### Prerequisites

- Python 3.10 or newer
- Git
- A Groq API key from the [Groq Console](https://console.groq.com/keys) (or a Gemini key from [Google AI Studio](https://aistudio.google.com/apikey))

Web search uses DuckDuckGo and needs no key.

### 1. Clone the repository

```bash
git clone https://github.com/VaishaliParmar-tech/ai-research-agent.git
cd ai-research-agent
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

```bash
# macOS / Linux
source venv/bin/activate

# Windows (PowerShell)
venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set your API key

The app reads environment variables; it does not load a `.env` file.

```bash
# macOS / Linux
export GROQ_API_KEY="your-key-here"

# Windows (PowerShell)
$env:GROQ_API_KEY="your-key-here"
```

Optional: `GROQ_MODEL` (default `openai/gpt-oss-120b`). Without a Groq key, the app uses `GEMINI_API_KEY`.

### 5. Start the app

```bash
python app.py
```

Open http://127.0.0.1:5000

## Troubleshooting

- **`ModuleNotFoundError`**: activate the virtual environment and install the dependencies again.
- **Model "does not exist"**: set `GROQ_MODEL` to a model your Groq account can access.

## Built with

- Python and Flask
- Groq (Gemini as fallback)
- DuckDuckGo search and BeautifulSoup
- Hosted on Render
