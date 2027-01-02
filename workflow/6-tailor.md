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
   - Name exact bullets with `bullets: [key, key]`, or a different `heading`, when one job needs it.
5. Preview with `python3 tools/sot.py render <profile>`.
6. **Drafts that suit this job:** show the owner each draft bullet you'd like to use, and ask: keep, change or leave out. Save the answer to the entry as `approved` (or leave it `draft`), so it's ready next time. Don't bring up drafts that don't fit the job. An entry with no approved bullet prints its summary instead.
7. Make the Word file, then the PDF, from `resume-db/`. Name it as `OWNER.md` says. If it says nothing, use `<Full_Name>_<Company>_<Role_Name>_<JobID>`, for example `Alex_Tan_Acme_Data_Analyst_Intern_12345`: underscores for spaces, no other symbols, and no job ID if the posting has none. Cover letters add `_Cover_Letter`.
   ```bash
   python3 tools/build_docx.py <profile> ../tracker/documents/<company>/resumes/<name>.docx
   ```
   ```bash
   python3 tools/to_pdf.py ../tracker/documents/<company>/resumes/<name>.docx
   ```
8. Check the page count, and look at the page itself. It should look like the owner's own resume.

Never add a skill or result just because the job asks for it. Every word must trace back to the database.

## Cover letters

Mostly optional. Write one when the owner asks or the portal requires it.

1. Read the job description and the company's `portal-form.md`. Its "Written answers" may already say why the owner wants to work there. If not, ask them: that reason must be theirs, not invented.
2. Write it as plain text in `tracker/documents/<company>/cover-letters/<name>.md`. Aim for under one page:
   - why this role at this company, in the owner's own reasons
   - two or three things from `resume-db` that match what the job asks for
   - a short close
3. Show the owner the text and get their yes.
4. Make the files, from `resume-db/`. The letter gets the same name and contact lines as the resume:
   ```bash
   python3 tools/build_docx.py --letter ../tracker/documents/<company>/cover-letters/<name>.md ../tracker/documents/<company>/cover-letters/<name>.docx
   ```
   ```bash
   python3 tools/to_pdf.py ../tracker/documents/<company>/cover-letters/<name>.docx
   ```
5. Save any new reason or answer under "Written answers", so it can be reused.

## Written answers

For questions like "Why this company?" or "Describe a challenge":

- Look for a saved answer first: `application-answers.md` if it isn't about one company, otherwise that company's `portal-form.md`.
- If there isn't one, draft it from `resume-db` and the owner's own reasons, get their yes, and save it with the question and date.

## One-off resumes

If the owner says not to record anything, build the profile in a temporary copy of `resume-db/`, write only the finished file where they asked, and leave this repo unchanged.
