from __future__ import annotations

import io
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import aiomt
from aiomt.__main__ import main


def run(*args: str, text: str = "", env: dict[str, str] | None = None) -> tuple[int, str, str]:
    done = subprocess.run(
        [sys.executable, "-m", "aiomt", *args],
        input=text.encode(),
        capture_output=True,
        timeout=60,
        check=False,
        cwd=Path(__file__).parent,  # The root has a folder with the name of the package
        env=os.environ | {"PYTHONUTF8": "1"} | (env or {}),
    )
    # Windows prints other line ends
    out, err = (stream.decode().replace("\r\n", "\n") for stream in (done.stdout, done.stderr))
    return done.returncode, out, err


def test_help_and_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as end:
        main([])
    assert end.value.code == 0
    assert "aiomt en ar" in capsys.readouterr().out
    code, out, _ = run("--version")
    assert code == 0
    assert re.fullmatch(r"aiomt \d+\.\d+\.\d+\s*", out)


def test_languages(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["languages"]) == 0
    out = capsys.readouterr().out
    assert "ar       Arabic (العربية)\n" in out
    assert "  pt-PT    European Portuguese\n" in out


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["en", "ar", "Hi", "-i", "x"], "not both"),
        (["en", "ar", "-i", "x", "-o", "x"], "overwrite"),
        (["en", "ar", "Hi", "--beam", "9"], "number from 1 to 8"),
        (["bench", "ar", "en"], "--text"),
        (["speech", "en", "ar", "x", "-o", "x"], "overwrite"),
    ],
)
def test_wrong_arguments(args: list[str], message: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as end:
        main(args)
    assert end.value.code == 2
    assert message in capsys.readouterr().err


def test_errors_are_one_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing = str(tmp_path / "missing.txt")
    for args, message in (
        (["en", "ar", "Hi", "--offline", "--cache", str(tmp_path)], "get it with `aiomt download`"),
        (["en", "xx", "Hi"], "see `aiomt languages`"),
        (["bench", "--text", missing], missing),
    ):
        assert main(args) == 1
        err = capsys.readouterr().err
        assert message in err
        assert err.startswith("aiomt: ")
        assert err.count("\n") == 1


@pytest.mark.parametrize(
    "args",
    [
        ["en", "xx", "--html", "Good", "morning"],
        ["en", "xx", "Good", "--html", "morning"],
        ["--html", "en", "xx", "Good morning"],
        ["en", "xx", "--", "-5 degrees"],
        ["bench", "--runs", "1", "en", "xx"],
        ["speech", "en", "--beam", "1", "xx", "talk.mp4"],
    ],
)
def test_options_in_any_place(args: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    """The unknown language is the error, and not the order of the arguments."""
    if args[0] == "speech":
        pytest.importorskip("aioasr")
    assert main(args) == 1
    assert "unknown language 'xx'" in capsys.readouterr().err


def test_speech_without_aioasr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(sys.modules, "aioasr", None)
    assert main(["speech", "en", "ar", "talk.mp4"]) == 1
    assert capsys.readouterr().err.endswith('`pip install "aiomt[speech]"`\n')


def test_speech_errors_are_one_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pytest.importorskip("aioasr")
    for source, message in (
        ("en", "get it with `aioasr download en`"),
        ("xx", "`aiomt languages`"),
    ):
        args = ["speech", source, "ar", "talk.mp4", "--offline", "--cache", str(tmp_path)]
        assert main(args) == 1
        err = capsys.readouterr().err
        assert message in err
        assert err.count("\n") == 1


def test_real_translations(cache: aiomt.ModelCache, tmp_path: Path) -> None:
    env = {"AIOMT_CACHE": str(cache.root)}
    code, out, err = run("en", "ar", "Good", "morning!", "--offline", env=env)
    assert (code, err) == (0, "")
    assert "صباح" in out
    assert run("en", "ar", "--offline", text="Good morning!\n", env=env)[1] == out
    source, target = tmp_path / "in.txt", tmp_path / "out.txt"
    source.write_text("\ufeffGood morning!\n", encoding="utf-8")
    code, printed, _ = run("en", "ar", "-i", str(source), "-o", str(target), env=env)
    assert (code, printed) == (0, "")
    assert target.read_text(encoding="utf-8") == out
    assert "<b>" in run("en", "ar", "--html", "A <b>red</b> car", env=env)[1]
    source.write_bytes(b"\xff\xfe\xfa")
    assert run("en", "ar", "-i", str(source), env=env)[2] == "aiomt: the text is not UTF-8\n"


def test_lines_from_a_person(
    cache: aiomt.ModelCache, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    keys = io.StringIO("Good morning!\n\nThank you!\n")
    keys.isatty = lambda: True  # type: ignore[method-assign]
    monkeypatch.setattr("sys.stdin", keys)
    assert main(["en", "ar", "--cache", str(cache.root)]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 2
