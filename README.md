# Job application kit

A folder your AI coding agent (Codex, Claude Code or similar) uses to:

1. **Collect** everything you've done into one database, with a source for every fact.
2. **Generate** a master resume, and a tailored resume for each job, in the same format as your own Word resume.
3. **Find** openings on companies' own websites that fit the kind of job you want.
4. **Apply** through job portals in your browser window: it fills in the forms from your saved answers and submits only after you say yes.
5. **Track** every application, from finding the role to the final answer.

Optional: see your progress, and a private portfolio page built from your records, on a dashboard website (needs an invite), and answer its questions from your phone through your own Telegram bot.

Everything is plain text (YAML) plus a few small Python tools. You talk to the agent; it edits the files.

## ⚠️ Keep your copy private

Your filled-in copy will hold your phone number, grades, employers, contacts and, if you save them, portal passwords. Those go in `tracker/portals.yaml`, as plain text on your computer. Git ignores that file, but don't share the folder. This starter is public, and **a fork of a public repo is also public**, so don't fork it. Make your own private copy:

```bash
git clone https://github.com/URSutihar/job-application.git my-job-application
cd my-job-application
git remote remove origin
```

If you want it on GitHub, create a new **private** repo and add that as the remote.

## Set up

You need Python 3.9 or newer. For PDFs you also need Microsoft Word (Mac) or LibreOffice. To fill in portals, your agent needs a browser it can control, such as Claude in Chrome.

```bash
python3 -m pip install -r requirements.txt
```

Check that it works, using the made-up example:

```bash
cd resume-db
python3 tools/sot.py check --db ../examples/demo
python3 tools/build_docx.py master ../examples/demo/build/demo.docx --db ../examples/demo
```

On Windows, use `python` instead of `python3`.

### Use it as a skill (optional)

To reach it from any folder in Claude Code, link it once from inside the folder:

```bash
mkdir -p ~/.claude/skills && ln -s "$PWD" ~/.claude/skills/job-application
```

## Start

Open the folder in your agent and say:

> Read AGENTS.md and start the setup. Begin with step 1 and don't change any of my files outside this folder.

It works through the [workflow](workflow/) one step at a time and asks you when something is unclear. It helps to have these ready:

- **the resume whose format you want to keep, as a Word file (.docx).** Every generated resume copies its look.
- other old resumes, your transcript, certificates and offer letters (tell it which folders)
- your LinkedIn profile (on LinkedIn you can save your profile as a PDF)
- your GitHub username and website, if you have them

You can stop any time. Progress is saved in `OWNER.md`, so a new chat can carry on.

## Afterwards, just ask

- "Add this project to my database: …"
- "Here's a job description. Does it fit me? Make me a one-page resume for it."
- "Find me 20 openings like this."
- "Apply to this one for me: <link>"
- "I applied to Acme today through their website. Log it."
- "What do I need to do this week?"
- "One-off resume for a tutoring job. Don't record anything."

## What's inside

| Path | What it is |
|---|---|
| `SKILL.md` | Lets your agent load this folder as a skill |
| `AGENTS.md` | The rules and commands your agent follows |
| `OWNER.md` | Your preferences, decisions and setup progress |
| `workflow/` | The guides: setup, finding, tailoring, applying, tracking |
| `resume-db/` | Your database and the resume generator |
| `tracker/` | Your job targets, openings, applications, answers and logins |
| `examples/demo/` | A filled-in example with a made-up person |
