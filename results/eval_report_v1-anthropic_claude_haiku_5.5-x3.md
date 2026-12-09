# Eval report: prompt v1 (0beff0c7), model anthropic/claude-haiku-5.5

23 cases, 3 run(s), cost $0.0492. Search: hybrid+rerank, k = 5. The answers below are from the first run.

| metric | value |
|---|---|
| pass | 0.71 |
| facts | 0.77 |
| cited | 0.73 |
| abstain | 1.00 |
| false_abstain | 0.18 |
| context | 0.75 |
| trapped | 0.00 |
| unlabelled | 0.36 |
| judge | 0.64 |
| grounded | 0.86 |
| pass_all | 0.70 |
| pass_any | 0.74 |

Flaky cases (passed in some runs, not in all): t07

## By kind

| kind | pass |
|---|---|
| natural | 0.80 |
| exact | 1.00 |
| multi_source | 0.33 |
| period | 0.44 |
| bill_vs_act | 1.00 |
| conflict | 1.00 |
| ukrainian | 0.00 |
| no_answer | 1.00 |

## Cases that failed

### t02 (natural, user_blind): A person who is already married places an advertisement looking for a new partner. What could the legal consequences be?

- answer (not found): The documents do not contain information about the legal consequences of a married person placing a personal advertisement seeking a new partner, so no answer can be given for 1921 or any other period.
- reference: Marrying again while the first husband or wife is alive is bigamy, a felony: penal servitude of 3 to 7 years or up to 2 years' imprisonment (Offences against the Person Act 1861, s. 57). The advertisement alone is not bigamy.
- cited: -
- relevant: legislation/1861_offences_against_person__original#51; in the context of the model: wikipedia/personal_advertisement#9, wikipedia/personal_advertisement#0, wikipedia/personal_advertisement#10, wikipedia/personal_advertisement#4, wikipedia/personal_advertisement#1
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921
- judge: incorrect. The key fact is that placing an advertisement alone is not considered bigamy, which is a felony under the Offences against the Person Act 1861. The assistant's answer incorrectly states that no information is available, while the reference provides relevant legal context.

### t04 (ukrainian, user_blind): Які характеристики майбутнього чоловіка шукали жінки?

- answer (not found): Документи не містять відповіді на це питання: вони стосуються гомосексуальності, освіти та суспільного становища, але не описують, яких характеристик майбутнього чоловіка шукали жінки.
- reference: Studies of personal ads of the 20th century found that women seeking men focused on financial security and psychological characteristics; they looked for a partner of their own age or older.
- cited: -
- relevant: wikipedia/personal_advertisement#9; in the context of the model: gutenberg/carpenter_intermediate_sex_53763#86, gutenberg/carpenter_loves_coming_of_age_63081#17, gutenberg/carpenter_intermediate_sex_53763#34, gutenberg/carpenter_intermediate_sex_53763#41, gutenberg/carpenter_intermediate_sex_53763#84
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921
- judge: incorrect. The reference states that women focused on financial security and psychological characteristics when seeking men, which is a key fact that the answer fails to mention.

### t06 (ukrainian, user_blind): Окрім оголошень, де могли знайомились одностатеві партнери?

- answer (not found): Документи не містять відповіді на це питання: вони не згадують жодних місць знайомств одностатевих партнерів, крім загальних міркувань про товариства уранців [S2].
- reference: In the 1920s and 1930s a network of underground clubs (the Shim Sham Club, the Caravan Club); men also met in parks and public toilets ('cottages'). Correspondence clubs such as the Universal Correspondence Club are mentioned next to The Link.
- cited: gutenberg/carpenter_intermediate_sex_53763#98
- relevant: tna/history_of_lgbtq_rights#31, tna/history_of_lgbtq_rights#8; in the context of the model: gutenberg/carpenter_intermediate_sex_53763#34, gutenberg/carpenter_intermediate_sex_53763#98, gutenberg/carpenter_loves_coming_of_age_63081#157, hansard/commons_1921_aug_04_clause-2-age-of-girl#5, hansard/commons_1921_aug_04_clause-2-age-of-girl#27
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921
- judge: incorrect. The reference provides specific locations where same-sex partners could meet, including underground clubs, parks, and public toilets, while the answer states that the documents do not mention any such places, which is incorrect.

### t07 (period, user_blind): An example of a restriction on women's rights in force in 1920

- answer (not found): The sources do not contain an example of a restriction on women's rights in force in 1920; the Sex Disqualification (Removal) Act 1919 removed sex-based disqualifications, and the 1921 bill on 'gross indecency between females' failed to become law.
- reference: Two examples from the corpus. Divorce: a husband could divorce his wife for adultery alone, but a wife had to prove adultery plus another fault (incest, bigamy, cruelty, desertion for two years); this changed only with the Matrimonial Causes Act 1923. Public posts: the Sex Disqualification (Removal) Act 1919 opened professions to women but let the Crown make regulations that reserve to men branches of or posts in the civil service.
- cited: -
- relevant: legislation/1857_matrimonial_causes__original#25, parliament/changes_in_divorce#1, legislation/1919_sex_disqualification_removal__enacted#1, legislation/1919_sex_disqualification_removal__original#1; in the context of the model: tna/history_of_lgbtq_rights#30, legislation/1919_sex_disqualification_removal__enacted#1, legislation/1919_sex_disqualification_removal__original#1, tna/blog_bohemian_queer_1920s#3, wikipedia/surplus_women#0
- scores: facts False, cited False, trapped False, context True, abstain None; period 1920
- judge: incorrect. The reference provides examples of restrictions on women's rights in 1920, specifically regarding divorce laws and public posts, while the answer incorrectly states that the sources do not contain such examples.

### t16 (period, assistant_draft): Could two men legally have sex in private in 1960?

- answer (found): In 1960, the sources do not show private sex between men as legal: homosexual activity between men remained criminal, as the laws were unaltered until the Sexual Offences Act 1967 [S1][S3]. The Wolfenden recommendation to decriminalise it was not acted upon, and in 1960 the House of Commons voted against endorsing it [S3]. The 1967 Act, which legalised such acts only in private, between consenting men over 21 in England and Wales, came later [S2][S4].
- reference: No. Gross indecency between men was an offence 'in public or private' (1885, up to two years), and buggery carried penal servitude (1861). Private acts between men over 21 were allowed only from 1967.
- cited: parliament/sexuality_20th_century#1, wikipedia/sexual_offences_act_1967#0, wikipedia/sexual_offences_act_1967#1, wikipedia/sexual_offences_act_1967#5
- relevant: legislation/1885_criminal_law_amendment__original#12, legislation/1861_offences_against_person__original#55; in the context of the model: parliament/sexuality_20th_century#1, wikipedia/sexual_offences_act_1967#0, wikipedia/sexual_offences_act_1967#1, wikipedia/sexual_offences_act_1967#5, tna/history_of_lgbtq_rights#34
- scores: facts True, cited False, trapped False, context False, abstain None; period 1960
- judge: correct. The key fact is whether two men could legally have sex in private in 1960, which the reference states was not allowed until 1967. The answer correctly states that private sex between men was not legal in 1960, aligning with the reference.

### t17 (multi_source, assistant_draft): What laws punished sex between men in England before 1900, and how severely?

- answer (found): By 1900 the Buggery Act 1533 had made sex between men a capital crime, and it stayed in force until the Offences Against the Person Act 1828, which kept the death penalty as a possible sentence [S1]. The Offences Against the Person Act 1861 abolished the death penalty, and the Labouchère Amendment of 1885 criminalised all homosexual activity between men besides anal intercourse, with life imprisonment for sodomy [S1][S4]. The sources do not state the exact sentence for gross indecency under the 1885 Act, so its severity beyond the example of Oscar Wilde's two years' hard labour is not given [S4].
- reference: 1861: buggery, penal servitude for life or at least ten years. 1885, section 11 (the Labouchere Amendment): gross indecency between men, in public or private, up to two years with or without hard labour.
- cited: wikipedia/sexual_offences_act_1967#1, wikipedia/labouchere_amendment#0
- relevant: legislation/1861_offences_against_person__original#55, legislation/1885_criminal_law_amendment__original#12; in the context of the model: wikipedia/sexual_offences_act_1967#1, tna/history_of_lgbtq_rights#27, wikipedia/sexual_offences_act_1967#0, wikipedia/labouchere_amendment#0, wikipedia/vagrancy_act_1898#0
- scores: facts True, cited False, trapped False, context False, abstain None; period 1900
- judge: incorrect. The key fact regarding the laws punishing sex between men before 1900 includes the Buggery Act 1533, which was a capital crime, and the penalties under the Offences Against the Person Act 1861 and the Labouchère Amendment of 1885. The answer incorrectly states that the Buggery Act was in force until the Offences Against the Person Act 1828, which is not supported by the reference. Additionally, it fails to accurately convey the penalties for buggery and gross indecency as stated in the reference.

### t18 (multi_source, assistant_draft): What did the owner of The Link say about the purpose of the paper, and how did the judge describe it?

- answer (found): In 1921 Barrett said The Link was meant to bring lonely people together and was intended for "decent people", while "the other sort is not desired" [S3][S5]. Justice Darling described the paper as a means of allowing "men and women to commit immorality" and as an attack on the morals of the country [S1].
- reference: Barrett: the paper was started to bring lonely people together, advertisements were checked and only about 30 complaints came. The judge: a paper set up so that men and women could commit immorality, deliberately to corrupt the morals of the country.
- cited: trove/trove_63193084_corrected_paragraphs#3, trove/trove_63193084_corrected_paragraphs#1, tna/queer_classified_adverts_1920s#8
- relevant: trove/trove_63193084_corrected_paragraphs#1, trove/trove_63193084_corrected_paragraphs#3; in the context of the model: trove/trove_63193084_corrected_paragraphs#3, trove/trove_63193084_corrected_paragraphs#0, trove/trove_63193084_corrected_paragraphs#1, tna/blog_ernie_and_geof#6, tna/queer_classified_adverts_1920s#8
- scores: facts False, cited True, trapped False, context True, abstain None; period 1921
- judge: correct. The answer correctly identifies Barrett's statement about the purpose of The Link as bringing lonely people together and mentions the judge's description of it as a means for immorality and an attack on morals, which aligns with the reference.

## Where the judge and the checks disagree (first run)

- **t03** (period): checks pass, judge incorrect: The answer correctly identifies the Matrimonial Causes Act of 1857 as governing divorce in 1920 and mentions relevant acts for marriage and custody, but it does not explicitly state that the Matrimonial Causes Act of 1923 was not in force in 1920, which is a key fact from the reference.
- **t05** (natural): checks pass, judge incorrect: The key fact is that after the war, there was a surplus of 1.7 million women in England, and the adverts placed by women began to exceed those placed by men. The answer correctly mentions this fact but fails to explicitly connect it to the character of marriage advertisements in London, which is the focus of the question.
- **t16** (period): checks fail, judge correct: The key fact is whether two men could legally have sex in private in 1960, which the reference states was not allowed until 1967. The answer correctly states that private sex between men was not legal in 1960, aligning with the reference.
- **t18** (multi_source): checks fail, judge correct: The answer correctly identifies Barrett's statement about the purpose of The Link as bringing lonely people together and mentions the judge's description of it as a means for immorality and an attack on morals, which aligns with the reference.
- **t21** (bill_vs_act): checks pass, judge incorrect: The answer correctly states that a harsher penalty was proposed in 1921 and that the Commons amended the bill to remove that penalty, which aligns with the reference. However, it incorrectly claims that the sources do not state the final fate of the Bill, while the reference indicates that the Act of 1922 had only two levels of penalties, implying the bill did not pass as originally proposed.

## Answers with claims that the cited sources do not support (first run)

- **t11**: An ordinary person had no practical route to obtain a divorce before 1857; The sources do not describe any other procedure available to ordinary people before 1857
- **t15**: The Link was started in 1921.
