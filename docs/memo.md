# Memo: Dubai sales territories

*Fictional company. Real health facilities (clinics, pharmacies, opticians, hospitals and more) and communities. There is no staff data, so the real size of each facility is not known. Potential comes from the type of facility and size weights that are our own assumptions. It is not sales.*

**Recommendation: move five areas.** Rep C has 2.3 times the potential of Rep B: 267 points against 114. An even share would be 167.

| Area | Move | Points | Facilities | When |
| --- | --- | ---: | ---: | --- |
| Umm Suqeim Second | Rep C to Rep B | 17 | 58 | any time |
| Umm Suqeim Third | Rep C to Rep B | 13 | 39 | after Umm Suqeim Second |
| Al Safouh First | Rep C to Rep B | 3 | 21 | after Umm Suqeim Third |
| Al Barsha First | Rep C to Rep B | 27 | 172 | after Al Safouh First |
| Al Barsha South Third | Rep C to Rep B | 14 | 38 | any time |

**What you get.** The gap between the team's highest and lowest rep falls by 63%, from 91% of an even share to 34%. Today that is Rep C and Rep B. After the moves it is Rep C with 194 points and Rep E with 138. The richest territory would have 1.4 times the potential of the poorest. With the other estimates we tried, the same moves cut the gap by 38% to 66%.

**What it costs.** 328 health facilities get a new rep, 7% of the total. Rep B goes from 526 facilities to 854 and Rep C goes from 1,317 facilities to 989. The average distance from a rep's home to a facility goes from 7.0 to 6.5 km.

**Why stop there.** We wrote a rule down first: stop when one more move would remove less than 5% of today's gap. The solver proved that six moves can't remove more than that. The rule looks only one move ahead. Going to eight moves would cut the gap to 18%, for 119 more facilities.

**A lighter option.** By smallest change we mean the fewest areas. If you would rather move fewer facilities, seven areas with 200 facilities bring the gap to 35%, almost the same as 34%.

**Or choose even workloads.** The five moves leave Rep C with 31% more facilities than average. If every rep must be within 25%, it takes at least seven moves. The solver showed that six can't do it. The best seven moves we found give 402 facilities a new rep and leave a gap of 34.0%. They are the five moves above plus two more. With eight moves and 448 facilities the gap is 27.4%. Neither is proven to be the best for that many moves. Among the plans we sampled that keep every rep within 25%, the seven-move plan is less fair than 5% and the eight-move plan than 2%. (Added after the results were known.)

**Does it hold up?** We made our estimates wrong by 10% to 30% at random. The moves still made this plan fairer in at least 98% of the made-up cases, and 92% across all three plans we tried. With every kind of error at once, at 50%, it was 87%. If a rep leaves or joins, plan again.

**Is today's plan unfair?** Equal numbers aren't enough to tell. Give six reps about the same number of health facilities, each within 15% of the average. The typical plan we sampled then has a gap of 24% in the number of facilities, but 53% in potential. With the other weights we tried, the gap in potential is 47% to 82%. (Added after the results were known. The sampling leans towards some plans, mostly ones with compact territories. So "typical" means typical of the plans this method draws, not of all possible plans.)

How today's plan ranks depends on what you would accept.

- If uneven workloads are fine (up to 85% from average), it is less fair than only 1% of the plans we sampled.
- If every rep should be within 25% of the average number of facilities, it is less fair than 96% of them. Today's plan breaks that rule, so it could never be in that group. After these moves it would still break it: Rep C would be 31% away from the average.

**Before you decide**

- Check the areas with the reps. We don't know who has strong relationships there.
- Agree how open deals, contracts and commission pass over. None of that is in these numbers.
- Replace our estimates with your own sales or account data if you have it.
- This shows the plan would be fairer. It does not show it would sell more.
