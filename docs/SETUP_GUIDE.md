# Setup guide (shared college PC)

Rules for the shared PC: work only inside our own folder and our own containers;
never delete, stop or change anything that belongs to someone else; check which GitHub
account is in use before every push; log out of everything at the end.

Commands go into **Command Prompt** (Windows key → type `cmd` → Enter), one line at a
time, pressing Enter after each. Text after `#` is a comment: don't type it.

---

## 1. Our folder and the code

```
mkdir D:\turbofan
cd /d D:\turbofan
git clone https://065008gif@github.com/065008gif/turbofan-agentic-rul.git
cd turbofan-agentic-rul
```

Putting `065008gif@` in the address makes Git use **only** the 065008gif account for this
repo, even if someone else's GitHub login is saved on the PC.

Bring in the finished code (the file `turbofan_update.bundle` that Claude sent; download it
from the chat into your Downloads folder first):

```
git pull %USERPROFILE%\Downloads\turbofan_update.bundle feat/sensor-agentic-pipeline
git log --oneline -3
```

The top line should mention "code review fixes" or later work.

Set the name on our commits **for this repo only** (no `--global`, so nobody else's setup changes):

```
git config user.name "Akshit Kansal"
git config user.email "065008gif@users.noreply.github.com"
```

## 2. Start our containers

Docker Desktop must be running (whale icon in the taskbar).

```
docker ps
```

This lists containers that are already running. **Write down their names**: those belong to
other people and we never touch them. Then start ours:

```
docker compose up -d --build
```

The first time this takes 5 to 10 minutes. Check that ours are up:

```
docker ps --filter "name=turbofan"
```

You should see `turbofan-ollama`, `turbofan-n8n` and `turbofan-api`.

Download the two AI models into our Ollama (about 4.5 GB in total, only once):

```
docker exec turbofan-ollama ollama pull tev1
docker exec turbofan-ollama ollama pull qwen2.5:3b
```

Check the project works:

```
docker exec turbofan-api python -m pytest -q
```

Expected: `40 passed`.

## 3. n8n (our own, on port 5680)

1. Open **http://localhost:5680** in the browser. n8n asks you to create an owner account.
   This account exists only inside our container; use your email and a new password.
2. **Workflows → Create / ⋯ menu → Import from File** → choose
   `D:\turbofan\turbofan-agentic-rul\automation\n8n_action_router.json`. Save.
3. Do the same for `automation\n8n_run_trigger.json`. Save.

### Telegram alert (5 minutes, on your phone)

1. In Telegram, open **@BotFather** → send `/newbot` → give a name (e.g. `Turbofan Alerts`)
   and a username ending in `bot`. BotFather replies with a **token**.
2. Open your new bot and press **Start** (a bot can only message people who started it).
3. Open **@userinfobot** → it replies with your **Id** (a number): this is the chat ID.
4. In n8n, open **Turbofan - action router**. The **Telegram alert** node is greyed out
   (switched off) so that the workflow works even without a bot. Double-click it →
   **Credential → Create new** → paste the token → Save. In **Chat ID**, replace
   `PUT_YOUR_TELEGRAM_CHAT_ID_HERE` with your number. Close it, then right-click the node →
   **Activate** (or press **D**) so it is no longer greyed out. **Save**.
   (No bot? Skip steps 1-4: the work-order file is still written.)
5. Switch the workflow **Active** (toggle at the top right).
6. Leave **Turbofan - scheduled pipeline run** *inactive* on the shared PC (it would start a
   run every morning). Use its **Execute workflow** button instead.
   Give n8n about 30 seconds after activating before the first run: until then the
   webhook is not registered and the Planner's md shows "n8n ... 404".

## 4. Run the pipeline

From n8n: open **Turbofan - scheduled pipeline run** → **Execute workflow**. Or from Command Prompt:

```
docker exec turbofan-api python run_pipeline.py
```

A new folder appears in `D:\turbofan\turbofan-agentic-rul\runs\` with the md files and
charts; your phone gets the Telegram alert; `maintenance\` gets the work-order file.

## 5. KNIME

Follow [`KNIME_BUILD_GUIDE.md`](KNIME_BUILD_GUIDE.md). Then check KNIME against Python:

```
docker exec turbofan-api python reference_python/turbofan_reference.py --dataset FD002
docker exec turbofan-api python tools/compare_knime.py --dataset FD002
```

Every line should say PASS. After this, the next pipeline run reads KNIME's exports
(`03_prognostics_analyst.md` says "KNIME workflow exports").

## 6. Save results and push

Keep one run as evidence (replace the folder name with your newest run in `runs\`).
The work-order files n8n wrote into `maintenance\` are committed too, as evidence that n8n acted.

```
xcopy /E /I runs\2026-12-09_15-30-00 results\sample_run
git add -A
git commit -m "KNIME workflow, exports, parity check and sample run"
```

**Before pushing, check the account:**

```
git remote -v
```

Both lines must show `https://065008gif@github.com/065008gif/turbofan-agentic-rul.git`. Then:

```
git push origin HEAD
```

If a browser window asks you to sign in to GitHub, sign in as **065008gif**. If it shows
any other account, **stop** and sign that account out in the window ("Use another account").

## 7. Clean exit (every time you leave the PC)

```
cd /d D:\turbofan\turbofan-agentic-rul
docker compose down
docker volume rm turbofan_n8n_data
git credential-manager github logout 065008gif
```

- `docker compose down` stops and removes **only our** three containers (it reads our
  `docker-compose.yml`). It does not touch anyone else's.
- `docker volume rm turbofan_n8n_data` deletes our n8n account and the Telegram token from
  the PC. Next time, n8n setup (step 3) is repeated: about 5 minutes. The downloaded AI
  models stay in `D:\turbofan\turbofan-agentic-rul\ollama_models` so they need not be
  downloaded again; they contain no personal data and are never committed to Git.
- The last line removes our saved GitHub login from the PC. If it says the command is not
  found: Windows key → **Credential Manager** → **Windows Credentials** → remove only the
  entries containing `065008gif`.
- In the browser: log out of **github.com**, **claude.ai**, **Telegram Web** (if used) and
  the n8n page, then close the browser.
- KNIME: File → Exit.

Our folder `D:\turbofan` can stay (KNIME needs it for the viva) or be deleted; after the steps
above it holds no passwords or tokens.
