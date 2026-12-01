Dataset and Contact

Dataset name KDI RA

README curator  Tianrun(Austin) Cai

Storage platform  KDI

Patients and date coverage

|  | Value | What is counted |
| --- | --- | --- |
| Patients | 1987 | KOMAP positive for RA, cutoff - 1.387 ppv90% |
| Notes | 3.5million |  |
| Date coverage | All dates until 2024.9.30 |  |

Files and locations

| File or group | Full path and filename | Format | What one record represents |
| --- | --- | --- | --- |
| Notes for the agent | /scratch/MVP_CORE_OPS/caitianrun/notes/RA_KOMAP_positive /scratch/MVP_CORE_OPS/caitianrun/notes/RA_KOMAP_positive_parquet | JSON and Parquet  30 patients in each file | MVPCore_ID,TiuDocumentSID, EpisodeBeginDateTime, ScrubbedText |
| Results | /mnt/mvpfs/MVP_CORE_OPS/caitianrun/DAS_Agent/TEST/output | tags.csv | informativeness |
| Disease activity results | /mnt/mvpfs/MVP_CORE_OPS/caitianrun/DAS_Agent/TEST/output | results.csv | existing_DAS_score, calculated_das_score, calculated_das_category, TiuDocumentSID,evidences |

How the agent results were created

Agent and score names

DAS_agent

How were the source notes prepared

Extracted from large note pool for all MVP patients in Parquet format and Snappy compression

How are the scores produced

Scores are from two resources: 1. Extracted from notes 2. Calculated based on the DAS score calculation formula online by understanding the notes.

DAS category: high, moderate, low, remission (all informative notes will be evaluated) 5.1 - 3.2 - 2.5

How were the results checked

Compare with human chart review on 187 notes, the performance is evaluated

Access rule

Requires KDI access

Related Codes

How should a new user open and use the files

Using python as an example:

pip install pyarrow

import pyarrow.parquet as pq

table = pq.read_table("data.parquet", columns=["col1","col2"])

df = table.to_pandas()

Code to recreate the files (if any)

import pandas as pd

data = [ {"id": 1, "text": "sample 1", "label": 0}, {"id": 2, "text": "sample 2", "label": 1}, ] df = pd.DataFrame(data) # write parquet

df.to_parquet("out.parquet", engine="pyarrow")
