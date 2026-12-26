# AI Research & Recommendation Agent

Enter a company name and get a research-backed intelligence report, powered by live web search and Google Gemini.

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

> These steps assume a standard Python web app. Check the file names, variable names and start command against your code.

### Prerequisites

- Python 3.10 or newer
- Git
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
- A key for the web search service, if the code uses a separate one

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

### 4. Add your API keys

Create a file named `.env` in the project folder:

```env
GEMINI_API_KEY=your_key_here
```

Keep `.env` out of Git by adding it to `.gitignore`.

### 5. Start the app

Use the command that matches your project:

```bash
python app.py                # Flask or plain Python
uvicorn main:app --reload    # FastAPI
```

Open the address shown in the terminal, usually `http://127.0.0.1:5000` (Flask) or `http://127.0.0.1:8000` (FastAPI).

## Troubleshooting

- **`ModuleNotFoundError`**: activate the virtual environment and install the dependencies again.
- **API key error**: check that the variable name in `.env` matches the one your code reads.

## Built with

- Google Gemini
- Live web search
- Hosted on Render
