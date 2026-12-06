# Changelog

## [0.2.2] - 2026-12-06

### 🐛 Fixed

- **check-catalog-info:** 📇 An `.nvmrc` like `lts/*` no longer hides the Node version from `engines.node` in `package.json`; pins without a version number are skipped instead of resolving to the newest cycle
- **check-catalog-info:** 📇 An asdf `golang` pin in `.tool-versions` now sets the `go` cycle, like a mise `go` pin does
- **check-catalog-info:** 📇 Running the hook outside a git repo prints "not a git repo" instead of a Python traceback

## [0.2.1] - 2026-12-02

### 🐛 Fixed

- **check-yaml-schema:** 📐 Unquoted values like `22:22` or `1:20.5` are read as strings, as yaml-language-server reads them, instead of base-60 numbers — no more false "is not of type 'string'" errors on port mappings and times
- **check-catalog-info:** 📇 `--offline` with nothing cached skips a pinned product instead of writing a guessed cycle that may not exist (`nodejs@20.11` instead of `nodejs@20`)
- **check-catalog-info:** 📇 The Gradle wrapper in `gradle/wrapper/` now updates an existing `gradle` cycle, and a Terraform `required_version` from a nested module only fills a gap instead of overwriting the annotation
- **check-agent-files-tokens:** 🧮 A file that is not UTF-8 is reported instead of crashing the hook and leaving the remaining files unchecked

## [0.2.0] - 2026-12-02

### 💥 Breaking

- **check-symlinks-outside-repo:** 🔗 `--format` now takes only `plain` or `csv` (csv inside an AI agent, plain otherwise); `table` and `tree` are gone, along with the `rich` dependency they pulled into every hook environment. Configs passing `--format=table` or `--format=tree` now fail with "invalid choice" — switch them to `--format=plain` or `--format=csv`

### 🐛 Fixed

- **check-yaml-schema:** 📐 Local schemas split across files work: relative `$ref`s and a relative `$id` resolve against the schema file, also for draft 4–7 schemas whose root is a `$ref`
- **check-yaml-schema:** 📐 A `$ref` target without a `$schema` line no longer crashes the hook
- **check-yaml-schema:** 📐 Files starting with a UTF-8 BOM and `$schema=file://...` headers are now validated instead of being skipped or failing with "No such file"
- **check-yaml-schema:** 📐 Each `$ref` target is loaded once per run instead of once per item that uses it
- **check-catalog-info:** 📇 Monorepos get their real versions: `go.mod`, `pom.xml`, Gradle, `rust-toolchain.toml`, `package.json`, `composer.json`, `pyproject.toml` and the version dotfiles are found below the repo root. A version from a nested file only fills a gap in `endoflife.date/products` and never overwrites a cycle you set; pin it in `mise.toml` or `.tool-versions` to force it
- **check-catalog-info:** 📇 A Gradle build without a Java toolchain no longer drops the Java version taken from `pom.xml`
- **check-catalog-info:** 📇 A product listed without `@cycle` gets one filled in instead of failing with "missing @cycle"
- **check-catalog-info:** 📇 A dead or hanging network costs one API timeout per run instead of one per product — commits no longer stall for minutes offline; an HTTP error for one product no longer blocks the others
- **check-symlinks-outside-repo:** 🔗 On Windows, a symlink to another drive is reported as outside the repo instead of crashing the hook

### 🔒 Security

- **check-yaml-schema:** 📐 `file://` `$ref`s must stay inside the repo or the local schema's directory, so a remote schema reached through the chain can't make the hook print other files from your machine

### 📚 Documentation

- 📖 The terraform validate page runs it through a mise task and recommends pre-commit-terraform for more Terraform hooks

## [0.1.0] - 2026-11-12

First release.

### ✨ Added

- **check-symlinks-outside-repo:** 🔗 Fails on symlinks that resolve outside the repository — they leak host-specific paths and break on every other checkout. `--format` picks `plain`, `csv`, `table` or `tree` output; by default it's csv inside an AI agent, tree on a terminal and plain when piped
- **check-agent-files-tokens:** 🧮 Fails when agent guideline files (`AGENTS.md`, `CLAUDE.md`, skill markdown, ...) go over a token budget, 2500 `o200k_base` tokens by default — oversized files eat context and lower instruction adherence
- **check-yaml-schema:** 📐 Validates YAML against the schema declared in its `yaml-language-server` header, including every document of a multi-document file
- **check-catalog-info:** 📇 Requires a root Backstage `catalog-info.yaml` and fixes what it can: adds the schema header, defaults `metadata.namespace`, and keeps the `endoflife.date/products` annotation in sync with the languages and version pins found in the repo. `--offline` and `--cache-ttl` control the endoflife.date cache
- **mdformat:** 📝 Formats Markdown with a shared plugin set that keeps MkDocs admonitions and content tabs intact — projects stop copy-pasting the local hook definition

### 📚 Documentation

- 📖 Documentation site with a page per hook, plus pages showing how to run gitleaks, ryl, shellcheck, shfmt, ruff, terraform fmt/validate and tflint as `repo: local` hooks with tools installed by mise
