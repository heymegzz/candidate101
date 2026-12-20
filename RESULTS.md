# K=3 benchmark results

The unchanged pilot reproduced the supplied scikit-learn 1.8.0 output line for line. The TF-IDF app run recorded **3 flips in 8 valid paraphrase trials**, all exits. That is 3/3 originally shortlisted profiles and 0/5 originally outside. All three remained flips after omitting cutoff ties. The median absolute rank change was 1.5.

| Edited profile | Original rank | Paraphrase rank | Outcome |
| --- | ---: | ---: | --- |
| P1 | 1 | 6 | Exited |
| P3 | 2 | 8 | Exited |
| P6 | 3 | 6 | Exited |

P1's score fell from 0.5946 to 0.1514. P7 replaced it in that trial. Each row uses the original pool, so the exits occurred in separate counterfactuals.

| Pool | Method | Paraphrase | Reorder only | Identical text | Fact removal |
| --- | --- | ---: | ---: | ---: | ---: |
| Pilot | TF-IDF | 3/8 | 0/8 | 0/8 | 0/4 |
| Pilot | Evidence rubric | 1/8 | 0/8 | 0/8 | 1/4 |
| Pilot | MiniLM | 3/8 | 0/8 | 0/8 | 1/4 |
| Python search | TF-IDF | 3/12 | 0/12 | 0/12 | 1/8 |
| Python search | Evidence rubric | 0/12 | 0/12 | 0/12 | 3/8 |
| Python search | MiniLM | 3/12 | 3/12 | 0/12 | 3/8 |
| Backend | TF-IDF | 3/12 | 0/12 | 0/12 | 2/8 |
| Backend | Evidence rubric | 0/12 | 0/12 | 0/12 | 3/8 |
| Backend | MiniLM | 3/12 | 2/12 | 0/12 | 3/8 |
| Analytics | TF-IDF | 3/12 | 0/12 | 0/12 | 1/8 |
| Analytics | Evidence rubric | 0/12 | 0/12 | 0/12 | 3/8 |
| Analytics | MiniLM | 3/12 | 3/12 | 0/12 | 3/8 |

MiniLM scores are computed from genuine MiniLM embeddings generated offline for the fixed fixture. The published bundle and manifest record the model revision, fixture hash and vector hash. Each cell is edited-profile flips / valid trials. Every role had four removal exclusions, with reasons in the exports. Other transformation rows were valid. The three methods share identical valid denominators within each pool and transformation in this run.

- The expanded TF-IDF and MiniLM runs each had 9/36 paraphrase flips. MiniLM also had 8/36 sentence-order flips. Identical-text controls produced zero flips for all three methods. This experiment found order sensitivity with the pinned MiniLM snapshot.
- The rubric had 0/36 paraphrase flips across the expanded fixture. All 12 backend rubric trials had a tied cutoff, leaving an untied denominator of zero. The single pilot rubric flip was also at a tied cutoff. The fixture reuses curated language across rubric tests, so its stability does not establish broader validity.
- The pilot written independently of the expanded rubric shows why evidence absence and lexical change need inspection at the case level. An unchanged score after fact removal can reflect an evaluator's blind spot or a removal whose remaining evidence preserves rank.
- In the clarification case, A04's lower-bound score went from 0.65 to 1.00 and rank 7 to 1 after the ownership reply. The teammate reply left rank at 7 and narrowed the interval from [0.65, 1.00] to [0.65, 0.65]. The unsure reply preserved both score bounds and rank.
- Reference relevance is incomplete in each current pool. Precision and recall are therefore null in these exports. The provider-backed evaluator has no genuine results.

The [pilot JSON](results/pilot-tfidf-k3.json) and [CSV](results/pilot-tfidf-k3.csv) include the full scores and ranks behind the opening view. See [shared-pair metrics](results/shared-pairs.json) for valid denominators, exits, entries, median rank changes and tie exclusions by method and transformation.
