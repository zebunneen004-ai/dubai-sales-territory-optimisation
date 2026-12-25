# Similar work

Looked at on 25 December 2026. No code was copied. "Says" means it is the project's own claim and we did not test it.

| Work | What it does | What is different here |
|---|---|---|
| [GerryChain](https://github.com/mggg/GerryChain) | The library we use. Samples many election maps under set rules | We use it for sales reps |
| [Recombination: a family of Markov chains for redistricting](https://arxiv.org/pdf/1911.05725) | Describes ReCom, and says it gives more compact maps than changing one area at a time | We say that lean plainly, and check it on small maps |
| [Parameter effects in ReCom ensembles](https://arxiv.org/pdf/2505.21326) | Shows that the settings change the sample | We found the same: one cutting rule moves a rank by 7 points |
| [Integer programming for sales territory alignment](https://www.kellogg.northwestern.edu/academics-research/research/detail/1976/integer-programming-models-for-sales-territory-alignment-to-maximize) (1976) | Finds the most profitable split | The best-plan side of this problem is decades old. We don't claim it |
| [Pfizer territory project](https://github.com/MathysBgh/Pfizer_Sales_Territory_Optimization) | A student project. Balances distance, workload and disruption, and charts the trade-off | We also keep territories connected and compare with sampled plans |
| [Pfizer territory project, CentraleSupélec](https://github.com/rricc22/Pfizer-Territory-Optimization) | A student project on 22 areas and 4 reps, with a paid solver | We use a free solver and real UAE places |
| [Sales territory optimization](https://github.com/jj-mudgal/sales-territory-optimization) | Groups accounts with K-means, then balances them. Power BI dashboard | We start from the plan a company already has |
| [b2b-territory-optimization](https://pypi.org/project/b2b-territory-optimization/) | Says it splits accounts greedily to balance potential and workload | No map or connection rule in its description |
| Salesforce Maps, Varicent, Xactly | Paid tools. Salesforce says its planner can balance workload and keep territories in one piece. Varicent and Xactly describe territory, quota and capacity planning | Far more complete products. We did not find them ranking a plan against sampled alternatives, but we only read public pages |
| Fullcast | Paid tool. We found nothing detailed enough to describe | |

**What ours adds:** a rank against thousands of other plans, applied to sales territories. We haven't seen that done. We may have missed it.
