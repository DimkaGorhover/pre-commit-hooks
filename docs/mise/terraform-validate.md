# terraform validate

!!! warning "Prefer pre-commit-terraform"

    Use [pre-commit-terraform](https://github.com/antonbabenko/pre-commit-terraform)
    in real projects: the Terraform community maintains it and it covers many
    more cases. This page is only an example of running the tool without
    cloning a third-party hook repo.

Validates every Terraform module that has a changed `.tf` file. Replaces
`terraform_validate` from
[pre-commit-terraform](https://github.com/antonbabenko/pre-commit-terraform).

## Hook

`terraform validate` works on a directory, not on files, and needs an
initialized module. A mise task turns the changed files into their unique
directories, runs `init -backend=false` there (no state access, only providers
and modules), then validates:

```toml
[tasks."terraform:validate"]
description = "validate the Terraform modules of the given files"
shell = "bash -c"
usage = 'arg "<files>" var=#true'
run = '''
set -uo pipefail
rc=0
for d in $(printf '%s\n' ${usage_files} | xargs -n1 dirname | sort -u); do
  terraform -chdir="$d" init -backend=false -input=false >/dev/null &&
    terraform -chdir="$d" validate -no-color || rc=1
done
exit $rc
'''
```

The hook only passes the changed files to it:

```yaml
repos:
  - repo: local
    hooks:
      - id: terraform-validate
        name: terraform validate
        language: system
        entry: mise run terraform:validate --
        files: \.tf$
        require_serial: true
```

- `--` ends the mise options, so every file name goes to the task.
- `rc` keeps going after a failed module, so one run reports all of them.
- `require_serial: true` stops parallel batches from running `init` on the
    same directory at once.

!!! warning "Lock files"

    `init` writes `.terraform.lock.hcl` in each validated directory. Commit
    them, or the next `init` picks provider versions again.

## mise

=== "mise.toml"

    ```toml
    [tools]
    terraform = "1.16" # match required_version in versions.tf
    ```

=== "CLI"

    ```sh
    mise use terraform@1.16
    ```
