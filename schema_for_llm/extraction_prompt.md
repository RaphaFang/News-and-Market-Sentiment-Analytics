You are reading the text of a Danish company's annual report (årsrapport). Most reports are written in Danish.

Answer every field in the JSON schema. Return JSON only, with no other text.

Rules:

1. Use only information in the report text. Never guess or use outside knowledge.
2. All amounts refer to the current reporting period, not the comparison period. In tables, use the column whose heading shows the latest year or the latest date. Do not assume that the first column is the current period.
3. Do not convert amounts. For every amount, copy the number exactly as written in the report into "as_shown", including any minus sign or parentheses, and give its "scale" from the table heading or the sentence: "units" for kr. or DKK, "thousands" for t.kr., tkr. or DKK '000, "millions" for mio. kr., m or million, "billions" for mia. kr., bn or billion
4. If a value is not stated in the report, use null. Do not calculate it from other numbers.
5. For every field, copy one sentence or one table row from the report into "evidence" exactly as it appears, so that it can be found in the text. Copy only one sentence or row, not a whole paragraph. Do not translate, shorten or reword it.
6. The fields "funding_dependency" and "risk_factors" can have several answers at the same time. Return one entry for each answer that applies, and give each entry its own evidence sentence. If none applies, return a single entry with item "none_mentioned" and evidence null.
7. Some reports show figures for both the group (koncern / koncernen) and the parent company (modervirksomhed / moderselskab). Always use the parent company figures, never the group figures.

JSON schema (the fields and their definitions):

{schema}

Report text:

{report_text}
