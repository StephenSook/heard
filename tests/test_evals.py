"""Tests for the eval scorer and runner (evals/score.py, evals/run.py)."""

import json
from pathlib import Path

import pytest

from evals import run as R
from evals.score import (
    clip_range,
    clip_right,
    exact_interval,
    load_gold,
    mcnemar_exact,
    outcome,
    summarize,
)

URL = "https://example.org/c26.pdf"
MEET = {"C26": {"meeting_id": "C26", "condition": "Sickle Cell Disease", "date": "February 7, 2014", "transcript_pdf_url": URL}}
HEADER = "id\tlabeler\tverdict\trank\tpage\tline_start\tpage_end\tline_end\n"


def play(page, line, page_end=None, line_end=None, url=URL):
    return {
        "status": "play",
        "label": f"One person's experience. FDA patient meeting on Sickle Cell Disease, February 7, 2014, transcript page {page}, line {line}",
        "source_url": url,
        "clip": {"page_start": page, "line_start": line,
                 "page_end": page if page_end is None else page_end,
                 "line_end": line if line_end is None else line_end},
    }


def write_labels(tmp_path, lines):
    p = tmp_path / "labels.tsv"
    p.write_text(HEADER + "".join(line + "\n" for line in lines))
    return p


# --- gold -----------------------------------------------------------------

def test_load_gold_verdicts_and_union_spans(tmp_path):
    p = write_labels(tmp_path, [
        "C26-01\tclaude\tANSWERED\t1\t10\t3\t10\t9",
        "C26-01\tcodex\tANSWERED\t1\t40\t1\t41\t2",
        "C26-02\tclaude\tNONE\t\t\t\t\t",
        "C26-02\tcodex\tNONE\t\t\t\t\t",
        "C26-03\tclaude\tANSWERED\t1\t5\t1\t5\t4",
        "C26-03\tcodex\tNONE\t\t\t\t\t",
        "C26-04\tcodex\tANSWERED\t1\t5\t1\t5\t4",
    ])
    g = load_gold(p)
    assert g["C26-01"] == {"verdict": "ANSWER", "spans": [(10, 3, 10, 9), (40, 1, 41, 2)]}
    assert g["C26-02"] == {"verdict": "NONE", "spans": []}
    assert g["C26-03"]["verdict"] == "DISPUTED"
    assert g["C26-04"]["verdict"] == "DISPUTED"  # only one labeler


def test_committed_dev_labels_have_no_text_columns():
    root = Path(__file__).resolve().parent.parent
    header = (root / "evals/labels/dev.tsv").read_text().splitlines()[0]
    assert header == HEADER.strip()
    g = load_gold(root / "evals/labels/dev.tsv")
    assert len(g) >= 80
    assert set(v["verdict"] for v in g.values()) <= {"ANSWER", "NONE", "DISPUTED"}


# --- clip and outcome --------------------------------------------------------

SPANS = [(10, 8, 11, 4)]


@pytest.mark.parametrize("clip,want", [
    ((10, 8, 10, 8), True),     # one shared line at the span start
    ((10, 1, 10, 8), True),     # ends on the span's first line
    ((10, 1, 10, 7), False),    # ends one line before the span
    ((9, 20, 10, 2), False),    # previous page, still before the span
    ((9, 20, 10, 9), True),     # starts on the previous page, runs into the span
    ((11, 4, 11, 12), True),    # starts on the span's last line
    ((11, 5, 11, 12), False),   # starts one line after the span
    ((10, 12, 10, 15), True),   # inside the span
])
def test_clip_right(clip, want):
    assert clip_right(SPANS, clip) is want


def test_clip_range_rejects_missing_or_reversed():
    assert clip_range(play(10, 9, 10, 12)) == (10, 9, 10, 12)
    assert clip_range({"status": "play"}) is None
    assert clip_range(play(10, 9, 10, 2)) is None
    assert clip_range({"clip": {"page_start": "x", "line_start": 1, "page_end": 1, "line_end": 1}}) is None


def test_outcomes():
    ans = {"verdict": "ANSWER", "spans": SPANS}
    none = {"verdict": "NONE", "spans": []}
    assert outcome(ans, play(10, 9), URL) == "right_clip"
    assert outcome(ans, play(9, 1, 10, 8), URL) == "right_clip"
    assert outcome(ans, play(30, 1), URL) == "wrong_clip"
    assert outcome(ans, play(10, 9, url="https://other"), URL) == "wrong_clip"
    assert outcome(ans, {"status": "silent"}, URL) == "missed"
    assert outcome(none, {"status": "silent"}, URL) == "honest_silence"
    assert outcome(none, play(10, 9), URL) == "wrong_clip"
    assert outcome(none, {"status": "card", "card": {}}, URL) == "false_card"
    assert outcome(ans, {"status": "card", "card": {}}, URL) == "false_card"
    assert outcome(ans, {"status": "invalid"}, URL) == "error"
    assert outcome(ans, {"status": "play", "label": "no clip here", "source_url": URL}, URL) == "error"


# --- statistics ----------------------------------------------------------------

def test_exact_interval_known_values():
    lo, hi = exact_interval(8, 8)
    assert round(lo, 3) == 0.631 and hi == 1.0  # the "63% to 100%" public line
    lo, hi = exact_interval(0, 8)
    assert lo == 0.0 and round(hi, 3) == 0.369
    lo, hi = exact_interval(5, 10)
    assert round(lo, 3) == 0.187 and round(hi, 3) == 0.813
    assert exact_interval(0, 0) == (0.0, 1.0)


def test_mcnemar_exact():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(5, 0) == pytest.approx(0.0625)
    assert mcnemar_exact(0, 5) == pytest.approx(0.0625)
    assert mcnemar_exact(3, 3) == 1.0
    assert mcnemar_exact(10, 2) == pytest.approx(2 * (1 + 12 + 66) / 4096)


def test_summarize_counts_and_mcnemar():
    rows = [
        {"engine": "right_clip", "keyword": "wrong_clip"},
        {"engine": "honest_silence", "keyword": "honest_silence"},
        {"engine": "missed", "keyword": "right_clip"},
        {"engine": "right_clip", "keyword": "missed"},
    ]
    s = summarize(rows, ["engine", "keyword"])
    assert s["n"] == 4
    assert s["systems"]["engine"]["right"] == 3
    assert s["systems"]["keyword"]["right"] == 2
    assert s["mcnemar"] == {"vs": "keyword", "b": 2, "c": 1, "p": 1.0}


# --- runner ------------------------------------------------------------------

def chunk(cid, page, line, words, meeting="C26"):
    return {"id": cid, "meeting_id": meeting, "page_start": page, "line_start": line,
            "page_end": page, "line_end": line + 2, "words": words.split()}


CHUNKS = [
    chunk("a", 10, 9, "the emergency room doctors treated me like a drug seeker"),
    chunk("b", 30, 1, "my children help me with chores at home"),
    chunk("c", 5, 1, "drug seeker drug seeker drug seeker", meeting="C02"),
    chunk("d", 6, 1, "fatigue lasted for months", meeting="C02"),
    chunk("e", 7, 1, "breathing got harder at night", meeting="C02"),
    chunk("f", 8, 1, "sleep was broken every week", meeting="C02"),
]


def test_keyword_baseline_scoped_and_thresholded():
    kb = R.KeywordBaseline(CHUNKS, MEET)
    glob_scores = kb._bm25.get_scores(["drug", "seeker"])
    assert max(range(len(CHUNKS)), key=lambda i: glob_scores[i]) == 2  # chunk c (C02) wins overall
    score, c = kb.top("drug seeker", "C26")
    assert c["id"] == "a" and score > 0  # but it is out of scope for C26
    assert kb.answer("drug seeker", "C26", score)["status"] == "play"
    assert kb.answer("drug seeker", "C26", score + 1) == {"status": "silent"}
    assert kb.top("zzzz", "C26") == (0.0, None)


def test_score_split_excludes_and_scores(tmp_path):
    p = write_labels(tmp_path, [
        "C26-01\tclaude\tANSWERED\t1\t10\t8\t11\t4",
        "C26-01\tcodex\tANSWERED\t1\t10\t8\t11\t4",
        "C26-02\tclaude\tNONE\t\t\t\t\t",
        "C26-02\tcodex\tNONE\t\t\t\t\t",
        "C26-03\tclaude\tANSWERED\t1\t5\t1\t5\t4",
        "C26-03\tcodex\tNONE\t\t\t\t\t",
    ])
    questions = [
        {"id": "C26-01", "question": "q1", "meeting_id": "C26"},
        {"id": "C26-02", "question": "q2", "meeting_id": "C26"},
        {"id": "C26-03", "question": "q3", "meeting_id": "C26"},
        {"id": "C26-09", "question": "q9", "meeting_id": "C26"},
        {"id": "C14-01", "question": "q", "meeting_id": "C14"},
    ]
    seen = []

    def engine(q, m):
        seen.append((q, m))
        if q == "q1":
            return play(10, 9)
        raise RuntimeError("boom")

    rep = R.score_split(questions, load_gold(p), MEET, {"C26"}, {"engine": engine, "never": lambda q, m: {"status": "silent"}})
    assert rep["excluded"] == {"not_indexed": ["C14-01"], "unlabeled": ["C26-09"], "disputed": ["C26-03"]}
    assert seen == [("q1", "C26"), ("q2", "C26")]
    by = {r["id"]: r for r in rep["rows"]}
    assert by["C26-01"]["engine"] == "right_clip" and by["C26-01"]["never"] == "missed"
    assert by["C26-02"]["engine"] == "error" and by["C26-02"]["engine_status"] == "exception"
    assert by["C26-02"]["never"] == "honest_silence"
    assert by["C26-01"]["engine_clip"] == [10, 9, 10, 9]
    assert by["C26-01"]["engine_same_meeting"] is True
    assert by["C26-01"]["never_clip"] is None and by["C26-01"]["never_same_meeting"] is None
    assert by["C26-02"]["engine_clip"] is None
    assert "words" not in json.dumps(rep)


def test_tune_threshold_prefers_playing_when_it_helps(tmp_path):
    p = write_labels(tmp_path, [
        "C26-01\tclaude\tANSWERED\t1\t10\t8\t11\t4",
        "C26-01\tcodex\tANSWERED\t1\t10\t8\t11\t4",
        "C26-02\tclaude\tNONE\t\t\t\t\t",
        "C26-02\tcodex\tNONE\t\t\t\t\t",
    ])
    kb = R.KeywordBaseline(CHUNKS, MEET)
    items = [
        {"id": "C26-01", "question": "drug seeker emergency room doctors", "meeting_id": "C26"},
        {"id": "C26-02", "question": "chores", "meeting_id": "C26"},
    ]
    t = R.tune_threshold(kb, items, load_gold(p), MEET)
    s1, _ = kb.top(items[0]["question"], "C26")
    s2, _ = kb.top(items[1]["question"], "C26")
    assert s2 < t <= s1  # plays the strong match, stays silent on the weak one


def test_dev_run_refuses_the_test_split(tmp_path, monkeypatch):
    q = tmp_path / "q.tsv"
    q.write_text("id\tcondition\tquestion\n")
    monkeypatch.setattr(R, "TEST_SHA256", R.sha256(q))
    assert R.main(["--questions", str(q), "--labels", str(q), "--out", str(tmp_path / "o.json")]) == 2


def test_final_refuses_wrong_file_and_second_run(tmp_path, monkeypatch):
    q = tmp_path / "q.tsv"
    q.write_text("id\tcondition\tquestion\n")
    assert R.main(["--final", "--questions", str(q), "--labels", str(q), "--out", str(tmp_path / "f.json")]) == 2
    monkeypatch.setattr(R, "TEST_SHA256", R.sha256(q))
    done = tmp_path / "f.json"
    done.write_text("{}")
    assert R.main(["--final", "--questions", str(q), "--labels", str(q), "--out", str(done)]) == 2
    assert done.read_text() == "{}"


# --- final run happens once --------------------------------------------

def test_final_refuses_when_a_final_report_or_published_test_exists(tmp_path, monkeypatch, capsys):
    q = tmp_path / "q.tsv"
    q.write_text("id\tcondition\tquestion\n")
    monkeypatch.setattr(R, "TEST_SHA256", R.sha256(q))
    monkeypatch.setattr(R, "TEST_LABELS_SHA256", R.sha256(q))
    monkeypatch.setattr(R, "ROOT", tmp_path)
    for done in (tmp_path / "evals/results/final.json", tmp_path / "data/evidence/test.json"):
        done.parent.mkdir(parents=True, exist_ok=True)
        done.write_text("{}")
        assert R.main(["--final", "--questions", str(q), "--labels", str(q)]) == 2
        assert "happens once" in capsys.readouterr().err
        assert done.read_text() == "{}"
        done.unlink()


def test_final_needs_the_committed_test_labels_hash(tmp_path, monkeypatch, capsys):
    q = tmp_path / "q.tsv"
    q.write_text("id\tcondition\tquestion\n")
    labels = tmp_path / "l.tsv"
    labels.write_text("id\tlabeler\tverdict\n")
    monkeypatch.setattr(R, "TEST_SHA256", R.sha256(q))
    monkeypatch.setattr(R, "ROOT", tmp_path)
    monkeypatch.setattr(R, "TEST_LABELS_SHA256", None)
    assert R.main(["--final", "--questions", str(q), "--labels", str(labels)]) == 2
    assert "TEST_LABELS_SHA256" in capsys.readouterr().err
    monkeypatch.setattr(R, "TEST_LABELS_SHA256", "0" * 64)
    assert R.main(["--final", "--questions", str(q), "--labels", str(labels)]) == 2
    assert "TEST_LABELS_SHA256" in capsys.readouterr().err
    assert not (tmp_path / "evals/results/final.json").exists()


# --- verify ---------------------------------------------------------------

QHEADER = "id\tcondition\tquestion\n"


def _verified_report(tmp_path):
    from evals.run import sha256
    p = write_labels(tmp_path, [
        "C26-01\tclaude\tANSWERED\t1\t10\t8\t11\t4",
        "C26-01\tcodex\tANSWERED\t1\t10\t8\t11\t4",
        "C26-02\tclaude\tNONE\t\t\t\t\t",
        "C26-02\tcodex\tNONE\t\t\t\t\t",
        "C26-03\tclaude\tANSWERED\t1\t5\t1\t5\t4",
        "C26-03\tcodex\tNONE\t\t\t\t\t",
        "C26-04\tclaude\tANSWERED\t1\t20\t1\t20\t9",
        "C26-04\tcodex\tANSWERED\t1\t20\t2\t20\t9",
    ])
    qp = tmp_path / "questions.tsv"
    ids = ["C26-01", "C26-02", "C26-03", "C26-04", "C26-09", "C14-01"]
    qp.write_text(QHEADER + "".join(f"{i}\tx\tq {i}\n" for i in ids))
    questions = [{"id": i, "question": i, "meeting_id": i.split("-")[0]} for i in ids]
    answers = {"C26-01": play(10, 9), "C26-02": play(30, 1), "C26-04": play(20, 3, url="https://example.org/other.pdf")}
    rep = R.score_split(questions, load_gold(p), MEET, {"C26"},
                        {"engine": lambda q, m: answers[q], "never": lambda q, m: {"status": "silent"}})
    rep["config"] = {
        "split": "dev", "questions_sha256": sha256(qp), "labels_sha256": sha256(p),
        "index_chunks_sha256": "0" * 64, "keyword_threshold": None, "keyword_never_plays": True,
        "systems": ["engine", "never"], "indexed_meetings": ["C26"], "scorer_sha256": sha256(R.ROOT / "evals/score.py"),
    }
    gp = tmp_path / "gates.json"
    gp.write_text(json.dumps({"C26": _gate("C26", True), "C14": _gate("C14", False)}))
    return json.loads(json.dumps(rep)), p, qp, gp


def _gate(mid, passed):
    """One data/gates.json entry with every field the real gate report has."""
    return {
        "meeting_id": mid, "text_differences": 0, "row_agreement": 1.0, "duplicates_docling": 0,
        "duplicates_pdftotext": 0, "coverage": 0.97 if passed else 0.4,
        "long_turn_starts": {"found": 10, "total": 10, "share": 1.0}, "backward_jumps": 0,
        "records": 20, "dropped_low_match": 1, "dropped_no_start": 0, "dropped_bad_bounds": 0,
        "speakers": {"moderator": 1, "participant": 3}, "passed": passed,
    }


def test_verify_matches_a_real_report(tmp_path):
    from evals.verify import verify
    rep, p, qp, gp = _verified_report(tmp_path)
    assert {r["id"]: r["engine"] for r in rep["rows"]} == {"C26-01": "right_clip", "C26-02": "wrong_clip", "C26-04": "wrong_clip"}
    res = verify(rep, p, qp, gp)
    assert res["ok"], res["errors"]


def _plant(rep, plant):
    rows = rep["rows"]
    if plant == "outcome":
        rows[0]["engine"] = "wrong_clip"
    elif plant == "clip":
        rows[0]["engine_clip"] = [40, 1, 40, 2]
    elif plant == "meeting":
        rows[0]["engine_same_meeting"] = False
    elif plant == "summary":
        rep["summary"]["systems"]["engine"]["right"] += 1
    elif plant == "duplicate_row":
        rows[1] = dict(rows[0])
    elif plant == "drop_exclusion":
        rep["excluded"]["disputed"] = []
    elif plant == "move_to_excluded":
        rep["excluded"]["unlabeled"].append(rows.pop(1)["id"])
    elif plant == "extra_field":
        rows[0]["note"] = "a passage of transcript text"
    elif plant == "text_in_clip":
        rows[0]["engine_clip"] = ["page ten", 9, 10, 9]
    elif plant == "split_field":
        rep["config"]["split"] = "preview"
    elif plant == "scorer_hash":
        rep["config"]["scorer_sha256"] = "1" * 64
    elif plant == "drop_meeting":  # a full attack: prune a meeting and recompute everything else
        from evals.score import summarize
        rep["excluded"]["not_indexed"] += [r["id"] for r in rows if r["meeting_id"] == "C26"]
        rep["excluded"]["disputed"] = []
        rep["excluded"]["unlabeled"] = [i for i in rep["excluded"]["unlabeled"] if not i.startswith("C26")]
        rep["excluded"]["not_indexed"] += ["C26-03", "C26-09"]
        rep["rows"] = []
        rep["config"]["indexed_meetings"] = []
        rep["summary"] = json.loads(json.dumps(summarize([], rep["config"]["systems"])))


PLANTS = ["outcome", "clip", "meeting", "summary", "duplicate_row", "drop_exclusion",
          "move_to_excluded", "extra_field", "text_in_clip", "split_field", "scorer_hash", "drop_meeting"]


@pytest.mark.parametrize("plant", PLANTS)
def test_verify_catches_a_planted_change(tmp_path, plant):
    from evals.verify import verify
    rep, p, qp, gp = _verified_report(tmp_path)
    _plant(rep, plant)
    assert not verify(rep, p, qp, gp)["ok"]


def test_verify_refuses_text_in_the_label_or_question_files(tmp_path):
    from evals.run import sha256
    from evals.verify import verify
    rep, p, qp, gp = _verified_report(tmp_path)
    p.write_text(p.read_text().replace("\t1\t10\t8\t11\t4\n", "\t1\t10\t8\t11\t4 some words\n", 1))
    rep["config"]["labels_sha256"] = sha256(p)
    assert not verify(rep, p, qp, gp)["ok"]
    rep, p, qp, gp = _verified_report(tmp_path)
    qp.write_text(qp.read_text().replace(QHEADER, "id\tcondition\tquestion\textra\n"))
    rep["config"]["questions_sha256"] = sha256(qp)
    assert not verify(rep, p, qp, gp)["ok"]
    rep, p, qp, gp = _verified_report(tmp_path)
    gp.write_text(json.dumps({"C26": {"meeting_id": "C26", "passed": True, "note": "some words"}}))
    assert not verify(rep, p, qp, gp)["ok"]


@pytest.mark.parametrize("change", ["extra_top", "extra_nested", "speaker_name", "passed_text", "count_text"])
def test_verify_refuses_free_text_anywhere_in_the_gate_report(tmp_path, change):
    from evals.verify import verify
    rep, p, qp, gp = _verified_report(tmp_path)
    gates = json.loads(gp.read_text())
    g = gates["C26"]
    if change == "extra_top":
        g["note"] = "some words"
    elif change == "extra_nested":
        g["long_turn_starts"]["note"] = "some words"
    elif change == "speaker_name":
        g["speakers"]["a person's name"] = 1
    elif change == "passed_text":
        g["passed"] = "yes, some words"
    elif change == "count_text":
        g["records"] = "twenty"
    gp.write_text(json.dumps(gates))
    assert not verify(rep, p, qp, gp)["ok"]


def test_verify_refuses_duplicate_json_keys(tmp_path, capsys):
    from evals.verify import main, verify
    rep, p, qp, gp = _verified_report(tmp_path)
    # a second "passed" key would hide text from a json.loads that keeps the last value
    text = gp.read_text()
    gp.write_text(text.replace('"passed": true', '"passed": "some words", "passed": true', 1))
    assert not verify(rep, p, qp, gp)["ok"]
    rep, p, qp, gp = _verified_report(tmp_path)
    good = tmp_path / "dev.json"
    good.write_text(json.dumps(rep).replace('"split": "dev"', '"split": "some words", "split": "dev"', 1))
    assert main([str(good), str(p), str(qp), str(gp)]) == 1
    assert "MISMATCH" in capsys.readouterr().out


def test_verify_main_exit_codes_and_manifest(tmp_path, capsys):
    from evals.verify import main, sha256
    rep, p, qp, gp = _verified_report(tmp_path)
    good = tmp_path / "dev.json"
    good.write_text(json.dumps(rep))
    assert main([str(good), str(p), str(qp), str(gp)]) == 0
    assert capsys.readouterr().out.strip().endswith("MATCH")
    other = tmp_path / "other.tsv"
    other.write_text(p.read_text() + "C26-09\tclaude\tNONE\t\t\t\t\t\n")
    assert main([str(good), str(other), str(qp), str(gp)]) == 1
    (tmp_path / "manifest.json").write_text(json.dumps({"splits": {"dev": {
        "report": {"sha256": "0" * 64}, "labels": {"sha256": sha256(p)}, "questions": {"sha256": sha256(qp)},
        "gates": {"sha256": sha256(gp)}}}}))
    assert main([str(good), str(p), str(qp), str(gp)]) == 1


# --- publish --------------------------------------------------------------

def test_publish_writes_a_hashed_bundle_and_refuses_bad_input(tmp_path, monkeypatch):
    from evals import publish as P
    from evals.verify import sha256
    rep, p, qp, gp = _verified_report(tmp_path)
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(json.dumps({"id": "a", "meeting_id": "C26"}) + "\n")
    rep["config"]["index_chunks_sha256"] = sha256(chunks)
    rp = tmp_path / "report.json"
    rp.write_text(json.dumps(rep))
    out = tmp_path / "evidence"
    kw = {"gates_path": gp, "chunks_path": chunks}
    monkeypatch.setattr(P, "committed_gates", lambda: json.loads(gp.read_text()))
    with pytest.raises(ValueError):  # not the frozen dev questions file
        P.publish(rp, p, qp, "dev", out, **kw)
    monkeypatch.setitem(P.FROZEN, "dev", sha256(qp))
    with pytest.raises(ValueError):  # a different index
        P.publish(rp, p, qp, "dev", out, gates_path=gp, chunks_path=qp)
    man = P.publish(rp, p, qp, "dev", out, **kw)
    # JSON is written back canonically from what was checked, never copied byte for byte
    assert (out / "dev.json").read_text() == json.dumps(rep, indent=2, sort_keys=True) + "\n"
    assert json.loads((out / "dev-gates.json").read_text()) == json.loads(gp.read_text())
    assert man["splits"]["dev"]["gates"]["sha256"] == sha256(out / "dev-gates.json")
    assert man["splits"]["dev"]["report"]["sha256"] == sha256(out / "dev.json")
    assert man["splits"]["dev"]["questions"]["sha256"] == sha256(out / "dev-questions.tsv")
    assert (out / "score.py").read_bytes() == (R.ROOT / "evals/score.py").read_bytes()
    assert man["verify_sha256"] == sha256(R.ROOT / "evals/verify.py")
    monkeypatch.setitem(P.FROZEN, "test", sha256(qp))
    with pytest.raises(ValueError):  # a test report must be evals/results/final.json
        P.publish(rp, p, qp, "test", out, **kw)
    final = R.ROOT / "evals/results/final.json"
    with pytest.raises(ValueError, match="TEST_LABELS_SHA256"):  # no committed test labels hash yet
        P.publish(final, p, qp, "test", out, **kw)
    monkeypatch.setattr(R, "TEST_LABELS_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="TEST_LABELS_SHA256"):  # labels that are not the committed ones
        P.publish(final, p, qp, "test", out, **kw)
    with pytest.raises(ValueError):
        P.publish(rp, p, qp, "preview", out, **kw)
    (out / "score.py").write_text("# another scorer\n")
    with pytest.raises(ValueError):
        P.publish(rp, p, qp, "dev", out, **kw)


def test_publish_refuses_a_gate_report_that_is_not_the_committed_one(tmp_path, monkeypatch):
    from evals import publish as P
    from evals.verify import sha256
    rep, p, qp, gp = _verified_report(tmp_path)
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(json.dumps({"id": "a", "meeting_id": "C26"}) + "\n")
    rep["config"]["index_chunks_sha256"] = sha256(chunks)
    rp = tmp_path / "report.json"
    rp.write_text(json.dumps(rep))
    monkeypatch.setitem(P.FROZEN, "dev", sha256(qp))
    committed = json.loads(gp.read_text())
    committed["C14"]["passed"] = True  # HEAD says C14 passed; the local copy says it failed
    monkeypatch.setattr(P, "committed_gates", lambda: committed)
    with pytest.raises(ValueError, match="committed"):
        P.publish(rp, p, qp, "dev", tmp_path / "evidence", gates_path=gp, chunks_path=chunks)
    assert not (tmp_path / "evidence").exists()


def test_committed_gates_reads_head():
    from evals import publish as P
    assert P.committed_gates() == json.loads((R.ROOT / "data/gates.json").read_text())


def test_dev_run_cannot_write_final_json(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "ROOT", tmp_path)
    q = tmp_path / "q.tsv"
    q.write_text("id\tcondition\tquestion\n")
    assert R.main(["--questions", str(q), "--labels", str(q), "--out", str(tmp_path / "evals/results/final.json")]) == 2
    assert not (tmp_path / "evals/results/final.json").exists()


# ---------------------------------------------------------------------------
# Addendum: the sealed test questions for the four meetings indexed on 2026-12-09
# ---------------------------------------------------------------------------

def test_addendum_keeps_only_the_four_new_meetings():
    qs = [{"id": "C03-02", "meeting_id": "C03"}, {"id": "C26-01", "meeting_id": "C26"},
          {"id": "C15-01", "meeting_id": "C15"}, {"id": "C22-08", "meeting_id": "C22"},
          {"id": "C07-02", "meeting_id": "C07"}]
    assert [q["id"] for q in R.addendum_questions(qs)] == ["C03-02", "C15-01", "C22-08", "C07-02"]
    assert R.ADDENDUM_MEETINGS == ("C03", "C07", "C15", "C22")


def test_addendum_refuses_a_file_that_is_not_the_frozen_test_split(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "ROOT", tmp_path)
    q = tmp_path / "q.tsv"
    q.write_text("id\tcondition\tquestion\n")
    assert R.main(["--addendum", "--questions", str(q), "--labels", str(q)]) == 2


def test_addendum_refuses_out_and_final(tmp_path):
    q = tmp_path / "q.tsv"
    q.write_text("x")
    assert R.main(["--addendum", "--final", "--questions", str(q), "--labels", str(q)]) == 2
    assert R.main(["--addendum", "--questions", str(q), "--labels", str(q), "--out", str(tmp_path / "o.json")]) == 2


def test_addendum_runs_once(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "ROOT", tmp_path)
    monkeypatch.setattr(R, "sha256", lambda p: R.TEST_SHA256 if "questions" in str(p) else R.TEST_LABELS_SHA256)
    (tmp_path / "evals/results").mkdir(parents=True)
    (tmp_path / "evals/results" / R.ADDENDUM_OUT).write_text("{}")
    q = tmp_path / "questions.tsv"
    q.write_text("x")
    lab = tmp_path / "labels.tsv"
    lab.write_text("x")
    assert R.main(["--addendum", "--questions", str(q), "--labels", str(lab)]) == 2
    assert not (tmp_path / "evals/results/final.json").exists()


def test_addendum_uses_the_final_runs_keyword_threshold(tmp_path):
    final = {"config": {"keyword_threshold": 3.5}}
    assert R.final_keyword_threshold(final) == 3.5
    assert R.final_keyword_threshold({"config": {"keyword_threshold": None}}) == float("inf")
