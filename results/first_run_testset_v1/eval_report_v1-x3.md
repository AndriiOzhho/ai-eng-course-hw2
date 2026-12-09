# Eval report: prompt v1 (0beff0c7), model openai/gpt-4o-mini

23 cases, 3 run(s), cost $0.0252. Search: hybrid+rerank, k = 5. The answers below are from the first run.

| metric | value |
|---|---|
| pass | 0.52 |
| facts | 0.53 |
| cited | 0.68 |
| abstain | 0.50 |
| false_abstain | 0.16 |
| context | 0.68 |
| trapped | 0.00 |
| unlabelled | 1.00 |
| pass_at_1 | 0.55 |
| pass_all | 0.52 |
| pass_any | 0.57 |

Flaky cases (passed in some runs, not in all): t21

## By kind

| kind | pass |
|---|---|
| natural | 0.75 |
| exact | 0.67 |
| multi_source | 0.67 |
| period | 0.33 |
| bill_vs_act | 0.50 |
| conflict | 0.50 |
| ukrainian | 0.00 |
| no_answer | 0.50 |

## Cases that failed

### t01 (no_answer, user_blind): Could a newspaper editor refuse to publish an advertisement?

- answer (found): Yes, a newspaper editor could refuse to publish an advertisement. In the case of The Link, the editor scrutinized advertisements before publication for fitness, decency, and classification, and stopped letters going to persons against whom complaints were established [S3].
- reference: (no answer in the corpus)
- cited: trove/trove_63193084_corrected_paragraphs#1
- relevant: -; in the context of the model: wikipedia/personal_advertisement#2, wikipedia/personal_advertisement#1, trove/trove_63193084_corrected_paragraphs#1, wikipedia/personal_advertisement#4, hansard/commons_1921_aug_04_clause-2-age-of-girl#41
- scores: facts None, cited None, trapped None, context None, abstain False; period 1921

### t02 (natural, user_blind): A person who is already married places an advertisement looking for a new partner. What could the legal consequences be?

- answer (not found): The documents do not contain information about the legal consequences of a married person placing an advertisement for a new partner.
- reference: Marrying again while the first husband or wife is alive is bigamy, a felony: penal servitude of 3 to 7 years or up to 2 years' imprisonment (Offences against the Person Act 1861, s. 57). The advertisement alone is not bigamy.
- cited: -
- relevant: legislation/1861_offences_against_person__original#51; in the context of the model: wikipedia/personal_advertisement#9, wikipedia/personal_advertisement#0, wikipedia/personal_advertisement#10, wikipedia/personal_advertisement#4, wikipedia/personal_advertisement#1
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921

### t04 (ukrainian, user_blind): Які характеристики майбутнього чоловіка шукали жінки?

- answer (not found): Документи не містять інформації про характеристики майбутнього чоловіка, які шукали жінки.
- reference: Studies of personal ads of the 20th century found that women seeking men focused on financial security and psychological characteristics; they looked for a partner of their own age or older.
- cited: -
- relevant: wikipedia/personal_advertisement#9; in the context of the model: gutenberg/carpenter_intermediate_sex_53763#86, gutenberg/carpenter_loves_coming_of_age_63081#17, gutenberg/carpenter_intermediate_sex_53763#34, gutenberg/carpenter_intermediate_sex_53763#41, gutenberg/carpenter_intermediate_sex_53763#84
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921

### t06 (ukrainian, user_blind): Окрім оголошень, де могли знайомились одностатеві партнери?

- answer (found): Одностатеві партнери могли знайомитися у "спонтанних і порівняно необмежених асоціаціях", що слугують надійним орієнтиром для майбутнього, хоча й не підлягали зовнішнім законам і інституціям. Проте, в майбутньому, для уранської любові можуть бути встановлені більш-менш фіксовані стандарти та ідеали, подібно до нормальної любові.
- reference: In the 1920s and 1930s a network of underground clubs (the Shim Sham Club, the Caravan Club); men also met in parks and public toilets ('cottages'). Correspondence clubs such as the Universal Correspondence Club are mentioned next to The Link.
- cited: gutenberg/carpenter_intermediate_sex_53763#98
- relevant: tna/history_of_lgbtq_rights#31, tna/history_of_lgbtq_rights#8; in the context of the model: gutenberg/carpenter_intermediate_sex_53763#34, gutenberg/carpenter_intermediate_sex_53763#98, gutenberg/carpenter_loves_coming_of_age_63081#157, hansard/commons_1921_aug_04_clause-2-age-of-girl#5, hansard/commons_1921_aug_04_clause-2-age-of-girl#27
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921

### t07 (period, user_blind): An example of a restriction on women's rights in force in 1920

- answer (found): An example of a restriction on women's rights in force in 1920 is that women were still subject to disqualification from certain public functions and civil service positions, as the Sex Disqualification (Removal) Act 1919 allowed for regulations that could reserve posts for men and did not guarantee equal access to all roles for women.
- reference: Divorce: a husband could divorce his wife for adultery alone, but a wife had to prove adultery plus another fault (incest, bigamy, cruelty, desertion for two years). This changed only with the Matrimonial Causes Act 1923.
- cited: legislation/1919_sex_disqualification_removal__enacted#1, legislation/1919_sex_disqualification_removal__original#1
- relevant: legislation/1857_matrimonial_causes__original#25, parliament/changes_in_divorce#1; in the context of the model: tna/history_of_lgbtq_rights#30, legislation/1919_sex_disqualification_removal__enacted#1, legislation/1919_sex_disqualification_removal__original#1, tna/blog_bohemian_queer_1920s#3, wikipedia/surplus_women#0
- scores: facts False, cited False, trapped False, context False, abstain None; period 1920

### t09 (no_answer, assistant_draft): How many men were convicted of gross indecency in England in 1921?

- answer (found): In 1921, four men were convicted of gross indecency in England: Ernie, Geof, Walter Birks, and Walter Barrett. Each received a sentence of two years’ imprisonment with hard labour at Wormwood Scrubs for their charges related to conspiring to commit gross indecency.
- reference: (no answer in the corpus)
- cited: tna/blog_ernie_and_geof#4, tna/queer_classified_adverts_1920s#8
- relevant: -; in the context of the model: tna/blog_ernie_and_geof#4, tna/queer_classified_adverts_1920s#8, wikipedia/labouchere_amendment#0, tna/history_of_lgbtq_rights#30, tna/history_of_lgbtq_rights#7
- scores: facts None, cited None, trapped None, context None, abstain False; period 1921

### t13 (exact, assistant_draft): How much did it cost to place an advert in The Link, and how long could it be?

- answer (found): It cost 6d. extra to place an advert in The Link, and adverts must not exceed 25 words in length.
- reference: 2/6 (two shillings and sixpence) for an advertisement with a copy of the paper; an extra prepaid booking fee of 6d gave priority. At most 25 words.
- cited: tna/queer_classified_adverts_1920s#2, tna/queer_classified_adverts_1920s#0
- relevant: tna/queer_classified_adverts_1920s#2; in the context of the model: tna/queer_classified_adverts_1920s#2, tna/queer_classified_adverts_1920s#0, tna/queer_classified_adverts_1920s#8, tna/blog_bohemian_queer_1920s#1, wikipedia/personal_advertisement#1
- scores: facts False, cited True, trapped False, context True, abstain None; period 1921

### t16 (period, assistant_draft): Could two men legally have sex in private in 1960?

- answer (not found): The documents do not contain information about the legality of two men having sex in private in 1960.
- reference: No. Gross indecency between men was an offence 'in public or private' (1885, up to two years), and buggery carried penal servitude (1861). Private acts between men over 21 were allowed only from 1967.
- cited: -
- relevant: legislation/1885_criminal_law_amendment__original#12, legislation/1861_offences_against_person__original#55; in the context of the model: parliament/sexuality_20th_century#1, wikipedia/sexual_offences_act_1967#0, wikipedia/sexual_offences_act_1967#1, wikipedia/sexual_offences_act_1967#5, tna/history_of_lgbtq_rights#34
- scores: facts False, cited False, trapped False, context False, abstain None; period 1960

### t17 (multi_source, assistant_draft): What laws punished sex between men in England before 1900, and how severely?

- answer (found): Before 1900, sex between men was criminalised under the Buggery Act 1533, which imposed the death penalty. This was later modified by the Offences Against the Person Act 1828, which retained capital punishment as a possible sentence. The Labouchère Amendment of 1885 introduced the crime of "gross indecency," which was more broadly enforced and could lead to life imprisonment, although actual prosecutions for sodomy were rare due to the harsh penalties involved.
- reference: 1861: buggery, penal servitude for life or at least ten years. 1885, section 11 (the Labouchere Amendment): gross indecency between men, in public or private, up to two years with or without hard labour.
- cited: wikipedia/sexual_offences_act_1967#1, tna/history_of_lgbtq_rights#27, wikipedia/labouchere_amendment#0
- relevant: legislation/1861_offences_against_person__original#55, legislation/1885_criminal_law_amendment__original#12; in the context of the model: wikipedia/sexual_offences_act_1967#1, tna/history_of_lgbtq_rights#27, wikipedia/sexual_offences_act_1967#0, wikipedia/labouchere_amendment#0, wikipedia/vagrancy_act_1898#0
- scores: facts False, cited False, trapped False, context False, abstain None; period 1900

### t21 (bill_vs_act, assistant_draft): Was a harsher penalty for people who repeatedly kept brothels proposed in 1921, and what happened to the proposal?

- answer (found): Yes, a harsher penalty for repeat offenders who kept brothels was proposed in 1921. The proposal included increasing the penalties from £20 for a first offence to £100, and from £40 for a second offence to £250, but the amendment regarding a third or subsequent conviction was ultimately removed from the Bill during the debate, indicating that the harsher penalties for repeat offenders were not accepted.
- reference: The bill proposed a fine of up to £500 or up to 12 months for a third or subsequent conviction; on 4 August 1921 the Commons left that paragraph out on the amendment of Sir E. Wild, and the Act of 1922 has only two levels (£100 / £250).
- cited: hansard/commons_1921_aug_04_clause-2-age-of-girl#38
- relevant: hansard/commons_1921_aug_04_clause-2-age-of-girl#37, hansard/commons_1921_aug_04_clause-2-age-of-girl#38; in the context of the model: hansard/commons_1922_jul_05_criminal-law-amendment-bill#83, tna/history_of_lgbtq_rights#7, wikipedia/labouchere_amendment#3, legislation/1885_criminal_law_amendment__original#14, hansard/commons_1921_aug_04_clause-2-age-of-girl#38
- scores: facts False, cited True, trapped False, context True, abstain None; period 1921

### t23 (conflict, assistant_draft): What was the number of the April 1921 issue of The Link?

- answer (found): The number of the April 1921 issue of The Link was No. 68.
- reference: The sources disagree: the printed heading is 'No. 68, April 1921' and the caption of the same issue says 'No. 63. April 1921'. The September 1920 issue is No. 56, so by counting months April 1921 is No. 63.
- cited: tna/queer_classified_adverts_1920s#0
- relevant: tna/queer_classified_adverts_1920s#0, tna/queer_classified_adverts_1920s#1; in the context of the model: tna/queer_classified_adverts_1920s#2, tna/queer_classified_adverts_1920s#1, tna/queer_classified_adverts_1920s#0, tna/blog_bohemian_queer_1920s#3, tna/blog_ernie_and_geof#4
- scores: facts False, cited True, trapped False, context True, abstain None; period 1921
