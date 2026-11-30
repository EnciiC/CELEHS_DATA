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
| Lab values by calendar month | `PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/lab_values/` | Separate CCP, CRP, ESR and RF CSVs. Each has `patient_num, month, year`, the marker column (e.g., `crp`) and `count`. Across these four files: 58,386 distinct patient IDs. The meaning of the marker summary and the unit convention need curator confirmation. |

### Measured lab values

PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/MAIN_LABS/ contains CCP.csv, CRP.csv, ESR.csv, RF.csv and STANDARDIZED_CRP.csv. Columns: patient_num, month_from_firstRA, feature_id, mean, median, min, max, count, LAB_NAME.

PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/lab_values/ contains monthly-ccp.csv, monthly-crp.csv, monthly-esr.csv and monthly-rf.csv. Columns: patient_num, month, year, marker value and count. Confirm the calendar summary statistic and units with Sara. Visit-level LAB files contain value and unit.

### Calendar-month code counts

PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/ contains diagnosis_monthly.RData, lab_monthly.RData, med_monthly.RData and proc_monthly.RData.

Sara M Sweet's January 16, 2026 script counts distinct dates per patient and code within each calendar month and input file, then appends the batches. Diagnosis uses Phecode and start_date. Labs, medications and procedures reconstruct dates from First_RA_DT plus days_from_firstRA after an inner join.

### Lab unit dictionaries

PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL/MAIN_LABS/ contains CCP_unit_ranges.txt, CRP_unit_ranges.txt, ESR_unit_ranges.txt and RF_unit_ranges.txt. Columns: feature_type, feature_id, feature_desc, concept_ontology, concept_code, concept_desc, concept_code_new, rollsup, TestId, ReferenceRange, units, LAB_NAME.

### Dated CRP extracts

PROD5_RA_CRP_labs_2025_0729_yh.csv at the RAPROD5 root contains an unnamed column, Prod5_Patient_num, concept_cd, date, crp and units.

PROD5_RA_CRP_labs_2025_0729_yh_days.csv contains an unnamed column, concept_cd, units, patient_num, value, days_from_firstRA, month_from_firstRA, feature_type, feature_id, feature_desc, concept_ontology, concept_code, concept_desc, concept_code_new, rollsup, ReferenceRange, LAB_NAME, new.value and date. Confirm the conversion for new.value with Sara.

### Calendar-month NLP

PROCESSED/MONTHLY/NLP_MONTH_LEVEL/CALENDAR_LEVEL/ contains NLP_monthly.RData and RA_dict_ran_on_VARA_1089CUIs.txt. The reported update date is January 17, 2026. The counting rule and dictionary scope need confirmation.

File updates in 2026 describe processing dates. Patient observation ranges will be checked by file.

## How many patients have data?

Distinct patient IDs within each domain and processing stage, from the O2 profile. The same patient can appear in several domains.

| Domain | Raw visit files | Processed codified visit files | Relative-month codified CSV |
|---|---:|---:|---:|
| Diagnosis | 74,282 | 74,282 | 74,250 |
| Procedure | 73,473 | 73,210 | 73,210 |
| Medication | 68,991 | 68,251 | 68,251 |
| Lab | 70,128 | 70,035 | 70,035 |

The four relative-month codified CSVs together contain **74,277 distinct IDs** and **124,383,154 rows**. This is the union of those four files. A count for the full eligible cohort should come from its confirmed roster.

## How do I interpret the columns?

- `patient_num` is the RAPROD5 patient ID. `concept_cd` is the original code. `feature_id` identifies the feature after processing. In processed visit files, the README defines `rollsup=1` as a group code and `rollsup=0` as a raw code. Examples of group vocabularies include PheCode, RxNorm, LOINC and CCS.
- `days_from_firstRA` is the day offset from the first recorded RA diagnosis. `month_from_firstRA` uses 30-day intervals. Day zero and days 1–30 map to month 1; day 31 maps to month 2; days −30 through −1 map to month −1. The November profile found zero disagreements with this rule among 994,352,984 paired offsets in 176 files. This checks the arithmetic. Some offsets still need date-quality review, including diagnosis month 36,667.
- `cuis` identifies the NLP concept. Monthly `counts` records the count for the patient, feature and relative month. The documented tables do not establish a common distinct-day or distinct-visit interpretation across domains. For example, the largest observed monthly lab count is 619.
- Visit-level lab `value` and `unit` are present in the headers. The scan did not determine unit conversions or how nonnumeric results were handled.

## Supporting files and links

- **Demographics:** `METADATA/PROD5_Demographics.xlsx` and `METADATA/PROD5_Demographics_updatedRace.xlsx`. The source README lists patient ID, birth and death dates, sex, language and race for the original workbook. Workbook contents and the preferred version remain to be checked.
- **Cohort phenotype:** `METADATA/KOMAP_RA_PROD5_n74282_2024_1217.csv` has 74,282 rows with `Prod5_Patient_num, prod5_dis_score_icd_nlp, prod5_label, prod5_komap_ra`. Only 200 rows have a nonmissing `prod5_label`. The number of KOMAP-positive patients and meaning of the label require the field definitions.
- **Codebooks:** `METADATA/CODEBOOKS/CODIFIED_CODEBOOK/` contains four domain-specific text files. The source README describes the raw codes, group codes, descriptions and rollup flags. The NLP dictionary in `METADATA/CODEBOOKS/NLP_CODEBOOK/` has columns `CUI, STR, is_in_phy, is_in_sjc, is_in_tjc, is_in_ONCE`.
- **First RA date:** The README describes `METADATA/RAPROD5_1stRADate.csv` with `PATIENT_NUM, First_RA_DT, CONCEPT_CD`. This filename was absent from the returned inventory. Confirm the current location before using it for a join.
- **BRASS:** The README identifies a link by RAPROD5 patient ID to `/n/data1/hsph/biostat/celehs/lab/SHARE/SHARE2/MGB/BRASS`. The inventory lists `SCRIPTS/WORK/extract_BRASS_NLP.py` and `SCRIPTS/WORK/BRASS_RAPROD5_NLP_MONTHLY_data.csv`. Ask the maintainer for the intended join file and key before reproducing the linkage.
- **Processing scripts:** The inventory lists `SCRIPTS/WORK/monthly.py`, `SCRIPTS/WORK/nlp_monthly.py`, and the calendar-month scripts `aggregation.R` and `lab_value_aggregation.R`. The supplied lab-value excerpt repeats the code-count workflow. Sara can confirm the script used to generate measured values.

**Sources:** RAPROD5 source README, November 27 O2 inventory, supplied headers, screenshots and calendar aggregation excerpts.
