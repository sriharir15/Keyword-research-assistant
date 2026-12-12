# Submission guide (steps only you can do)

The code, README, report and screenshots are done. The task page requires four items that need **your** accounts, so they are not done yet.

## 1. GitHub repository (public)
```bash
git init && git add . && git commit -m "AI Keyword Research Assistant (AI-CM-006)"
# create a public repo on github.com, then:
git remote add origin https://github.com/<you>/ai-keyword-research-assistant.git
git branch -M main && git push -u origin main
```
The task asks for a **commit history showing progress** - consider making several smaller commits (core engine -> clustering -> reports -> web UI -> tests/docs) instead of one.
Before pushing, put your own name and student code in the README header. The task link is already in the README.

## 2. YouTube demo video (3-5 min) - suggested script
1. `python main.py "machine learning" --charts --export` - show keyword expansion and the top-10 priority list.
2. Show intent classification (the intent column / distribution) and explain the four intents.
3. Show clusters and explain TF-IDF + K-Means (+ intent feature, silhouette auto-k).
4. Explain the priority score formula (40 / 40 / 12 / 8) with one keyword worked by hand.
5. `python app.py` - run a search in the web UI, filter/sort, download CSV, show competitor gaps.

## 3. Blog post at https://www.freeinternships.in/blog/
Category **Task Submit** - Title: `AI Keyword Research Assistant - <your student code>` (e.g. `DAS-AI-CM-006` format shown on the task page; use the code from your login).
Include the GitHub and YouTube links and the screenshots from `screenshots/` (3 web UI + 5 charts = 8 images). Add a terminal screenshot of `python main.py "machine learning"` for the CLI.

## 4. Extra items
- Project report: `REPORT.md` (export to PDF if the portal wants a file).
- 5+ screenshots: in `screenshots/`.

## Note on the programme's AI-use rule
The FAQ says AI tools may be used for learning and debugging, but the final submission should be work you understand and can modify and explain. Read through `keyword_assistant/assistant.py` and be ready to explain TF-IDF, K-Means, the intent rules and the priority formula before you submit or record the video.
