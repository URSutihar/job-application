# Tailoring a resume to a job

## Does it fit?

If the owner only asks whether a job fits, answer that: what matches, what's missing, and anything that rules them out (visa, dates, degree). Be honest about gaps. Don't log it or make a resume unless asked.

## Make the resume

1. Read the job description. List what it really asks for and the words it uses.
2. Find matches: `python3 tools/sot.py list skill=sql`, `list section=research`, and so on. Check `jd` entries too.
3. Copy `templates/profile.yaml` (or the closest existing profile) to `profiles/<company-role>.yaml`.
4. Choose:
   - **sections** in order of what matters for this job
   - **headings** from `sections.yaml`: the same section can be RESEARCH for one job and PHYSICS for another
   - **entries**, usually 6 to 12 for one page
   - **lens** and `max_bullets`
   - skill and coursework groups that fit. Leave out anything irrelevant.
5. Preview with `python3 tools/sot.py render <profile>`. It lists entries that have no approved bullet; those print their summary instead. Agree wording for them with the owner and save it to the entry, so it's there next time.
6. Generate the Word file into `tracker/documents/resumes/`:
   ```bash
   python3 tools/build_docx.py <profile> ../tracker/documents/resumes/<name>.docx
   ```
7. For a PDF, use Word (Save As, PDF) or LibreOffice:
   ```bash
   soffice --headless --convert-to pdf <file.docx>
   ```
8. Check the page count and look at the page itself. It should look like the owner's own resume.

Never add a skill or result just because the job asks for it. Every word must trace back to the database.

**Cover letters and application answers** follow the same rule: facts from the database, the owner's voice, and their approval before anything is sent.

## One-off resumes

If the owner says not to record anything, build the profile in a temporary copy of `resume-db/`, write only the finished file where they asked, and leave this repo unchanged.
