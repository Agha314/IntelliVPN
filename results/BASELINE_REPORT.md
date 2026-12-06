# Baseline Results

## Main results
**Warning:** at least one F1 result exceeds 0.99 everywhere; this may indicate leakage, and is not presented as good news.
| Experiment | Model | Split | Precision | Recall | F1 | FPR | PR-AUC | Accuracy |
|---|---|---|---:|---:|---:|---:|---:|---:|
| E1-own_full | decision_tree | test | 0.927 | 0.973 | 0.949 | 0.013 | 0.906 | 0.985 |
| E1-own_full | random_forest | test | 0.993 | 0.993 | 0.993 | 0.001 | 1.000 | 0.998 |
| E2-own_only_F19 | decision_tree | test | 0.600 | 0.829 | 0.697 | 0.097 | 0.490 | 0.892 |
| E2-own_only_F19 | random_forest | test | 0.578 | 0.957 | 0.720 | 0.123 | 0.729 | 0.889 |
| E4-combined_F19 | decision_tree | test_whole | 0.711 | 0.627 | 0.667 | 0.164 | 0.751 | 0.754 |
| E4-combined_F19 | decision_tree | test_own | 0.604 | 0.776 | 0.679 | 0.089 | 0.621 | 0.890 |
| E4-combined_F19 | decision_tree | test_iscx | 0.740 | 0.602 | 0.664 | 0.251 | 0.783 | 0.669 |
| E4-combined_F19 | random_forest | test_whole | 0.658 | 0.662 | 0.660 | 0.222 | 0.767 | 0.732 |
| E4-combined_F19 | random_forest | test_own | 0.611 | 0.886 | 0.723 | 0.099 | 0.733 | 0.898 |
| E4-combined_F19 | random_forest | test_iscx | 0.670 | 0.623 | 0.646 | 0.364 | 0.773 | 0.629 |
| E5-cross_iscx_to_own | decision_tree | test | 0.135 | 0.253 | 0.176 | 0.304 | 0.152 | 0.626 |
| E5-cross_iscx_to_own | random_forest | test | 0.214 | 0.362 | 0.269 | 0.249 | 0.221 | 0.689 |
| E5-cross_own_to_iscx | decision_tree | test | 0.535 | 0.144 | 0.226 | 0.135 | 0.521 | 0.491 |
| E5-cross_own_to_iscx | random_forest | test | 0.512 | 0.060 | 0.108 | 0.062 | 0.498 | 0.483 |

## E6 changed-port recall
- random_forest: recall=0.988
- port_heuristic: recall=0.000

## Cross-dataset gap
E5-cross_iscx_to_own F1=0.269, E5-cross_own_to_iscx F1=0.108

## Controls
- C1 label-shuffle: F1=0.019, ROC-AUC=0.446. PASS near chance.
- C2 device-only: F1=0.148. No strong device confound detected.

## Limitations
- ISCX chunk split leaks across chunks.
- Own flows are not cut at 15 s like ISCX.
- Device imbalance in train.
- Few own VPN sessions.
