# Example database

Everything here is made up: "Alex Rivera" is not a real person. It shows what a filled-in database looks like. Run from `resume-db/`:

```bash
python3 tools/sot.py check --db ../examples/demo
python3 tools/sot.py render master --db ../examples/demo
python3 tools/build_docx.py acme-data ../examples/demo/build/demo.docx --db ../examples/demo
```
