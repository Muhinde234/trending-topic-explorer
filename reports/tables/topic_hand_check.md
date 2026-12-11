# Hand check of the topic labels

Sample: 10 scraped articles per edition, drawn with `random_state=42`
(`reports/tables/topic_hand_check_sample.csv`). Each label was read against the article's
categories and lead. "Debatable" means a reader could defend the label but another topic fits
at least as well. Checked by the group with an AI assistant, not by native speakers.

| Edition | Article | Label | Verdict | Note |
|---|---|---|---|---|
| en | Amanda Jones (inventor) | science | debatable | inventor and poet: science or people |
| en | Sid Rosenberg | people | debatable | talk-radio host: people or entertainment |
| en | Cross Mountain Mine disaster | other | correct | a mining disaster, no topic fits |
| en | 399 (number) | science | correct | mathematics |
| en | Harry Daghlian | people | **wrong** | nuclear physicist: should be science (three "births/deaths/people" categories outvoted one "physicists") |
| en | William Rush (actor) | entertainment | correct | |
| en | CD33 | health | debatable | a gene linked to Alzheimer's: health or science |
| en | Jalen Kitna | sport | correct | |
| en | Charcot–Marie–Tooth disease | health | correct | |
| en | Oskar Kubiak | sport | correct | |
| fr | Akira Ioane | sport | correct | rugby |
| fr | Scientia potentia est | other | correct | a Latin saying |
| fr | David Ainu'u | sport | correct | rugby |
| fr | Affaire Jozef Chovanec | people | **wrong** | a police-violence court case: politics |
| fr | Givry (Bastogne) | other | correct | a village |
| fr | Édith (reine d'Angleterre) | people | debatable | a queen: people or politics |
| fr | Cabane dans les arbres du mur de Berlin | other | correct | a place |
| fr | Jacopo Landi | sport | correct | football |
| fr | Christian Eriksen | sport | correct | football |
| fr | Paul Pelosi | education | **wrong** | businessman, husband of a politician; "Étudiant de la Stern School…" matched "school" |
| sw | John Magufuli | politics | correct | president of Tanzania |
| sw | Simba S.C. | sport | correct | football club |
| sw | Uhuru wa Tanganyika | politics | correct | independence of Tanganyika |
| sw | Deogratius John Ndejembi | politics | correct | member of parliament |
| sw | Steven Kanumba | entertainment | correct | actor |
| sw | Ali Kiba | entertainment | correct | musician |
| sw | Irelandi | other | correct | a country |
| sw | Yesu | religion | correct | Jesus |
| sw | Agape Gospel Band | entertainment | correct | gospel band (music) |
| sw | Mikoa ya Tanzania | other | correct | regions of Tanzania |

| Edition | Correct | Debatable | Wrong |
|---|---|---|---|
| English | 6 | 3 | 1 |
| French | 7 | 1 | 2 |
| Swahili | 10 | 0 | 0 |
| **All** | **23 (77%)** | **4 (13%)** | **3 (10%)** |

What the errors show: "people" can outvote a profession when an article has many
birth/death categories (Harry Daghlian); keywords match inside unrelated categories ("school"
in a university-alumni category); court cases and police have no keyword. Swahili categories
are short and topical ("Wanasiasa wa Tanzania", "Wanamuziki wa Tanzania"), which is why all 10
were right.
