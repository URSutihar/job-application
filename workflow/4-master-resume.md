# Step 4: Master resume

**Goal:** one resume with everything resume-worthy. It can run to several pages. Tailored resumes pick from it.

1. **Propose what goes in.** Give the owner a short list: core, depth, only when needed, hidden. Adjust the tiers to their answer.
2. **Use their own resume as the template.** Follow [Setting up the template](#setting-up-the-template) below. This is done once.
3. **Fill in `profiles/master.yaml`** (any profile marked `master: true` works): sections with the strongest first, each entry in its home section, plus skill and coursework groups. `check` warns about any core or depth entry you missed.
4. **Generate it** from `resume-db/`:
   ```bash
   python3 tools/build_docx.py master ../Master_Resume.docx
   ```
5. **Look at the result** next to the original, in Word or as a PDF. Fonts, sizes, spacing, bullets, lines and date positions should all match. Don't call it done from the text alone.
6. **Review the drafts.** `python3 tools/sot.py drafts` lists them. Go through a few at a time: keep, reword or remove. Set `approved` only on the owner's yes, then regenerate. They can leave some for later, and review each one when a job first needs it.

Tick step 4 in `OWNER.md`. Setup is finished.

## Setting up the template

Every generated resume should look like the owner made it. The tool copies the formatting straight out of their Word file.

1. **Get the file.** Ask which resume has the format they want. Copy it to `resume-db/template/resume.docx`; never edit the original. If it's a PDF or Google Doc, ask them to open it in Word (or download it) as `.docx`. If they have no resume, skip this section: the built-in layout is used.
2. **Look at it.** Open it in Word, or convert it to a PDF or image, so you know what it should look like.
3. **Read how it's built,** from `resume-db/`:
   ```bash
   python3 tools/word_template.py inspect template/resume.docx
   ```
   It lists every block (paragraph or table) with a number, and splits the text into numbered pieces:
   ```
   [2] <Heading1> 0:'EXPERIENCE' (bold 11pt)
   [3] 0:'Acme' (bold) <tab> 1:'Paris'
   [4] 0:'Data Intern' (italic) <tab> 1:'May 2025 – Aug 2025' (italic)
   [5] <list> 0:'Built a daily report...'
   ```
4. **Fill in `template` in `style.yaml`.** Point each kind of line at a block that shows it well. For the example above:
   ```yaml
   date_format: Mon YYYY
   date_join: ' – '
   template:
     file: template/resume.docx
     head: [0, 1]
     header: 2
     entry_lines:
     - {block: 3, pieces: {0: '{heading}', 1: '{location}'}}
     - {block: 4, pieces: {0: '{role}', 1: '{dates}'}}
     bullet: 5
   ```
   - One piece can hold several fields: `'{role}, {location}'`. Commas and brackets next to an empty field are left out.
   - Pieces you don't list are dropped.
   - If a title and role share one block, list all their pieces under that block.
   - Set `label_line`, `detail_line` and the two gaps if the resume has them.
   - Pick a clean example block. In many resumes one line is formatted slightly differently from the rest.
5. **Generate and compare.** Build the master, open it next to the original and fix the settings until they match. Then show the owner and get a yes.
6. Note the choice in `OWNER.md`, including their usual section order and page limit.

**Limits.** The name and contact lines are copied word for word, so update them in the template file. Text boxes, sidebars and multi-column pages can't be filled in; `inspect` points them out. If the owner's resume uses them, tell them, and agree on a simpler version of the same design.
