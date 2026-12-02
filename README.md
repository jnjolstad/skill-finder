# skill-finder

Find the agent skill you need before you start a task. It searches a local index of skills and, optionally, GitHub for `SKILL.md` files, then prints a ranked shortlist.

**It never installs, clones, or runs anything it finds.** You review the list and install by hand.

## Usage

```sh
# Search a local skill index (a SQLite file with table `items`)
python3 skill_finder.py "terraform azure" --index ~/skills/library.sqlite

# Also search GitHub (needs a token in GITHUB_TOKEN with read access)
GITHUB_TOKEN=... python3 skill_finder.py "pdf forms" --index library.sqlite --github

# Machine-readable output
python3 skill_finder.py "react performance" --json
```

Environment: `SKILL_INDEX` can replace `--index`.

## How results are ranked

1. Term hits in the skill name count three times; hits in the description count once.
2. Ties are broken by GitHub stars, then name. Stars are a weak signal, so check the source and license before installing.

Each result shows the source, license, last push date (GitHub only), and the file path.

## Index format

The local index needs a table `items` with columns `name`, `kind` (`skill` or other), `description`, `source`, `path`, and `license`. Only `kind = 'skill'` rows are searched.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Security notes

- Search results, READMEs and descriptions are untrusted text. The tool shows them but never follows instructions in them.
- Use a fine-grained GitHub token with read-only access to public repositories.
- Review a skill's files and any install or hook scripts before you install it.

## License

MIT. See [LICENSE](LICENSE).
