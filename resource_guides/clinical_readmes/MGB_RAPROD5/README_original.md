# MGB rheumatoid arthritis EHR data (RAPROD5)

RAPROD5 contains diagnosis, medication, procedure, laboratory and NLP data for MGB patients with at least one RA diagnosis code, according to the source README. The README identifies Brigham and Women’s Hospital as the source and gives August 29, 2023 as the data cutoff.

**Current contact:** Enci Cai (Past Vidul). Original README by Vidul Panickan.  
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

Calendar-month R archives are also listed under `CODIFIED_MONTH_LEVEL/CALENDAR_MONTH/` (diagnosis, lab, medication and procedure) and `NLP_MONTH_LEVEL/CALENDAR_LEVEL/` (NLP), both under `PROCESSED/MONTHLY/`. Their schemas were not inspected in this run.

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
- **Processing scripts:** The inventory lists `SCRIPTS/WORK/monthly.py`, `SCRIPTS/WORK/nlp_monthly.py`, and the calendar-month scripts `aggregation.R` and `lab_value_aggregation.R`. Their contents were outside this scan.

**Sources:** Vidul Panickan’s RAPROD5 readme.txt and O2 profiling run `run_20261127_222605_JDLdcI` (November 27, 2026). The profile read 222 of 311 inventoried files. Other entries include scripts, two Excel workbooks, five R archives, codebooks and root-level CSVs. Folder counts refer to profiled tables only.


---

# Original README by Vidul Panickan

# Dataset 
Name: RAPROD5
Maintainer: Vidul Panickan
Contact: vidul@hms.harvard.edu



## Data Overview

Directory Structure:

RAPROD5
├── METADATA
│   ├── i2b2metadata_20230829_RAProd5.csv
│   ├── PROD5_Demographics.xlsx
│   ├── RAPROD5_1stRADate.csv
│   ├── DATA_SUMMARY
│   └── CODEBOOKS
│       ├── CODIFIED_CODEBOOK
│       └── NLP_CODEBOOK
|
├── PROCESSED
│   ├── VISIT
│   │   ├── CODIFIED_VISIT_LEVEL
│   │   │   ├── DIAGNOSIS
│   │   │   ├── LAB
│   │   │   └── MEDICATION
│   │   └── NLP_VISIT_LEVEL
│   │       └── ROLLED
│   └── MONTHLY
│       ├── CODIFIED_MONTH_LEVEL
│       └── NLP_MONTH_LEVEL
|
├── RAW
│   ├── CODIFIED_VISIT_LEVEL
│      ├── DIAGNOSIS
│      ├── LAB
│      ├── MEDICATION
│      └── PROCEDURE
|   
├── SCRIPTS
└── README.txt





# Data Description 

This directory consists of both raw and processed EHR data sourced from  Brigham and Women’s Hospital (BWH) RAPROD5 dataset.
The RAPROD dataset consistes of EHR data consisiting of Diagnosis, Labs, Medications and Procedures from MGB patients having 
atleast one RA Diagnosis code. The latest version of RAPROD pull is RAPROD5

# Data Summary
Data date cutoff: 2023/08/29
EHR Code Descriptions: RAPROD5/METADATA/CODEBOOKS
Visit level code frequency: RAPROD5/METADATA/DATA_SUMMARY
Code level patient frequency: RAPROD5/METADATA/DATA_SUMMARY
Number of patients having atleast one code under each code category:
|--------------|-----------|-----------|------------|--------|
| Category     | Diagnosis | Procedure | Medication | Lab    |
|--------------|-----------|-----------|------------|--------|
| Patient Count| 74,282    | 73,210    | 68,251     | 70,035 |
|--------------|-----------|-----------|------------|--------|



Linked Datasets:
RAPROD5 is also linked to BRASS DATA using RAPROD5 patient id. This can be obtained from /n/data1/hsph/biostat/celehs/lab/SHARE/SHARE2/MGB/BRASS



## File formats and descriptions

# METADATA
RAPROD5/METADATA: METADATA on RAPROD5 data 
RAPROD5/METADATA/i2b2metadata_20230829_RAProd5.csv: I2B2 Metatable containing all metadata on raw level codes. For dataset maintainers reference 

RAPROD5/METADATA/PROD5_Demographics.xlsx: RAPROD5 Patient Demographics containing BIRTH DATE, DEATH DATE, SEX, RACE 
File Format:
|-------------|------------|------------|--------|-------------|---------|
| Patient_Num | BIRTH_DATE | DEATH_DATE | SEX_CD | LANGUAGE_CD | RACE_CD |
|-------------|------------|------------|--------|-------------|---------|

patient_num - patient id for RAPROD5 dataset

RAPROD5/METADATA/RAPROD5_1stRADate.csv: Date of first RA Diagnosis for each patient in RAPRODD5 dataset.
File Format:
|-------------|-------------|------------|
| PATIENT_NUM | First_RA_DT | CONCEPT_CD |
|-------------|-------------|------------|
PATIENT_NUM - patient id for RAPROD5 dataset
First_RA_DT - date of first RA diagnosis code recorded for a patient


RAPROD5/METADATA/Maintainers_file.txt: For dataset maintainer for detailed summary

RAPROD5/METADATA/DATA_SUMMARY: Vist level code frequency and patient count per code. 

CODETYPE_code_frequency.csv  
|------------|-----------|
| feature_id | frequency |
|------------|-----------|
feature_id - corresponds to a rolledup code (group code) such as  PheCode, RxNorm, LOINC, CCS etc
frequency - number of times a feature_id was recorded in visit level data

CODETYPE_patient_summary.csv 
|------------|---------------|
| feature_id |total_patients |
|------------|---------------|
feature_id - corresponds to a rolledup code (group code) such as  PheCode, RxNorm, LOINC, CCS etc
total_patients- total number of patients having the feature_id 


RAPROD5/METADATA/CODEBOOKS: Mappings from raw level ehr codes to common ontology and group codes can be found here. The files include codes and code descriptions

RAPROD5/METADATA/CODEBOOKS/CODIFIED_CODEBOOK: Codified data code descriptions and rollup info
Format:
|--------------|------------|--------------|------------------|--------------|--------------|------------------|---------|
| feature_type | feature_id | feature_desc | concept_ontology | concept_code | concept_desc | concept_code_new | rollsup |
|--------------|------------|--------------|------------------|--------------|--------------|------------------|---------|
feature_type- Type of code. Eg: DIAGNOSIS, MEDICATION, LAB, PROCEDURE
feature_id - group code (parent level code) under which raw codes are grouped. Eg: PheCode, RxNorm Ingredient, LOINC, CCS
feature_desc- description of feature id
concept_ontology - ontology of the local code
concept_code - RAW ehr code found from the extracted data Eg: 714.1, ODA123
concept_desc - concept code description
concept_code_new - RAW ehr code prefixed with the raw coding system Eg: ICD9, ODA:123
rollsup - if rollsup is 1, concept_code gets rolledup to a feature_id (group_code). if rollsup is 0,  concept_code does not get rolledup to a feature_id. 

RAPROD5/METADATA/CODEBOOKS/NLP_CODEBOOK/RA_DictUnqCUIs_Once_DisAct_05DEC2023_Vid.csv: NLP data cui descriptions



# PROCESSED

RAPROD5/PROCESSED: RAPROD5 rolled up data split into Diagnosis, Medication, Procedures, Lab and NLP data

RAPROD5/PROCESSED/VIST: RAPROD5 rolled up data at visit level

RAPROD5/PROCESSED/VISIT/CODIFIED_VISIT_LEVEL
Format:
|--------------|---------------------|---------------------|------------|--------|
| patient_num  | days_from_firstRA   | month_from_firstRA  | feature_id | rollsup|
|--------------|---------------------|---------------------|------------|--------|
patient_num - patient id for RAPROD5 dataset
feature_id - group code (parent level code) Eg: PheCode, RxNorm Ingredient, LOINC, CCS. 
days_from_firstRA - Number of Days from first RA diagnosis to the date a feature_id was recorded. If the same feature id is recorded mulitple times, we remove duplicates and only keep one record.
month_from_firstRA -  Number of Months from first RA diagnosis to the date a feature_id was recorded
rollsup - if rollsup is 1,  feature_id is a parent code (group_code) Eg: PheCode, RxNorm Ingredient, LOINC, CCS.  if rollsup is 0, feature_id is the raw ehr code. 

RAPROD5/PROCESSED/VISIT/NLP_VISIT_LEVEL
Format:
|-------------|------|-------------------|-------------------|
| patient_num | cuis | days_from_firstRA | month_from_firstRA|
|-------------|------|-------------------|-------------------|
patient_num - patient id for RAPROD5 dataset
CUIs - UMLS Concept / CUI Eg: The CUI for Asthma is C0004096
days_from_firstRA - Number of Days from first RA diagnosis to the date a CUI was recorded. If the same feature id is recorded mulitple times on the same day, we remove duplicates and only keep one record.
month_from_firstRA -  Number of Months from first RA diagnosis to the date a CUI was recorded


RAPROD5/PROCESSED/MONTHLY: RAPROD5 rolled up data at month level. The logic used for computing monthly counts is provided under the #CODE section

RAPROD5/PROCESSED/MONTHLY/CODIFIED_MONTH_LEVEL:
Format:
|-------------|-------------------|------------|--------|
| patient_num | month_from_firstRA| feature_id | counts |
|-------------|-------------------|------------|--------|
patient_num - patient id for RAPROD5 dataset
feature_id - group code (parent level code) Eg: PheCode, RxNorm Ingredient, LOINC, CCS.
days_from_firstRA - Number of Days from first RA diagnosis to the date a feature_id (rolledup ehr code) was recorded. If the same feature id is recorded mulitple times on the same day, we remove duplicates and only keep one record.
month_from_firstRA -  Number of Months from first RA diagnosis to the date a feature_id was recorded
counts - Number of time a feature id was recorded in a given month
 

RAPROD5/PROCESSED/MONTHLY/NLP_MONTH_LEVEL:
Format:
|-------------|-------------------|------|--------|
| patient_num | month_from_firstRA| cuis | counts |
|-------------|-------------------|------|--------|
patient_num - patient id for RAPROD5 dataset
cuis - UMLS Concept / CUI Eg: The CUI for Asthma is C0004096
month_from_firstRA -  Number of Months from first RA diagnosis to the date a CUI was recorded
counts - Number of time a CUI was recorded in a given month



# RAW
RAPROD5/RAW: RAPROD5 data at the raw level (not rolled) split into Diagnosis, Medication, Procedures, Lab and NLP data. The RAW NLP data is not saved in this folder




# SCRIPTS
RAPROD5/SCRIPTS: Maintaners Script for summary analysis



##CODE 
#Getting Monthly Counts: Both the EHR codified and NLP data consits of month information relative to first RA diagnosis. This information is calculated as follows:

def get_month(days):
    if days == 0:
        return 1

    elif days > 0:
        return math.ceil(days / 30)

    elif days < 0:
        return math.floor(days / 30)

here days is the number of days from first ra diagnosis date to codE(feature_id or CUI) date.  For example if RA_first_date is 30/11/2023 and code date is 20/11/2023, then days = -10 days
