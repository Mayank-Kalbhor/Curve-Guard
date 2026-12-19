# Deployment Planner

Run .\.venv\Scripts\python.exe -m backend.atlas_report from the project root. Compare outputs/release/planner/optimization.json with deployment.txt and recommendations.csv. In Planner edit INR costs and conditions, then optimize again. All prices and utilities are illustrative.

Each site can defer, receive signs, reflectors and GPS only (T1), outdoor radar and dynamic lights (T2), or AI camera tracking with radar backup and incident/SOS review (T3). T1 has no continuous detection. Active tiers require power and servicing. T3 also requires connectivity and excludes explicitly unavailable infrastructure. Confirm unknown infrastructure before selection. API overrides can set conditions per candidate.

The optimizer considers up to 100 prioritized sites. For each, utility starts from 10 plus screening score. T1 multiplies by 0.46. T2 uses 0.82 for score ≥22 or verified traffic ≥5,000, otherwise 0.42. T3 starts at 0.75, adds 0.22 for score ≥38, 0.25 for evidence needs and 0.12 for high traffic, subtracting 0.20 for harsh conditions and 0.18 for tamper risk. Deferral earns zero. These are planning preferences without measured safety outcomes.

Sparse multiple-choice knapsack maximizes summed rounded utility under the budget. Each step adds one option per site and discards partial plans dominated by cheaper plans. The preferred individual tier may differ from the funded tier. Cost equals installation plus annual service times years plus protection. The three-year example assumes power, connectivity and infrastructure. Eight passive sites at ₹20,500 and four radar sites at ₹105,500 total ₹586,000.

Obtain quotations and professional road engineering review. Validate sight lines, approach speeds, braking margins, power, weather, outdoor sensor ratings, mounting, secure communications and maintenance access. Hobby IR devices lack highway validation.
