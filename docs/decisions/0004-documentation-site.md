# 0004. Documentation Site: Zensical, Built from the Repository Root, on GitHub Pages

- Status: Accepted
- Date: 2026-12-04
- Task: none

## Context

The documentation is spread across the repository: requirements, decision records and the usage guide in `docs/`, and a README in each data and code folder. The documents cite each other by identifier (FR3, ADR 0002, T22), and a reader needs one place to browse them with working links between them. The same Markdown files also have to read correctly on GitHub, so a link has to resolve the same way in both places.

The usual MkDocs toolchain is in transition:

- Material for MkDocs, the theme most MkDocs sites use, received its last fixes on November 5, 2026. Its authors now develop Zensical.
- MkDocs 2.0 removes the plugin system and moves configuration from YAML to TOML, so it does not run Material for MkDocs.
- Zensical reads an existing `mkdocs.yml` and uses the same Markdown dialect (Python Markdown with PyMdown Extensions). It has not reached version 1.0.

## Options considered

Generator:

- MkDocs 1.6 with Material for MkDocs: mature and widely documented, but neither project receives fixes any more.
- MkDocs 2.0: the maintained line of MkDocs, but without plugins or the Material theme.
- Zensical: maintained by the Material for MkDocs authors and reads `mkdocs.yml`, but before version 1.0.

Source folder:

- `docs/` as the site source, pulling in the folder READMEs with the snippets extension: keeps the site source in one folder. Tested with Zensical 0.1.5, links inside an included README resolve from the including page rather than from the README, and strict mode does not check them.
- The repository root as the site source: every Markdown file is published at its own path, so a relative link means the same thing on GitHub and on the site, and strict mode checks every link. Tested with Zensical 0.1.5: a link to a missing page fails the build.

Hosting:

- GitHub Pages: free for a public repository, deployed by a workflow in the same repository.
- A separate static host that builds from a private repository: keeps the repository private, but adds an account and a deployment outside GitHub.

## Decision

Build the site with Zensical from a plain `mkdocs.yml` at the repository root, with the repository root as the source folder, and publish it to GitHub Pages from `main`. The repository is public so that Pages is free.

## Consequences

- A broken link between documents fails `uv run --group docs zensical build --strict`, which CI runs on every pull request that is not a draft. A draft pull request is not built until it is marked ready for review.
- The site is tied to Zensical. MkDocs 1.6 refuses the repository root as the source folder (tested), so moving back to it would mean moving the documentation into a child folder and changing how the folder READMEs are published.
- Non-Markdown files in the repository, such as scripts and configuration files, are copied to the site as plain files, so links to them from the documentation keep working. A link to a folder that has no README has no page on the site and points to the folder on GitHub instead.
- The site is published only from `main`, so a documentation change appears after its pull request merges.
- Making the repository public also publishes its full history, including documents removed in earlier commits.
- Worth revisiting if Zensical drops `mkdocs.yml` support, stops releasing, or stops accepting the repository root as the source folder.
