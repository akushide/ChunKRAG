# Two-stage document-aware retrieval (e5, field question_user)

Cross-document questions: 8 (FM-Q31, Mali-Q08, Mali-Q09, Mali-Q38, NoFM-Q31, NoFM-Q35, NoFM-Q36, NoFM-Q37). Single-document answerable questions are shown to check for harm.

Recall = share of gold articles in the top-k; all = every gold article retrieved; changed = cases whose top-k differs from stage 1; lost = cases that lose a gold article.

## cross-document questions

| strategy | k | n | recall 1-stage | recall 2-stage | all 1-stage | all 2-stage | changed | gained | lost |
|---|---|---|---|---|---|---|---|---|---|
| fixed_w100_o20 | 3 | 8 | 0.562 | 0.625 | 2 | 3 | 5 | 3 | 1 |
| fixed_w100_o20 | 5 | 8 | 0.625 | 0.812 | 2 | 5 | 5 | 3 | 0 |
| fixed_w100_o20 | 7 | 8 | 0.688 | 0.875 | 3 | 6 | 5 | 3 | 0 |
| fixed_w200_o40 | 3 | 8 | 0.562 | 0.750 | 3 | 5 | 5 | 3 | 0 |
| fixed_w200_o40 | 5 | 8 | 0.625 | 0.750 | 3 | 5 | 5 | 3 | 1 |
| fixed_w200_o40 | 7 | 8 | 0.625 | 0.812 | 3 | 5 | 4 | 3 | 0 |
| fixed_w400_o80 | 3 | 8 | 0.562 | 0.688 | 3 | 5 | 4 | 3 | 1 |
| fixed_w400_o80 | 5 | 8 | 0.625 | 0.750 | 3 | 5 | 3 | 3 | 1 |
| fixed_w400_o80 | 7 | 8 | 0.688 | 0.875 | 3 | 6 | 3 | 3 | 0 |
| heading | 3 | 8 | 0.562 | 0.812 | 2 | 5 | 6 | 5 | 1 |
| heading | 5 | 8 | 0.688 | 0.938 | 3 | 7 | 4 | 4 | 0 |
| heading | 7 | 8 | 0.750 | 0.938 | 4 | 7 | 3 | 3 | 0 |
| parent_child | 3 | 8 | 0.500 | 0.812 | 1 | 5 | 7 | 6 | 1 |
| parent_child | 5 | 8 | 0.688 | 0.875 | 3 | 6 | 5 | 4 | 1 |
| parent_child | 7 | 8 | 0.688 | 0.938 | 3 | 7 | 5 | 4 | 0 |

## single-document questions

| strategy | k | n | recall 1-stage | recall 2-stage | all 1-stage | all 2-stage | changed | gained | lost |
|---|---|---|---|---|---|---|---|---|---|
| fixed_w100_o20 | 3 | 104 | 0.825 | 0.816 | 82 | 81 | 7 | 0 | 1 |
| fixed_w100_o20 | 5 | 104 | 0.877 | 0.877 | 87 | 87 | 6 | 0 | 0 |
| fixed_w100_o20 | 7 | 104 | 0.894 | 0.894 | 90 | 90 | 6 | 0 | 0 |
| fixed_w200_o40 | 3 | 104 | 0.804 | 0.814 | 80 | 81 | 7 | 2 | 1 |
| fixed_w200_o40 | 5 | 104 | 0.894 | 0.894 | 90 | 90 | 7 | 0 | 0 |
| fixed_w200_o40 | 7 | 104 | 0.904 | 0.904 | 91 | 91 | 15 | 0 | 0 |
| fixed_w400_o80 | 3 | 104 | 0.804 | 0.804 | 81 | 81 | 9 | 0 | 0 |
| fixed_w400_o80 | 5 | 104 | 0.889 | 0.889 | 91 | 91 | 13 | 0 | 0 |
| fixed_w400_o80 | 7 | 104 | 0.899 | 0.899 | 92 | 92 | 18 | 0 | 0 |
| heading | 3 | 104 | 0.816 | 0.806 | 79 | 78 | 5 | 0 | 1 |
| heading | 5 | 104 | 0.873 | 0.869 | 86 | 85 | 3 | 0 | 1 |
| heading | 7 | 104 | 0.926 | 0.926 | 93 | 93 | 4 | 0 | 0 |
| parent_child | 3 | 104 | 0.821 | 0.821 | 80 | 80 | 2 | 0 | 0 |
| parent_child | 5 | 104 | 0.905 | 0.905 | 90 | 90 | 3 | 0 | 0 |
| parent_child | 7 | 104 | 0.920 | 0.920 | 92 | 92 | 6 | 0 | 0 |

## Cross-document questions, case by case (k = 5)

| question | strategy | 1-stage | 2-stage | route | xref | added |
|---|---|---|---|---|---|---|
| FM-Q31 | fixed_w100_o20 | FM/F10/M105 | FM/F10/M105, Nesab1405/X0/M1 | Nesab1405 |  | Nesab1405 |
| FM-Q31 | fixed_w200_o40 | FM/F10/M105 | FM/F10/M105, Nesab1405/X0/M1 | Nesab1405 |  | Nesab1405 |
| FM-Q31 | fixed_w400_o80 | FM/F10/M105 | FM/F10/M105, Nesab1405/X0/M1 | Nesab1405 |  | Nesab1405 |
| FM-Q31 | heading | FM/F10/M105 | FM/F10/M105, Nesab1405/X0/M1 | Nesab1405 | Nesab1405 | Nesab1405 |
| FM-Q31 | parent_child | FM/F10/M105 | FM/F10/M105, Nesab1405/X0/M1 | Nesab1405 | Nesab1405 | Nesab1405 |
| Mali-Q08 | fixed_w100_o20 | Mali/F5/M42, Nesab1405/X0/M1 | Mali/F5/M42, Nesab1405/X0/M1 |  |  |  |
| Mali-Q08 | fixed_w200_o40 | Mali/F5/M42, Nesab1405/X0/M1 | Mali/F5/M42, Nesab1405/X0/M1 |  | Nesab1405 |  |
| Mali-Q08 | fixed_w400_o80 | Mali/F5/M42, Nesab1405/X0/M1 | Mali/F5/M42, Nesab1405/X0/M1 |  | Nesab1405 |  |
| Mali-Q08 | heading | Mali/F5/M42, Nesab1405/X0/M1 | Mali/F5/M42, Nesab1405/X0/M1 |  | Nesab1405 |  |
| Mali-Q08 | parent_child | Mali/F5/M42, Nesab1405/X0/M1 | Mali/F5/M42, Nesab1405/X0/M1 |  | Nesab1405 |  |
| Mali-Q09 | fixed_w100_o20 | Mali/F5/M42 | Mali/F5/M42 |  |  |  |
| Mali-Q09 | fixed_w200_o40 | Mali/F5/M42 | Mali/F5/M42, Nesab1405/X0/M1 |  | Nesab1405 | Nesab1405 |
| Mali-Q09 | fixed_w400_o80 | Mali/F5/M42 | Mali/F5/M42, Nesab1405/X0/M1 |  | Nesab1405 | Nesab1405 |
| Mali-Q09 | heading | Mali/F5/M42 | Mali/F5/M42, Nesab1405/X0/M1 |  | Nesab1405 | Nesab1405 |
| Mali-Q09 | parent_child | Mali/F5/M42 | Mali/F5/M42, Nesab1405/X0/M1 |  | Nesab1405 | Nesab1405 |
| Mali-Q38 | fixed_w100_o20 | FM/F6/M62 | FM/F6/M62 | FM | NoFM | NoFM |
| Mali-Q38 | fixed_w200_o40 | FM/F6/M62 | FM/F6/M62 | FM | NoFM | NoFM |
| Mali-Q38 | fixed_w400_o80 |  |  | FM | NoFM |  |
| Mali-Q38 | heading | FM/F6/M62 | FM/F6/M62 | FM | NoFM |  |
| Mali-Q38 | parent_child | FM/F6/M62 | FM/F6/M62 | FM | NoFM |  |
| NoFM-Q31 | fixed_w100_o20 | NoFM/F9/M80 | Nesab1405/X0/M1, NoFM/F9/M80 | Nesab1405 |  | Nesab1405 |
| NoFM-Q31 | fixed_w200_o40 |  | Nesab1405/X0/M1 | Nesab1405 |  | Nesab1405 |
| NoFM-Q31 | fixed_w400_o80 | NoFM/F9/M80 | Nesab1405/X0/M1 | Nesab1405 |  | Nesab1405 |
| NoFM-Q31 | heading | NoFM/F9/M80 | Nesab1405/X0/M1, NoFM/F9/M80 | Nesab1405 | Nesab1405 | Nesab1405 |
| NoFM-Q31 | parent_child | NoFM/F9/M80 | Nesab1405/X0/M1, NoFM/F9/M80 | Nesab1405 | Nesab1405 | Nesab1405 |
| NoFM-Q35 | fixed_w100_o20 | FM/F10/M115, NoFM/F9/M86 | FM/F10/M115, NoFM/F9/M86 | FM, NoFM |  | FM |
| NoFM-Q35 | fixed_w200_o40 | FM/F10/M115 |  | FM, NoFM |  | FM |
| NoFM-Q35 | fixed_w400_o80 | FM/F10/M115 | FM/F10/M115 | FM, NoFM |  |  |
| NoFM-Q35 | heading | FM/F10/M115, NoFM/F9/M86 | FM/F10/M115, NoFM/F9/M86 | FM, NoFM |  |  |
| NoFM-Q35 | parent_child | FM/F10/M115, NoFM/F9/M86 | NoFM/F9/M86 | FM, NoFM |  | NoFM |
| NoFM-Q36 | fixed_w100_o20 | FM/F8/M81 | FM/F8/M81, NoFM/F7/M54 | FM, NoFM |  | NoFM |
| NoFM-Q36 | fixed_w200_o40 | FM/F8/M81, NoFM/F7/M54 | FM/F8/M81, NoFM/F7/M54 | FM, NoFM |  |  |
| NoFM-Q36 | fixed_w400_o80 | FM/F8/M81, NoFM/F7/M54 | FM/F8/M81, NoFM/F7/M54 | FM, NoFM |  |  |
| NoFM-Q36 | heading | FM/F8/M81 | FM/F8/M81, NoFM/F7/M54 | FM, NoFM |  | NoFM |
| NoFM-Q36 | parent_child | FM/F8/M81 | FM/F8/M81, NoFM/F7/M54 | FM, NoFM |  | FM, NoFM |
| NoFM-Q37 | fixed_w100_o20 | FM/F10/M106 | FM/F10/M106 | FM, NoFM |  |  |
| NoFM-Q37 | fixed_w200_o40 | FM/F10/M106, NoFM/F9/M81 | FM/F10/M106, NoFM/F9/M81 | FM, NoFM |  |  |
| NoFM-Q37 | fixed_w400_o80 | FM/F10/M106, NoFM/F9/M81 | FM/F10/M106, NoFM/F9/M81 | FM, NoFM |  |  |
| NoFM-Q37 | heading | FM/F10/M106, NoFM/F9/M81 | FM/F10/M106, NoFM/F9/M81 | FM, NoFM |  |  |
| NoFM-Q37 | parent_child | FM/F10/M106, NoFM/F9/M81 | FM/F10/M106, NoFM/F9/M81 | FM, NoFM |  |  |
