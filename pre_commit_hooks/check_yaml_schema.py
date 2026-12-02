from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from functools import cache, partial
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import url2pathname

import click
import jsonschema
import yaml
from referencing import Registry, Resource, Specification
from referencing.exceptions import Unresolvable
from referencing.jsonschema import specification_with

from pre_commit_hooks.util import project_dir

HEADER = re.compile(r"^#\s*yaml-language-server:\s*\$schema=(\S+)\s*$")


class Loader(yaml.SafeLoader):
    """SafeLoader with YAML 1.2 scalars: dates stay strings, only true/false are bools, `22:22` is no base-60 number."""


DROPPED = ("tag:yaml.org,2002:timestamp", "tag:yaml.org,2002:bool")
NUMBERS = ("tag:yaml.org,2002:int", "tag:yaml.org,2002:float")
Loader.yaml_implicit_resolvers = {
    key: [
        (tag, re.compile("(?!.*:)" + regexp.pattern, regexp.flags) if tag in NUMBERS else regexp)
        for tag, regexp in resolvers
        if tag not in DROPPED
    ]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
Loader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF")
)


def find_schema(filename: str) -> str | None:
    """Schema from the leading comment block's yaml-language-server header, or None."""
    with open(filename, encoding="utf-8-sig") as f:  # -sig: a BOM would hide the header
        for line in f:
            if not line.startswith("#"):
                return None  # header must be in the leading comment block
            match = HEADER.match(line)
            if match:
                schema = match.group(1)
                if schema.startswith("http://"):
                    raise ValueError(f"insecure http:// schema URL: {schema}")
                if schema.startswith("https://"):
                    return schema
                if schema.startswith("file://"):
                    return os.path.realpath(url2pathname(urlparse(schema).path))
                # local paths are relative to the YAML file, like yaml-language-server
                return os.path.realpath(os.path.join(os.path.dirname(filename), schema))
    return None


@cache  # every item behind a `$ref` would load the file again; callers never mutate
def load_json(uri: str) -> Any:
    if uri.startswith("https://"):
        with urllib.request.urlopen(uri, timeout=30) as r:
            return json.load(r)
    if uri.startswith("file://"):
        uri = url2pathname(urlparse(uri).path)
    with open(uri, encoding="utf-8") as f:
        return json.load(f)


def retrieve(uri: str, dirs: tuple[str, ...], spec: Specification) -> Resource:
    """Fetches $refs: https always, file:// only inside `dirs`.

    referencing doesn't say which schema asked, so a remote schema reached from a local one could
    point anywhere on disk and get the file echoed in errors: `dirs` keeps that to repo files.
    """
    if uri.startswith("file://"):
        path = os.path.realpath(url2pathname(urlparse(uri).path))
        if not any(os.path.commonpath([d, path]) == d for d in dirs):
            raise ValueError(f"file:// $ref outside the repo and the schema's directory: {uri}")
    elif not uri.startswith("https://"):
        raise ValueError(f"only https:// and file:// $refs are supported: {uri}")
    return Resource.from_contents(load_json(uri), default_specification=spec)  # no $schema: root's draft


@click.command()
@click.argument("filenames", nargs=-1)
def main(filenames: tuple[str, ...]) -> int:
    """Validates YAML files against the schema in their yaml-language-server header."""
    by_schema: dict[str, list[str]] = defaultdict(list)
    retv = 0
    for filename in filenames:
        try:
            schema = find_schema(filename)
        except ValueError as e:
            click.echo(f"{filename}: {e}")
            retv = 1
            continue
        if schema:
            by_schema[schema].append(filename)

    for uri, files in by_schema.items():
        try:
            schema = load_json(uri)
            cls = jsonschema.validators.validator_for(schema)
            cls.check_schema(schema)
        except (OSError, ValueError, jsonschema.SchemaError) as e:
            click.echo(f"{uri}: cannot load schema: {e}")
            retv = 1
            continue
        remote = uri.startswith("https://")
        base = uri if remote else Path(uri).as_uri()  # where relative $refs and a relative $id start
        dirs = () if remote else (os.path.realpath(project_dir()), os.path.dirname(uri))
        spec = specification_with(cls.META_SCHEMA["$id" if "$id" in cls.META_SCHEMA else "id"])  # draft 3/4: `id`
        # ponytail: no on-disk schema cache, each run re-downloads https schemas; add one if runs get slow
        registry = Registry(retrieve=partial(retrieve, dirs=dirs, spec=spec)).with_resource(
            base, Resource.from_contents(schema, default_specification=spec)
        )
        # validate through a $ref, not the schema itself: drafts <= 7 ignore an $id beside a root $ref
        validator = cls({"$ref": base}, registry=registry, format_checker=cls.FORMAT_CHECKER)
        for filename in files:
            try:
                with open(filename, encoding="utf-8") as f:
                    docs = list(yaml.load_all(f, Loader)) or [None]  # empty file: one null doc
            except yaml.YAMLError as e:
                click.echo(f"{filename}: {e}")
                retv = 1
                continue
            for i, instance in enumerate(docs, 1):
                where = f"{filename}" if len(docs) == 1 else f"{filename}[doc {i}]"
                try:
                    errors = list(validator.iter_errors(instance))
                except Unresolvable as e:  # $ref that can't be fetched or found
                    click.echo(f"{where}: cannot resolve $ref: {e}")
                    retv = 1
                    continue
                for error in errors:
                    click.echo(f"{where}::{error.json_path}: {error.message}")
                    retv = 1
    sys.exit(retv)


if __name__ == "__main__":
    main()
