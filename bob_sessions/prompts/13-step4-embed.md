Agent mode. Step 4a: embedding model, embedder and rank fusion. Touch only the files named here (pipeline/get_model.py, api/embed.py, pipeline/fuse.py, their tests, requirements.txt, pytest.ini, .gitignore, .github/workflows/ci.yml, bob_sessions/tasks.json). Be brief: about 20 turns, no exploration.

This task is B13. Its prompt is already at bob_sessions/prompts/13-step4-embed.md. Add B13 to bob_sessions/tasks.json (receipt slug 13-step4-embed, plan step "Step 4 (embed)", prompt 13-step4-embed.md, mode "Agent") in its own commit. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>" (for example "feat: add pipeline/segment.py"); never the literal words "type: summary"; body ends with the trailer "Bob-Task: B13". No Co-authored-by line. No push. Stage named paths only.

Model facts (measured): Hugging Face repo onnx-community/granite-embedding-english-r2-ONNX at revision 2a49b9c076aa627b14bc528b36b67462808ccc23. Files and sha256:
- tokenizer.json, 2,128,614 bytes, feeb83348dcb033bc6b9d2e1f7906ca9eb2d122845000c9416d894d7c2927149
- onnx/model_quantized.onnx, 1,215,232 bytes, 0be6e9b09fb5f56dc4f58120b66d156218a6e26b8c5bc1362ec5676b61d8e5f3
- onnx/model_quantized.onnx_data, 157,506,560 bytes, 97edcb23cacd7c46a766463c721f761f9360da03206f0676284cff81d7476c7d
Download URL form: https://huggingface.co/onnx-community/granite-embedding-english-r2-ONNX/resolve/<revision>/<path>. Pooling: CLS (first token of the last hidden state), then L2 normalise. Max 512 tokens.

1. pipeline/get_model.py: get_model(out_dir: Path = Path("models/granite-embedding-english-r2-int8"), opener=None) downloads the three files (keeping the onnx/ subfolder), writes each to a .part file, checks size and sha256, renames only on a match, and skips files already present with the right hash. Add models/ to .gitignore. Tests in tests/test_get_model.py with a fake opener: a good file is kept; a wrong hash leaves no file; a present good file is not re-downloaded. Commit.

2. api/embed.py: class Embedder(model_dir: Path) using onnxruntime.InferenceSession(model_dir/"onnx/model_quantized.onnx") and tokenizers.Tokenizer.from_file(model_dir/"tokenizer.json") with truncation to 512 and padding per batch; feed only the inputs the session asks for (check session.get_inputs() names: input_ids, attention_mask, and token_type_ids only if present); encode(texts: list[str], batch_size: int = 16) -> numpy float32 array (n, dim), CLS pooled and L2 normalised. Add numpy and tokenizers (pinned versions) to requirements.txt. Tests in tests/test_embed.py marked @pytest.mark.model (they need the downloaded files and must fail, not skip, when files are missing): vectors have unit norm; "chest pain at night" is closer to "my chest hurts when I sleep" than to "the weather was sunny". Register the marker in pytest.ini; python-tests in CI runs pytest -m "not ingest and not model". Add a CI job model-tests in .github/workflows/ci.yml (ubuntu-24.04, Python 3.12, same checkout as python-tests): actions/cache for the models/ directory keyed on the model revision, pip install -r requirements.txt, python -m pipeline.get_model, then pytest -m model. Touch .github/workflows/ci.yml and pytest.ini for this item only. Commit.

3. pipeline/fuse.py: rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]] (score = sum of 1/(k + rank), rank starting at 1; ties broken by first appearance). Tests in tests/test_fuse.py with hand-computed scores. Commit.

Test rules: never call pytest.skip or importorskip; a model test with missing files fails with a message naming the file.

Before the last commit run .venv/bin/python -m pipeline.get_model and then .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
