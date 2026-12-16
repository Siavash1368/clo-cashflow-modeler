# Tests

| Folder | Purpose | Marker |
|---|---|---|
| `unit/` | Single components; infrastructure checks today | `infrastructure`, `financial` |
| `integration/` | Several components together (engine) | `integration` |
| `regression/` | Comparison with stored, *sourced* baselines (trustee reports) | `regression` |
| `fixtures/` | Small test inputs. Synthetic data must be labelled synthetic. | — |

## Infrastructure verification vs. model validation

* **Infrastructure tests** (passing today) prove the repository works: the package
  imports, configs parse safely, objects enforce structural invariants, and every
  unimplemented financial method raises `FinancialLogicNotImplementedError`.
  They say **nothing** about financial correctness.
* **Model validation** tests (`financial`, `integration`, `regression`) compare
  computed cash flows with independently derived expectations or trustee data.
  They are currently **skipped** with an explicit reason; none passes vacuously.

Run:

```powershell
python -m pytest                       # everything, skipped reasons shown (-ra)
python -m pytest -m infrastructure     # plumbing only
python -m pytest --cov=clo_modeler --cov-report=term-missing
```
