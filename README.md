# Job application kit

A folder your AI coding agent (Codex, Claude Code or similar) uses to:

1. **Collect** everything you've done into one database, with a source for every fact.
2. **Generate** a master resume, and a tailored resume for each job, in the same format as your own Word resume.
3. **Track** every application, from finding the role to the final answer.

Everything is plain text (YAML) plus a few small Python tools. You talk to the agent; it edits the files.

## ⚠️ Keep your copy private

Your filled-in copy will hold your phone number, grades, employers and contacts. This starter is public, and **a fork of a public repo is also public**, so don't fork it. Make your own private copy:

```bash
git clone https://github.com/URSutihar/job-application.git my-job-application
cd my-job-application
git remote remove origin
```

If you want it on GitHub, create a new **private** repo and add that as the remote.

## Set up

You need Python 3.9 or newer.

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
- "I applied to Acme today through their website. Log it."
- "What do I need to do this week?"
- "One-off resume for a tutoring job. Don't record anything."

## What's inside

| Path | What it is |
|---|---|
| `AGENTS.md` | The rules and commands your agent follows |
| `OWNER.md` | Your preferences, decisions and setup progress |
| `workflow/` | The steps, in order |
| `resume-db/` | Your database and the resume generator |
| `tracker/` | Your applications |
| `examples/demo/` | A filled-in example with a made-up person |
