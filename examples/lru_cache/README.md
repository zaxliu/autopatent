# Example: LRU cache eviction strategy

This is a public-domain technical seed used to demonstrate the autopatent flow.
No real product, organization, or proprietary technology is referenced.

## Usage

Copy this directory to create a new patent work repo:

```bash
export AUTOPATENT_ROOT=/path/to/autopatent
mkdir -p ~/patents/lru_cache && cd ~/patents/lru_cache
cp $AUTOPATENT_ROOT/examples/lru_cache/idea.md .
git init
cp $AUTOPATENT_ROOT/patent.gitignore .gitignore
git add . && git commit -m "seed idea"
```

Then open Claude Code in `~/patents/lru_cache/` and tell it:
```
Read $AUTOPATENT_ROOT/PROGRAM.md and start a run
```

Expected outputs (in the work repo):

- `lru_cache_交底书.md` — the iterated disclosure
- `lru_cache_交底书.docx` — the final converted document
- `results.tsv` — iteration log (gitignored)
