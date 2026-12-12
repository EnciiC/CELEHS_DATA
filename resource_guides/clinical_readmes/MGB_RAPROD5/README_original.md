# MGB rheumatoid arthritis EHR data (RAPROD5)

RAPROD5 contains diagnosis, medication, procedure, laboratory and NLP data for MGB patients with at least one RA diagnosis code, according to the source README.

**Current contact:** Enci Cai. Calendar aggregation scripts: Sara M Sweet.  
**O2 folder:** `/n/data1/hsph/biostat/celehs/lab/SHARE/SHARE2/MGB/RAPROD5`  
Paths below are relative to this folder.

## Which file should I use?

| I want to study… | Where to start | What I will find |
|---|---|---|
| Original EHR codes | `RAW/CODIFIED_VISIT_LEVEL/{DIAGNOSIS,LAB,MEDICATION,PROCEDURE}/` | 16 CSV batches per domain. Columns are `patient_num, concept_cd, days_from_firstRA, month_from_firstRA`. Labs also include `value, unit`. |
| Grouped codes over time | `PROCESSED/VISIT/CODIFIED_VISIT_LEVEL/` | The same four domain folders. Files contain `patient_num, days_from_firstRA, month_from_firstRA, feature_id, rollsup`. LAB also has `value, unit`. |
| Monthly codified counts relative to first RA | `PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/` | Four CSVs: DIAGNOSIS_MONTHLY, LAB_MONTHLY, MEDICATION_MONTHLY and PROCEDURE_MONTHLY. Exact columns: `patient_num, month_from_firstRA, feature_id, counts`. |
| Monthly NLP counts relative to first RA | `PROCESSED/MONTHLY/NLP_MONTH_LEVEL/NLP_MONTHLY.csv` | `patient_num, month_from_firstRA, cuis, counts`; 306,980,773 rows and 72,500 distinct patient IDs. Visit-level CUI records are under `PROCESSED/VISIT/NLP_VISIT_LEVEL/ROLLED/`. |
| Unrolled monthly NLP | `PROCESSED/MONTHLY/NLP_MONTH_LEVEL/UNROLLED/monthly_counts_output/` | 16 batches; 72,506 distinct patient IDs across batches. Columns: `patient_num, cuis, month_from_firstRA, count` (singular). |
| Lab values by relative month | `PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/MAIN_LABS/` | CCP, CRP, ESR, RF and STANDARDIZED_CRP CSVs. Columns: `patient_num, month_from_firstRA, feature_id, mean, median, min, max, count, LAB_NAME`. The CRP and STANDARDIZED_CRP files each have 355,212 rows and 43,945 patients. |
| Lab values by calendar month | `PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/lab_values/` | Separate CCP, CRP, ESR and RF CSVs. Each has `patient_num, month, year`, the marker column (e.g., `crp`) and `count`. Each row is one measured value, not a mean; `count` is how many times that value occurs for the patient in that month. Across these four files: 58,386 distinct patient IDs. |

### Measured lab values

Patients with measured results in the relative-month lab files: CRP 43,945, ESR 50,354, CCP 22,842 and RF 37,077. A patient can have more than one test.

PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/MAIN_LABS/ contains CCP.csv, CRP.csv, ESR.csv, RF.csv and STANDARDIZED_CRP.csv. Columns: patient_num, month_from_firstRA, feature_id, mean, median, min, max, count, LAB_NAME.

PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/lab_values/ contains monthly-ccp.csv, monthly-crp.csv, monthly-esr.csv and monthly-rf.csv. Columns: patient_num, month, year, marker value and count. Visit-level LAB files contain value and unit.

The calendar lab values come from Yunqing Han's lab-value extracts from September 2025, aggregated to calendar months by a script on Eris. Some recent results may be missing. Rows are grouped by patient, month, year and value: the marker column (for example `crp`) is the measured value itself, and `count` is how many times that same value occurs for the patient in that month, otherwise 1.

### Calendar-month code counts

A calendar month runs from the first to the last day of the named month and year. All patients share those boundaries.

PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/ contains diagnosis_monthly.RData, lab_monthly.RData, med_monthly.RData and proc_monthly.RData.

Sara M Sweet's January 16, 2026 script counts distinct dates per patient and code within each calendar month and input file, then appends the batches. Diagnosis uses Phecode and start_date. Labs, medications and procedures reconstruct dates from First_RA_DT plus days_from_firstRA after an inner join.

The calendar-month files use the same data pull as the visit files in PROCESSED/VISIT/CODIFIED_VISIT_LEVEL/ (Vidul's 2023 pull). Sara M Sweet checked this against the latest date in Shelly's rolled codified data.

The first-RA-date file the calendar scripts read (PROD5_1stRADate.csv) is on Eris, not O2. Sara M Sweet does not believe this level of data may be kept on O2. It has exactly one first RA date per patient, for 74,282 patients.

### Lab unit dictionaries

PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/MAIN_LABS/ contains CCP_unit_ranges.txt, CRP_unit_ranges.txt, ESR_unit_ranges.txt and RF_unit_ranges.txt. Columns: feature_type, feature_id, feature_desc, concept_ontology, concept_code, concept_desc, concept_code_new, rollsup, TestId, ReferenceRange, units, LAB_NAME.

### Dated CRP extracts

PROD5_RA_CRP_labs_2025_0729_yh.csv at the RAPROD5 root contains an unnamed column, Prod5_Patient_num, concept_cd, date, crp and units.

PROD5_RA_CRP_labs_2025_0729_yh_days.csv contains an unnamed column, concept_cd, units, patient_num, value, days_from_firstRA, month_from_firstRA, feature_type, feature_id, feature_desc, concept_ontology, concept_code, concept_desc, concept_code_new, rollsup, ReferenceRange, LAB_NAME, new.value and date.

The yh files were made by Yunqing Han (yh), who worked on the BWH side with Austin.

### Calendar-month NLP

PROCESSED/MONTHLY/NLP_MONTH_LEVEL/CALENDAR_LEVEL/ contains NLP_monthly.RData and RA_dict_ran_on_VARA_1089CUIs.txt. The reported update date is January 17, 2026.

For general RAPROD5 work, Sara M Sweet recommends this calendar-month NLP_monthly.RData, which lines up with the other calendar-month codified and lab-value files. `SCRIPTS/WORK/BRASS_RAPROD5_NLP_MONTHLY_data.csv` is for the BRASS project only.

## What dates and patients are in the calendar-month code files?

| Domain | Distinct patients | Rows | First observed month | Last observed month | Rows in 2026 |
|---|---:|---:|---|---|---:|
| Diagnosis | 75,717 | 31,079,941 | 1949-02 | 5006-05 | 0 |
| Lab codes | 70,035 | 69,053,265 | 1987-01 | 2023-08 | 0 |
| Medications | 68,251 | 14,391,849 | 1840-12 | 2026-07 | 1 |
| Procedures | 73,210 | 11,176,115 | 1976-03 | 2023-06 | 0 |

Medication records span December 1840 to July 2026, with one row in 2026. Diagnosis records start in February 1949 and include 16 future-dated rows, reaching May 5006. These extremes make a single cohort end date misleading.

All four saved objects have the columns `patient_num, feature_id, month, year, count`. Counts ranged from 1 to 31 in each file. Source: O2 calendar profile 61240588, tasks 1–4.

## How many patients have data?

Distinct patient IDs within each domain and processing stage, from the O2 profile. The same patient can appear in several domains.

| Domain | Raw visit files | Processed codified visit files | Relative-month codified CSV |
|---|---:|---:|---:|
| Diagnosis | 74,282 | 74,282 | 74,250 |
| Procedure | 73,473 | 73,210 | 73,210 |
| Medication | 68,991 | 68,251 | 68,251 |
| Lab | 70,128 | 70,035 | 70,035 |

The four relative-month codified CSVs together contain **74,277 distinct IDs** and **124,383,154 rows**. This is the union of those four files.

## How do I interpret the columns?

- `patient_num` is the RAPROD5 patient ID. `concept_cd` is the original code. `feature_id` identifies the feature after processing. In processed visit files, the README defines `rollsup=1` as a group code and `rollsup=0` as a raw code. Examples of group vocabularies include PheCode, RxNorm, LOINC and CCS.
- `days_from_firstRA` is the day offset from the first recorded RA diagnosis. `month_from_firstRA` uses 30-day intervals. Day zero and days 1–30 map to month 1; day 31 maps to month 2; days −30 through −1 map to month −1. The November profile found zero disagreements with this rule among 994,352,984 paired offsets in 176 files. This checks the arithmetic.
- `cuis` identifies the NLP concept. Monthly `counts` records the count for the patient, feature and relative month. The largest observed monthly lab count is 619.
- Visit-level lab `value` and `unit` are present in the headers.

## Supporting files and links

- **Demographics:** `METADATA/PROD5_Demographics.xlsx` and `METADATA/PROD5_Demographics_updatedRace.xlsx`. The source README lists patient ID, birth and death dates, sex, language and race for the original workbook.
- **Cohort phenotype:** `METADATA/KOMAP_RA_PROD5_n74282_2024_1217.csv` has 74,282 rows with `Prod5_Patient_num, prod5_dis_score_icd_nlp, prod5_label, prod5_komap_ra`. Only 200 rows have a nonmissing `prod5_label`.
- **Codebooks:** `METADATA/CODEBOOKS/CODIFIED_CODEBOOK/` contains four domain-specific text files. The source README describes the raw codes, group codes, descriptions and rollup flags. The NLP dictionary in `METADATA/CODEBOOKS/NLP_CODEBOOK/` has columns `CUI, STR, is_in_phy, is_in_sjc, is_in_tjc, is_in_ONCE`.
- **Linked dataset (BRASS):** BRASS is a separate MGB dataset at `/n/data1/hsph/biostat/celehs/lab/SHARE/SHARE2/MGB/BRASS`, linked to RAPROD5 by the RAPROD5 patient ID. The RAPROD5 folder includes `SCRIPTS/WORK/extract_BRASS_NLP.py` and `SCRIPTS/WORK/BRASS_RAPROD5_NLP_MONTHLY_data.csv`.
- **Processing scripts:** The inventory lists `SCRIPTS/WORK/monthly.py`, `SCRIPTS/WORK/nlp_monthly.py`, and the calendar-month scripts `aggregation.R` and `lab_value_aggregation.R`. Both R scripts are in `/n/data1/hsph/biostat/celehs/lab/SHARE/SHARE2/MGB/RAPROD5/PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/`. The shared lab-value excerpt counts code dates. Sara M Sweet describes the calendar lab-value files as the output of an Eris aggregation script that groups Yunqing Han's lab-value extracts by patient, month, year and value.

**Sources:** RAPROD5 source README, November 27 O2 inventory, supplied headers, screenshots, calendar aggregation excerpts, and Sara M Sweet's answers (December 2026).
