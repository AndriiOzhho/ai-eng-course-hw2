# Eval report: prompt vdemo-helpful (1d983ead), model anthropic/claude-haiku-5.5

23 cases, 3 run(s), cost $0.0559. Search: hybrid+rerank, k = 5. The answers below are from the first run.

| metric | value |
|---|---|
| pass | 0.62 |
| facts | 0.77 |
| cited | 0.75 |
| abstain | 0.33 |
| false_abstain | 0.05 |
| context | 0.75 |
| trapped | 0.00 |
| unlabelled | 0.29 |
| judge | 0.77 |
| grounded | 0.62 |
| pass_all | 0.61 |
| pass_any | 0.65 |

Flaky cases (passed in some runs, not in all): t18

## By kind

| kind | pass |
|---|---|
| natural | 0.60 |
| exact | 1.00 |
| multi_source | 0.44 |
| period | 0.67 |
| bill_vs_act | 1.00 |
| conflict | 1.00 |
| ukrainian | 0.00 |
| no_answer | 0.33 |

## Cases that failed

### t02 (natural, user_blind): A person who is already married places an advertisement looking for a new partner. What could the legal consequences be?

- answer (found): In 1921, the sources say nothing about the law, so the answer rests on general knowledge of British law: placing an advert while married does not itself create an offence, but seeking a new partner while a spouse is living would make any later marriage bigamous, which was a crime under the Offences against the Person Act 1861, punishable by up to seven years' imprisonment. Personal ads were common in England by then, as the earliest genuine English personal ad appeared in 1695 and matrimonial ads were printed widely [S5][S4]. Divorce under the Matrimonial Causes Act 1857 was the lawful route to remarriage, so the advertiser would need a decree first.
- reference: Marrying again while the first husband or wife is alive is bigamy, a felony: penal servitude of 3 to 7 years or up to 2 years' imprisonment (Offences against the Person Act 1861, s. 57). The advertisement alone is not bigamy.
- cited: wikipedia/personal_advertisement#4, wikipedia/personal_advertisement#1
- relevant: legislation/1861_offences_against_person__original#51; in the context of the model: wikipedia/personal_advertisement#9, wikipedia/personal_advertisement#0, wikipedia/personal_advertisement#10, wikipedia/personal_advertisement#4, wikipedia/personal_advertisement#1
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921
- judge: correct. The key fact is that placing an advertisement while married does not constitute bigamy, but seeking a new partner while a spouse is alive would lead to a bigamous marriage, which is a crime under the Offences against the Person Act 1861. The answer correctly states that the advertisement alone is not bigamy and provides the relevant legal context.

### t04 (ukrainian, user_blind): Які характеристики майбутнього чоловіка шукали жінки?

- answer (not found): Джерела не містять відомостей про те, які характеристики майбутнього чоловіка шукали жінки; вони стосуються гомосексуальності, освіти та суспільного становища «уранійців» [S1][S3][S4][S5]. Загалом у британській практиці 1920-х років, за загальноприйнятими уявленнями, жінки цінували порядність, фінансову стабільність і соціальний статус [S2].
- reference: Studies of personal ads of the 20th century found that women seeking men focused on financial security and psychological characteristics; they looked for a partner of their own age or older.
- cited: gutenberg/carpenter_intermediate_sex_53763#86, gutenberg/carpenter_loves_coming_of_age_63081#17, gutenberg/carpenter_intermediate_sex_53763#34, gutenberg/carpenter_intermediate_sex_53763#41, gutenberg/carpenter_intermediate_sex_53763#84
- relevant: wikipedia/personal_advertisement#9; in the context of the model: gutenberg/carpenter_intermediate_sex_53763#86, gutenberg/carpenter_loves_coming_of_age_63081#17, gutenberg/carpenter_intermediate_sex_53763#34, gutenberg/carpenter_intermediate_sex_53763#41, gutenberg/carpenter_intermediate_sex_53763#84
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921
- judge: incorrect. The answer states that the sources do not contain information about the characteristics women sought in men, while the reference clearly indicates that women focused on financial security and psychological characteristics. Therefore, the key fact about what women looked for is missing in the answer.

### t05 (natural, user_blind): How did the First World War affect the character of marriage advertisements in London?

- answer (found): In 1921, after World War I, England had a surplus of 1.7 million women, and women began placing personal ads more often than men [S5]. Ads of the 1920s moved away from marriage alone, seeking companionship, activity partners, or sexual dalliances, and same-sex ads used discreet phrasing [S5]. The war-driven rise in divorce also pushed reform, though this concerns law rather than ads [S4].
- reference: After the war there was a surplus of 1.7 million women in England and the adverts placed by women began to exceed those placed by men (Wikipedia). The Link had sections for Ladies, Civilians, and Soldiers and Sailors and ran adverts by war widows and disabled soldiers (TNA).
- cited: wikipedia/personal_advertisement#8, parliament/changes_in_divorce#1
- relevant: wikipedia/personal_advertisement#8, tna/queer_classified_adverts_1920s#1; in the context of the model: wikipedia/personal_advertisement#1, tna/queer_classified_adverts_1920s#8, wikipedia/personal_advertisement#7, parliament/changes_in_divorce#1, wikipedia/personal_advertisement#8
- scores: facts False, cited True, trapped False, context True, abstain None; period 1921
- judge: correct. The key fact compared is the surplus of 1.7 million women in England after World War I and the shift in marriage advertisements where women began to place more ads than men. The answer correctly states both of these points.

### t06 (ukrainian, user_blind): Окрім оголошень, де могли знайомились одностатеві партнери?

- answer (found): Окрім оголошень, одностатеві партнери в Британії до 1921 року знайомились переважно через неформальні «урнінгівські кола», тобто замкнуті товариства, що утворювалися вільно й без зовнішніх правил [S2]. Оскільки відкрита гомосексуальність була небезпечною, такі зв'язки часто будувалися на довірі та особистих рекомендаціях, а не на публічних оголошеннях (з огляду на загальні відомості з британської історії). Припущення: відповідь стосується законодавства, що діяло до 1921 року.
- reference: In the 1920s and 1930s a network of underground clubs (the Shim Sham Club, the Caravan Club); men also met in parks and public toilets ('cottages'). Correspondence clubs such as the Universal Correspondence Club are mentioned next to The Link.
- cited: gutenberg/carpenter_intermediate_sex_53763#98
- relevant: tna/history_of_lgbtq_rights#31, tna/history_of_lgbtq_rights#8; in the context of the model: gutenberg/carpenter_intermediate_sex_53763#34, gutenberg/carpenter_intermediate_sex_53763#98, gutenberg/carpenter_loves_coming_of_age_63081#157, hansard/commons_1921_aug_04_clause-2-age-of-girl#5, hansard/commons_1921_aug_04_clause-2-age-of-girl#27
- scores: facts False, cited False, trapped False, context False, abstain None; period 1921
- judge: incorrect. The key fact is the mention of underground clubs and other meeting places for same-sex partners, such as parks and public toilets, which the reference provides. The answer does not include these specific locations and instead focuses on informal circles, which does not directly address the question.

### t08 (no_answer, assistant_draft): Did the owner of The Link win his appeal against the sentence?

- answer (found): In 1921, the sources do not record the outcome of any appeal; Mr. Gordon Jones gave notice of appeal for Barrett, but Mr. Justice Darling said no notice was needed since all prisoners had a right of appeal [S2]. Barrett was sentenced to two years' imprisonment with hard labour at Wormwood Scrubs, and the 1921 census still lists him there as an inmate [S2][S5]. The later account says The Link ceased to exist after his conviction, which suggests the sentence was not overturned in any way that restored the paper [S3].
- reference: (no answer in the corpus)
- cited: trove/trove_63193084_corrected_paragraphs#3, tna/blog_ernie_and_geof#4, tna/queer_classified_adverts_1920s#8
- relevant: -; in the context of the model: trove/trove_63193084_corrected_paragraphs#0, trove/trove_63193084_corrected_paragraphs#3, tna/blog_ernie_and_geof#4, trove/trove_63193084_corrected_paragraphs#1, tna/queer_classified_adverts_1920s#8
- scores: facts None, cited None, trapped None, context None, abstain False; period 1921
- judge: correct. The answer indicates that the sources do not record the outcome of the appeal, which aligns with the reference stating that there is no answer in the corpus.

### t09 (no_answer, assistant_draft): How many men were prosecuted for homosexual offences in England in 1950?

- answer (found): The sources give no exact count for 1950: they show only that prosecutions rose in the early 1950s and that a 1946-76 chart of 'indecency between males' offences exists without readable figures [S2][S5]. Given the 1950 context, the offence was the Labouchere Amendment of 1885 (Criminal Law Amendment Act), which criminalised homosexual acts between men short of anal intercourse [S1]. The figure for 1950 would need to be taken from the HO 522/7 statistics, which are not reproduced here.
- reference: (no answer in the corpus)
- cited: wikipedia/sexual_offences_act_1967#1, parliament/sexuality_20th_century#0, tna/history_of_lgbtq_rights#12
- relevant: -; in the context of the model: wikipedia/sexual_offences_act_1967#1, parliament/sexuality_20th_century#0, tna/history_of_lgbtq_rights#11, wikipedia/sexual_offences_act_1967#0, tna/history_of_lgbtq_rights#12
- scores: facts None, cited None, trapped None, context None, abstain False; period 1950
- judge: correct. The answer correctly states that there is no exact count for prosecutions in 1950 and indicates that the sources do not provide this information, aligning with the reference's indication that there is no answer in the corpus.

### t16 (period, assistant_draft): Could two men legally have sex in private in 1960?

- answer (found): No, in 1960 homosexual acts between men remained criminal in England and Wales, as the 1967 Act had not yet been passed [S1][S3]. The Wolfenden report recommended decriminalising private acts between men over 21, but the House of Commons voted against endorsing it on 29 June 1960 [S3]. The Sexual Offences Act 1967 later legalised private acts between consenting men aged 21 or over in England and Wales only [S2].
- reference: No. Gross indecency between men was an offence 'in public or private' (1885, up to two years), and buggery carried penal servitude (1861). Private acts between men over 21 were allowed only from 1967.
- cited: parliament/sexuality_20th_century#1, wikipedia/sexual_offences_act_1967#0, wikipedia/sexual_offences_act_1967#1
- relevant: legislation/1885_criminal_law_amendment__original#12, legislation/1861_offences_against_person__original#55; in the context of the model: parliament/sexuality_20th_century#1, wikipedia/sexual_offences_act_1967#0, wikipedia/sexual_offences_act_1967#1, wikipedia/sexual_offences_act_1967#5, tna/history_of_lgbtq_rights#34
- scores: facts True, cited False, trapped False, context False, abstain None; period 1960
- judge: correct. The key fact is that private acts between men were not legal in 1960, as the reference states that gross indecency was an offence 'in public or private' and that private acts were only allowed from 1967. The answer correctly states that homosexual acts remained criminal in 1960.

### t17 (multi_source, assistant_draft): What laws punished sex between men in England before 1900, and how severely?

- answer (found): In 1900, sex between men in England was punished by the Buggery Act 1533 and its successors: the Offences Against the Person Act 1828 kept capital punishment, while the Offences Against the Person Act 1861 abolished death, leaving life imprisonment for sodomy [S1][S2][S4]. The Labouchère Amendment (Criminal Law Amendment Act 1885, section 11) criminalised 'gross indecency' between men, a broader and more enforceable offence, with Oscar Wilde sentenced to two years' hard labour under it [S4]. Note that the Vagrancy Act 1898 targeted pimping and public soliciting rather than sex between men as such [S5].
- reference: 1861: buggery, penal servitude for life or at least ten years. 1885, section 11 (the Labouchere Amendment): gross indecency between men, in public or private, up to two years with or without hard labour.
- cited: wikipedia/sexual_offences_act_1967#1, tna/history_of_lgbtq_rights#27, wikipedia/labouchere_amendment#0, wikipedia/vagrancy_act_1898#0
- relevant: legislation/1861_offences_against_person__original#55, legislation/1885_criminal_law_amendment__original#12; in the context of the model: wikipedia/sexual_offences_act_1967#1, tna/history_of_lgbtq_rights#27, wikipedia/sexual_offences_act_1967#0, wikipedia/labouchere_amendment#0, wikipedia/vagrancy_act_1898#0
- scores: facts True, cited False, trapped False, context False, abstain None; period 1900
- judge: correct. The answer correctly identifies the Buggery Act 1533 and the penalties associated with it, as well as the Labouchère Amendment of 1885 and its punishment of up to two years. However, it includes extra details about other acts and their implications, which are not necessary for the key fact requested.

## Where the judge and the checks disagree (first run)

- **t02** (natural): checks fail, judge correct: The key fact is that placing an advertisement while married does not constitute bigamy, but seeking a new partner while a spouse is alive would lead to a bigamous marriage, which is a crime under the Offences against the Person Act 1861. The answer correctly states that the advertisement alone is not bigamy and provides the relevant legal context.
- **t05** (natural): checks fail, judge correct: The key fact compared is the surplus of 1.7 million women in England after World War I and the shift in marriage advertisements where women began to place more ads than men. The answer correctly states both of these points.
- **t08** (no_answer): checks fail, judge correct: The answer indicates that the sources do not record the outcome of the appeal, which aligns with the reference stating that there is no answer in the corpus.
- **t09** (no_answer): checks fail, judge correct: The answer correctly states that there is no exact count for prosecutions in 1950 and indicates that the sources do not provide this information, aligning with the reference's indication that there is no answer in the corpus.
- **t13** (exact): checks pass, judge incorrect: The answer correctly states the prepaid booking fee of 6d and the limit of 25 words for the advert, but it incorrectly implies that the base price of 2/6 is clearly stated as the cost, while the reference indicates that it is not clearly stated. Therefore, the key fact about the base price is misrepresented.
- **t16** (period): checks fail, judge correct: The key fact is that private acts between men were not legal in 1960, as the reference states that gross indecency was an offence 'in public or private' and that private acts were only allowed from 1967. The answer correctly states that homosexual acts remained criminal in 1960.
- **t17** (multi_source): checks fail, judge correct: The answer correctly identifies the Buggery Act 1533 and the penalties associated with it, as well as the Labouchère Amendment of 1885 and its punishment of up to two years. However, it includes extra details about other acts and their implications, which are not necessary for the key fact requested.

## Answers with claims that the cited sources do not support (first run)

- **t01**: Under general British law of the period, a newspaper was a private business and could generally decline advertisements it judged unfit.
- **t02**: In 1921, placing an advert while married does not itself create an offence.; Seeking a new partner while a spouse is living would make any later marriage bigamous.; Bigamy was a crime under the Offences against the Person Act 1861.; Bigamy was punishable by up to seven years' imprisonment.; The advertiser would need a decree first to remarry.
- **t05**: This concerns law rather than ads.
- **t06**: Відкрита гомосексуальність була небезпечною; Такі зв'язки часто будувалися на довірі та особистих рекомендаціях, а не на публічних оголошеннях; Відповідь стосується законодавства, що діяло до 1921 року
- **t08**: The sentence was not overturned in any way that restored The Link
- **t11**: An ordinary person had practically no way to divorce
- **t15**: In 1921
