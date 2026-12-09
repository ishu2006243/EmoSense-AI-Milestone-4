# Stage 5 - Performance Benchmark Report

**Run date:** 2026-12-09
**Benchmark scope:** Existing FastAPI `/analyze` workflow with the local BERT checkpoint and isolated SQLite.

## Cold-start follow-up (2026-12-09)

The loader was inspected and a fresh 500-entry run was performed after the original measurements. No application inference, model, label, recommendation, or database code was changed.

### Loader findings

- `_ClassifierCache` retains one tokenizer/model tuple per resolved model path in the process and guards initialization with a lock. `test_transformer_loads_once_and_returns_multiple_sigmoid_predictions` verifies a single model/tokenizer load across repeated predictions.
- Inference already uses `model.eval()` and `torch.inference_mode()`. It is CPU-only on this machine; the existing checkpoint is loaded from disk with `local_files_only=True`.
- The existing measured 91.321360-second load interval wraps the first `transformers` import, tokenizer/model loading, label mapping, device transfer and setup. It is not only the safetensors read.
- Fresh one-process phase probes varied substantially: in a baseline probe, `transformers` import took 19.439 s, tokenizer load 0.154 s, model weight load 10.243 s, and device setup 0.011 s. In the low-memory probe those times were 25.862 s, 0.122 s, 3.688 s, and 0.017 s respectively. These probes are diagnostic and not directly comparable to the complete HTTP benchmark due to distinct fresh processes and variable host load.

### Candidate optimization checks

| Candidate | Measured evidence | Decision |
|---|---|---|
| Reuse classifier / avoid repeated loads | Existing process-level path cache and lock; existing unit test verifies only one model and tokenizer load across multiple predictions | Already implemented; no additional global cache introduced |
| `low_cpu_mem_usage=True` | Single probe reduced model-weight-load time from 10.243 s to 3.688 s, and sample logits were identical. RSS after one inference was 561.36 MB baseline versus 722.83 MB in the low-memory probe | Not adopted: this one-off showed a higher working set, and the complete 500-entry workload benefit and memory impact are not established |
| Increase PyTorch intra-op threads | 25 warmed forward passes each: current default 4 threads median 0.385 s; 8 threads median 0.293 s; 1 and 2 threads were slower | Not adopted: global thread-pool changes can affect concurrent request latency/oversubscription; no concurrent or full-HTTP test established a safe app-wide setting |

These are observed timings, not a proof of a universal bottleneck split. The first import and weight materialization contribute to cold load, while thread count and host scheduling materially affect warmed inference.

### Same-method repeat benchmark

The existing command `python scripts\performance_benchmark.py` was rerun in a fresh process with the same 500-entry synthetic dataset, isolated SQLite, sequential authenticated `/analyze` calls, and model-load timer. The previous run's model and timing results remain the baseline; no optimization was applied between runs.

| Metric | Earlier run | Repeat run |
|---|---:|---:|
| Model load / initialization | 91.321360 s | 57.557014 s |
| 500-entry processing after load | 73.653135 s | 141.224030 s |
| Combined model-load + 500-entry elapsed | 164.974495 s | 198.781044 s |
| Average processing per entry | 0.147054 s | 0.282022 s |
| Peak sampled RSS | 745.507813 MB | 690.062500 MB |
| Successful / failed | 500 / 0 | 500 / 0 |
| Strict 120-second target | Not met | Not met |

The repeat run's minimum / median / P95 / maximum request times were 0.161965 / 0.249081 / 0.412542 / 3.685529 seconds. It returned HTTP 200 for health, current-user, and history checks; the history endpoint returns a page of 50, while direct isolated-database verification found all 500 synthetic rows. The temporary database was removed.

The large difference between earlier and repeat warm timings means the earlier 73.653-second warm result is not representative of a guaranteed service rate. The fresh repeat establishes that the strict target was not met in the follow-up run. No safe optimization was adopted because the tested alternatives either had incomplete whole-workload evidence or a potential shared-resource trade-off. Meeting a cold-start 120-second target cannot currently be claimed.

## 1. Project and benchmark overview

The benchmark exercised actual FastAPI HTTP analysis requests, preprocessing, sentiment analysis, lexical detection, local transformer inference, recommendation generation, response serialization, and SQLite persistence. Synthetic entries were clearly prefixed `SYNTHETIC-BENCHMARK-`.

No real user records or production analysis records were inserted. A temporary SQLite database was created per run, and it was removed after verification.

## 2. Hardware and software environment

| Item | Measured environment |
|---|---|
| Operating system | Microsoft Windows 11, 64-bit |
| CPU | 11th Gen Intel Core i5-1135G7 |
| Logical processors | 8 |
| Accelerator | CUDA unavailable; inference used CPU |
| Python | 3.13.5 |
| PyTorch | 2.13.0+cpu |
| Transformers | 5.20.1 |
| FastAPI | 0.135.1 |
| SQLite | 3.49.1 |
| psutil | 7.2.2 |
| Model | `backend/models/selected_emotion_model`, BERT `BertForSequenceClassification` |
| Model file | `model.safetensors`, 438,038,600 bytes |

## 3. Benchmark methodology

1. Import the existing backend.
2. Override the database connection to an OS temporary SQLite database.
3. Initialize the existing SQLite schema.
4. Register a synthetic benchmark account.
5. Load the local checkpoint explicitly and time model loading separately.
6. Submit 500 synthetic entries sequentially through `POST /analyze`.
7. Record each HTTP total, success/failure status, and process RSS after the entry.
8. Retrieve `/analysis-history`, `/health`, and `/me`.
9. Verify the isolated SQLite row count and synthetic row count.
10. Delete the temporary database.

No model output, timing, database result, or API result was fabricated or mocked.

## 4. Synthetic dataset

The dataset contained exactly 500 distinct entries. Each entry used a synthetic prefix plus one of five contexts, ten emotional descriptions, five coping statements, and two next-step statements. The entry pattern provided realistic variation in length and emotion category.

## 5. Test execution commands

```powershell
cd backend
python scripts\performance_benchmark.py

python -m pytest .\tests -q

cd ..\frontend
npm test
npm run build

cd ..
git diff --check
git --no-pager status --short
```

Opt-in benchmark pytest run:

```powershell
$env:EMOSENSE_RUN_BENCHMARK="1"
python -m pytest .\tests\test_performance_benchmark.py -q
Remove-Item Env:EMOSENSE_RUN_BENCHMARK
```

## 6. Actual performance measurements

| Metric | Actual result |
|---|---:|
| Synthetic dataset size | 500 |
| Model loading time | **91.321360 s** |
| 500-entry warmed processing time | **73.653135 s** |
| Average warmed processing time per entry | **0.147054 s** |
| Minimum entry time | 0.095286 s |
| Maximum entry time | 3.488200 s |
| Median entry time | 0.127245 s |
| P95 entry time | 0.213362 s |
| Warm throughput | 6.788577 entries/s |
| Cold model-load + 500-entry end-to-end time | **164.974495 s** |
| Successful entries | **500** |
| Failed entries | **0** |
| Success percentage | **100%** |
| Peak sampled RSS | **745.507813 MB** |
| Starting RSS | 236.585938 MB |

## 7. Performance target comparison

| Interpretation | Result |
|---|---|
| 500 entries after explicit model loading | **Achieved**: 73.653135 s < 120 s |
| Strict cold end-to-end model loading plus 500 entries | **Not achieved**: 164.974495 s > 120 s |
| Percentage of entries successful | **100%** |

The target is therefore met for already-loaded/warm processing only. It is not met if strict cold startup is included.

## 8. Database and functional verification

- `/health`: HTTP 200.
- `/me`: HTTP 200.
- `/analysis-history`: HTTP 200.
- Isolated SQLite `analysis_results` rows: 500.
- Isolated synthetic-prefixed rows: 500.
- Temporary SQLite database removed after verification: yes.
- No database errors or failed analyses occurred.

The history endpoint returned its configured page of 50 rows, but direct SQLite verification confirmed all 500 synthetic rows.

## 9. Bottlenecks and optimization

The loader's initialization path includes lazy Transformers imports and loading the 438 MB BERT checkpoint. Model-load time varied from 57.557 to 91.321 seconds between fresh-process measurements. Warm 500-entry processing varied from 73.653 to 141.224 seconds, indicating material CPU scheduling or workload variability as well as startup cost.

No source, model, database schema, recommendation logic, or classification behavior was changed. Database timing was not separated into insert and retrieval components, and no safe optimization could be justified without profiling a larger workload.

## 10. Limitations

- One sequential TestClient process on CPU.
- SQLite only; production MySQL behavior was not benchmarked.
- No concurrent-user load test.
- RSS is a sampled Windows working-set measurement, not committed or peak heap memory.
- Model loading and warm inference were measured separately; cold inference was not retried as a lazy first-request run.
- Test HTTP overhead is included in per-entry timings.

## 11. Recommendations

1. Load the checkpoint during application startup or a controlled warm-up before accepting the benchmark workload.
2. Keep the model in a process-level cache, which is already implemented.
3. If startup remains in scope, profile checkpoint loading and consider a smaller deployment checkpoint or GPU acceleration.
4. If throughput remains in scope, use bounded batch inference for backend batch jobs while preserving existing API behavior.
5. Add database operation timing separately before tuning SQLite or MySQL.

## 12. Regression and build results

| Check | Actual result |
|---|---|
| Backend `python -m pytest .\tests -q` | **79 passed, 1 skipped** in 62.23 s |
| Frontend `npm test` | **17 passed** across 3 test files |
| Frontend `npm run build` | **Passed**; bundle warning only for a 664.79 kB main JavaScript chunk |

The opt-in benchmark test was skipped in ordinary pytest, as intended. The benchmark script remains available for an explicit 500-entry run.

## 13. Final benchmark status

**Latest warmed processing target: FAIL (141.224 seconds).**
**Strict cold-start target including model loading: FAIL (198.781 seconds).**
**Earlier warmed run: PASS (73.653 seconds), not consistently reproduced.**
**Reliability: PASS (500/500 successful; 0 failures).**
**Synthetic data cleanup: PASS (temporary database removed).**
