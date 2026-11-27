# CampusGuide

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit live demo](https://img.shields.io/badge/Streamlit-Live_demo-FF4B4B?logo=streamlit&logoColor=white)][campusguide-demo]

CampusGuide is a Streamlit chat app for students researching universities. Ask about admissions, tuition, scholarships, contacts, or campus news. Each university lookup links to the page it used, so you can check the details for your programme and intake.

## Live demo

The demo currently runs on your computer. Start CampusGuide with the [local setup instructions](#run-locally), then open the URL printed in your terminal.

Try asking **“What’s the latest news at SMIU?”** Open a story from the reply, then select **Summarize** to see up to three key points with the source links. To try summarization with your own material, enter a notice beginning with `Summarize this text:`.

<!-- After deploying, replace #live-demo below with the public Streamlit app URL and update the demo availability sentence above. -->
[campusguide-demo]: #live-demo

## Run locally

From the folder containing `app.py` and `requirements.txt`, run the commands for your operating system. The app has been tested with Python 3.13. University lookups need an internet connection. You can try the app and summarize pasted text without an API key.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**macOS or Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Open the local URL printed in the terminal, usually `http://localhost:8501`.

## Chatbot workflow

1. **Ask a question.** Type “Does Harvard offer scholarships?” or choose a topic card. CampusGuide identifies the topic and asks for the university if it needs one.
2. **Identify the university.** CampusGuide checks its directory of 10,270 records across 201 countries and territories and can search the Research Organization Registry for additional matches. If several schools match, reply with a number. You can also supply the university’s public HTTPS website.
3. **Find a source.** For a scholarship question, the app looks for a financial aid or scholarships page. For campus news, it looks for the newsroom. If a site blocks access, the reply includes a link you can open yourself.
4. **Read the answer.** With an API key, Cloudflare Workers AI uses the retrieved text to answer the question. Without a key, CampusGuide can show a relevant passage or headlines alongside source links. Check the linked page for the intake year when comparing fees or deadlines.
5. **Follow up or summarize.** Ask “What about tuition?” to keep researching the same university. Select **Summarize** for a short recap, or **New chat** to pick a different starting point. A pasted notice can go straight to summarization without a university lookup.

## Optional Cloudflare Workers AI setup

Create a Workers AI API token and copy your Cloudflare account ID. In the project root, create `.streamlit/secrets.toml` and set the following values. [Cloudflare REST API setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)

```toml
CLOUDFLARE_ACCOUNT_ID = "your-account-id"
CLOUDFLARE_API_TOKEN = "your-workers-ai-token"
```

Keep the actual values in this private file. The project's `.gitignore` excludes it. When AI is enabled, the app sends the question, relevant source text and, for conversational answers, recent chat messages to Cloudflare.

## Upload to GitHub with Git

For the first upload from a downloaded project folder, create an **empty GitHub repository** under your account. Leave the GitHub README, license and .gitignore options unchecked so the first commit comes from this folder.

In a terminal opened in the folder containing this README, initialize Git and check that your secrets file is ignored:

```bash
git init -b main
git check-ignore -v .streamlit/secrets.toml
git add .
git status --short
```

The ignore check should print the matching `.gitignore` rule. Review the staged files. Include the `assets` directory, its licenses, both `.joblib` files and `intents.json`. The secrets file and `.venv` should be absent from the staged list.

For the CampusGuide repository, run the commands below. If you are publishing your own copy, use your repository's HTTPS URL for `origin`.

```bash
git commit -m "Add CampusGuide university chatbot"
git remote add origin https://github.com/RoshaanK20/CampusGuide.git
git push -u origin main
```

For subsequent updates, use `git add`, `git commit` and `git push` in the same folder. To give students a live app URL, deploy `app.py` from the GitHub repository on Streamlit Community Cloud. If you enable Cloudflare, enter its credentials in the app’s private **Secrets** settings. [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app)

## Project files

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit chat interface and session history |
| `campus_answers.py` | Routes questions, retrieves source material and calls Workers AI when configured |
| `university_directory.py` | Matches names, abbreviations and university websites |
| `university_pages.py` | Finds and reads public university pages |
| `summaries.py` | Extracts readable text and selects key points |
| `chatbot.py`, `intents.json` and `*.joblib` | Original intent classifier and its saved vocabulary, model and replies |
| `assets/` | University directory snapshot, interface assets and third-party licenses |

## Credits

The original University NLP Chatbot README credits Roshaan Ahmed Khan, BS Artificial Intelligence student. [Original intent classifier](chatbot.py)

The bundled directory is derived from Hipo’s University Domains and Names Data List. Additional name lookups use the Research Organization Registry. [Hipo dataset](https://github.com/Hipo/university-domains-list) · [Directory license](assets/university-directory.LICENSE.txt) · [ROR](https://ror.org/)

The interface includes the DM Sans typeface. [Font license](assets/DM-Sans-LICENSE.txt)
