# Live-demo files for Admin → Data import  (SYNTHETIC / fictional)

Open the app → log in as **admin@placelytics.demo / Admin@123** → sidebar **Data import**.
For each file: pick the *Dataset type*, click **Choose CSV and validate**, read the result (rows / valid / errors / sample), then click **Confirm import**.
Imports are **all-or-nothing** and a preview is valid for 15 minutes.

## Import in THIS order (later files refer to earlier ones)
| # | Dataset type | File | What it adds | What to show afterwards |
|---|---|---|---|---|
| 1 | Students | `1_students_demo.csv` | 8 new current-batch students (`DEMO2027...`) | TPO → Students → search `DEMO` (readiness shows "—" until they have assessments). Admin dashboard student count +8 |
| 2 | Skills | `2_skills_demo.csv` | 3 new catalogue skills (Kubernetes, Tableau, REST API Design) | Student → Skills → Add skill → new options |
| 3 | Companies | `3_companies_demo.csv` | 3 new companies with required/preferred skills and a readiness minimum | TPO → Companies → open *Orion Cloud Labs* → ranked matches |
| 4 | Assessments | `4_assessments_demo.csv` | 60 assessment rows for 6 demo students (strong → weak) | The import **refreshes readiness snapshots** automatically: TPO → Students → sort by readiness; open `DEMO2027CSE001` for score, SHAP and gaps |
| 5 | Historical outcomes | `5_outcomes_demo.csv` | 2 placements (stored for reporting; not used to retrain the model) | TPO → Students → filter "Placed" |

## Files that are SUPPOSED to fail (show the validation)
| Dataset type | File | Expected result |
|---|---|---|
| Students | `bad_students_with_errors.csv` | 5 row-level errors: CGPA > 10, duplicate id in file, batch not a number, name missing, id already in database. **Confirm button stays disabled; nothing is imported** |
| Assessments | `bad_assessments_with_errors.csv` | 4 errors: unknown student, score above max, invalid category, bad date format |
| Companies | `bad_companies_missing_column.csv` | "missing required column(s): minimum_cgpa" |

Extra moves: upload `1_students_demo.csv` a second time → every row fails with "already exists in the database" (duplicate protection). Upload `4_assessments_demo.csv` *before* step 1 → "references unknown student".

## Notes
* Imported students have **no login** (a password is not part of the CSV). To demo a student login, create one through Swagger `POST /api/students` (with `email` + `password`) or use `student001@placelytics.demo`.
* Students `DEMO2027MEC007` and `DEMO2027ITD008` have no assessments on purpose (empty readiness, "no data" states).
* The synthetic dataset files in `data/synthetic/` use the same column names (`placements.csv` = Historical outcomes), but importing them into an already seeded database fails as duplicates, by design.
* Return to a clean demo state any time: `python -m scripts.seed_db --reset`.
