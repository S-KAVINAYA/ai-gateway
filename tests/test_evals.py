from app import config, llm
from evals import run


def test_scoring():
    assert run.is_correct("It is a QUEUE.", [["queue"]])
    assert not run.is_correct("atomicity only", [["atomicity"], ["durability"]])


def test_bad_change_is_blocked(tmp_path, monkeypatch):
    answer = {"text": "queue"}

    async def fake_ask(message):
        return answer["text"], 1, "m", 1

    cases = tmp_path / "cases.json"
    cases.write_text('[{"question": "q", "must_include": [["queue"]]}]')
    monkeypatch.setattr(run, "CASES_FILE", cases)
    monkeypatch.setattr(run, "BASELINE_FILE", tmp_path / "baseline.json")
    monkeypatch.setattr(config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(config, "LLM_BACKUP_MODEL", "backup")
    monkeypatch.setattr(llm, "ask_model", fake_ask)
    assert run.main(["--save-baseline", "--pause", "0"]) == 0
    assert run.main(["--pause", "0"]) == 0
    answer["text"] = "wrong"
    assert run.main(["--pause", "0"]) == 1


def test_unfinished_runs_are_not_scored(tmp_path, monkeypatch):
    async def broken(message):
        raise llm.LLMError("down")

    cases = tmp_path / "cases.json"
    cases.write_text('[{"question": "q", "must_include": [["queue"]]}]')
    monkeypatch.setattr(run, "CASES_FILE", cases)
    monkeypatch.setattr(run, "BASELINE_FILE", tmp_path / "baseline.json")
    monkeypatch.setattr(llm, "ask_model", broken)
    assert run.main(["--save-baseline", "--pause", "0"]) == 2
    assert not (tmp_path / "baseline.json").exists()
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    assert run.main([]) == 2
