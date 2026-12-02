from __future__ import annotations

import io
import json
import os

import pytest
from click.testing import CliRunner

from pre_commit_hooks import check_yaml_schema as mod
from pre_commit_hooks.check_yaml_schema import main

SCHEMA = '{"type": "object", "required": ["name"]}'


@pytest.fixture(autouse=True)
def clear_schema_cache():
    mod.load_json.cache_clear()


def serve(monkeypatch, schemas: dict[str, object]) -> None:
    monkeypatch.setattr(
        mod.urllib.request, "urlopen", lambda uri, timeout: io.BytesIO(json.dumps(schemas[uri]).encode())
    )


def run(*args: str) -> int:
    return CliRunner().invoke(main, args).exit_code


def invoke(*args: str):
    return CliRunner().invoke(main, args)


@pytest.mark.parametrize(
    ("content", "expected"),
    (
        ("# yaml-language-server: $schema=../schema.json\nname: x\n", 0),
        ("# yaml-language-server: $schema=../schema.json\nother: x\n", 1),
        ("# a comment\n# yaml-language-server: $schema=../schema.json\nother: x\n", 1),
        ("other: x\n", 0),  # no header: skipped
        ("other: x\n# yaml-language-server: $schema=../schema.json\n", 0),  # header after content: ignored
        ("# yaml-language-server: $schema=http://example.com/s.json\nname: x\n", 1),
    ),
)
def test_main(tmpdir, content, expected):
    tmpdir.join("schema.json").write(SCHEMA)
    f = tmpdir.join("d", "f.yaml")
    f.write(content, ensure=True)
    assert run(str(f)) == expected


def test_main_missing_local_schema(tmpdir):
    f = tmpdir.join("f.yaml")
    f.write("# yaml-language-server: $schema=missing.json\nname: x\n")
    assert run(str(f)) != 0


def test_main_yaml_1_2_scalars(tmpdir):
    tmpdir.join("schema.json").write(
        '{"required": ["on"], "properties": {"d": {"type": "string"}, "y": {"type": "string"},'
        ' "t": {"type": "string"}, "f": {"type": "string"}, "i": {"type": "integer"}}}'
    )
    f = tmpdir.join("f.yaml")
    f.write(
        "# yaml-language-server: $schema=schema.json\non: x\nd: 2024-01-01\ny: yes\nt: 22:22\nf: 1:20.5\ni: 1_000\n"
    )
    assert run(str(f)) == 0


def test_main_invalid_yaml(tmpdir):
    tmpdir.join("schema.json").write(SCHEMA)
    f = tmpdir.join("f.yaml")
    f.write("# yaml-language-server: $schema=schema.json\nname: [x\n")
    assert run(str(f)) == 1


@pytest.mark.parametrize(
    ("docs", "expected"),
    (("name: a\n---\nname: b\n", 0), ("name: a\n---\nother: b\n", 1)),
)
def test_main_multi_document(tmpdir, docs, expected):
    tmpdir.join("schema.json").write(SCHEMA)
    f = tmpdir.join("f.yaml")
    f.write("# yaml-language-server: $schema=schema.json\n---\n" + docs)
    result = invoke(str(f))
    assert result.exit_code == expected
    if expected:
        assert f"{f}[doc 2]::$: 'name' is a required property" in result.output


def test_main_unresolvable_ref(tmpdir):
    tmpdir.join("schema.json").write('{"$ref": "missing.json"}')
    f = tmpdir.join("f.yaml")
    f.write("# yaml-language-server: $schema=schema.json\nname: x\n")
    result = invoke(str(f))
    assert result.exit_code == 1
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert "cannot resolve $ref" in result.output


@pytest.mark.parametrize(("value", "expected"), (("1", 0), ('"x"', 1)))
def test_main_relative_local_ref(tmpdir, value, expected):
    tmpdir.join("s", "schema.json").write('{"properties": {"x": {"$ref": "defs.json"}}}', ensure=True)
    tmpdir.join("s", "defs.json").write('{"type": "integer"}')
    f = tmpdir.join("f.yaml")
    f.write(f"# yaml-language-server: $schema=s/schema.json\nx: {value}\n")
    result = invoke(str(f))
    assert result.exit_code == expected, result.output
    assert "cannot resolve" not in result.output


def test_remote_schema_cannot_read_local_files(tmpdir, monkeypatch):
    tmpdir.join("secret.json").write('{"enum": ["TOP-SECRET"]}')
    serve(monkeypatch, {"https://example.com/s.json": {"properties": {"x": {"$ref": f"file://{tmpdir}/secret.json"}}}})
    f = tmpdir.join("f.yaml")
    f.write("# yaml-language-server: $schema=https://example.com/s.json\nx: 1\n")
    result = invoke(str(f))
    assert result.exit_code == 1
    assert "cannot resolve $ref" in result.output
    assert "TOP-SECRET" not in result.output


def test_remote_schema_behind_local_one_cannot_read_outside_files(tmpdir, monkeypatch):
    tmpdir.join("secret.json").write('{"enum": ["TOP-SECRET"]}')
    serve(monkeypatch, {"https://example.com/r.json": {"$ref": f"file://{tmpdir}/secret.json"}})
    tmpdir.join("s", "schema.json").write('{"properties": {"x": {"$ref": "https://example.com/r.json"}}}', ensure=True)
    f = tmpdir.join("f.yaml")
    f.write("# yaml-language-server: $schema=s/schema.json\nx: 1\n")
    result = invoke(str(f))
    assert result.exit_code == 1
    assert "cannot resolve $ref" in result.output
    assert "TOP-SECRET" not in result.output


@pytest.mark.parametrize(
    "schema",
    (
        '{"$schema": "http://json-schema.org/draft-07/schema#", "$ref": "defs.json"}',  # $id beside $ref is ignored
        '{"$id": "schema.json", "$ref": "defs.json"}',  # relative $id
        '{"$schema": "http://json-schema.org/draft-04/schema#", "$ref": "defs.json"}',
    ),
)
@pytest.mark.parametrize(("value", "expected"), (("1", 0), ('"x"', 1)))
def test_main_root_ref(tmpdir, schema, value, expected):
    tmpdir.join("schema.json").write(schema)
    tmpdir.join("defs.json").write('{"type": "integer"}')
    f = tmpdir.join("f.yaml")
    f.write(f"# yaml-language-server: $schema=schema.json\n{value}\n")
    result = invoke(str(f))
    assert result.exit_code == expected, result.output
    assert "cannot resolve" not in result.output


def test_main_file_uri_header(tmpdir):
    tmpdir.join("schema.json").write(SCHEMA)
    f = tmpdir.join("d", "f.yaml")
    f.write(f"# yaml-language-server: $schema=file://{tmpdir}/schema.json\nother: x\n", ensure=True)
    result = invoke(str(f))
    assert result.exit_code == 1
    assert "'name' is a required property" in result.output


def test_ref_loaded_once(tmpdir, monkeypatch):
    tmpdir.join("schema.json").write('{"type": "array", "items": {"$ref": "defs.json"}}')
    tmpdir.join("defs.json").write('{"type": "integer"}')
    f = tmpdir.join("f.yaml")
    f.write("# yaml-language-server: $schema=schema.json\n[1, 2, 3, 4, 5]\n")
    opened = []

    def counting_open(path, *args, **kwargs):
        opened.append(os.path.basename(path))
        return open(path, *args, **kwargs)

    monkeypatch.setattr(mod, "open", counting_open, raising=False)
    assert run(str(f)) == 0
    assert opened.count("defs.json") == 1


def test_main_bom(tmpdir):
    tmpdir.join("schema.json").write(SCHEMA)
    f = tmpdir.join("f.yaml")
    f.write_binary(b"\xef\xbb\xbf# yaml-language-server: $schema=schema.json\nother: x\n")
    assert run(str(f)) == 1
