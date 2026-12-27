# Step 4: Master resume

**Goal:** one resume with everything resume-worthy. It can run to several pages. Tailored resumes pick from it.

1. **Propose what goes in.** Give the owner a short list: core, depth, only when needed, hidden. Adjust the tiers to their answer.
2. **Match their format.** If they have a resume they like, describe its format back to them: page size, font, section order, how titles and dates are laid out. Once they confirm, set `resume-db/style.yaml`, and record the format in `OWNER.md`. For layout changes beyond that file, edit `tools/build_docx.py`.
3. **Fill in `profiles/master.yaml`:** sections with the strongest first, each entry in its home section, plus skill and coursework groups. `check` warns about any core or depth entry you missed.
4. **Generate it** from `resume-db/`:
   ```bash
   python3 tools/build_docx.py master ../Master_Resume.docx
   ```
5. **Look at the result.** Open or convert the file and check for bad line breaks and cramped spacing. Don't call it done from the text alone.
6. **Review the drafts.** `python3 tools/sot.py drafts` lists them. Go through a few at a time: keep, reword or remove. Set `approved` only on the owner's yes, then regenerate. They can leave some for later, and review each one when a job first needs it.

Tick step 4 in `OWNER.md`. Setup is finished.
