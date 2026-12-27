# Step 3: Database

**Goal:** one YAML file per item in `resume-db/`, each with its evidence. The same steps apply later for adding a single item.

## First time

1. Fill in `profile.yaml`, `education.yaml` and `sources.yaml`.
2. Adjust the lists to the owner: `periods` and `domains` in `taxonomy.yaml`, plus `skills.yaml` and `sections.yaml`.
3. Students: add one `courses/<term>.yaml` per term from `templates/course.yaml`.
4. Look at `examples/demo/` for the finished shape.

## For each item

1. Copy `templates/entry.yaml` to `entries/<type>/YYYY-MM_slug.yaml`.
2. Add new people, organisations and skills to their files first.
3. Write a one-sentence `summary` a stranger would understand.
4. Add `evidence`: the source, the exact path or URL, and what it proves.
5. Add `decisions` from step 2, with dates.
6. List every section it could appear in; the first is its home.
7. Set the tier:

| Tier | Meaning |
|---|---|
| `core` | In the master resume. Real responsibility or a clear result; useful for most jobs. |
| `depth` | In the master resume. Niche, but shows depth for some jobs. |
| `jd` | Not in the master. Use when a job calls for it. |
| `hidden` | Record only. The owner wants it kept off resumes. |

8. Write bullets. Keep the owner's own wording where it exists and is accurate (`approved`). Anything you write is `draft`.

Record everything, even small things. The tier decides what gets shown, so nothing is lost.

## Good bullets

- Verb first, then what, how and the result.
- Say what the owner did, not what the team did.
- Substance over buzzwords: what the thing does matters more than library names.
- Use numbers only if a reader outside the field would understand them.
- Tag each with a `lens` (software, data, leadership…) so tailored resumes can pick the right ones.

## Finish

Run `python3 tools/sot.py check`: 0 errors. Tick step 3 in `OWNER.md` and go to [step 4](4-master-resume.md).
