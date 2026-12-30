<!-- Plan version 2.1 of 29 December 2026, converted from the .docx without its figures. It is not edited; changes are recorded in amendments.md. -->

**OutageBound**

Loss allowances per tenant for agent-requested changes in shared zero-trust 6G radio networks

Research plan and implementation plan, version 2.1. 29 December 2026. Replaces version 2 of the same day. Version 1 of 26 December 2026 used the working name BlastLedger.

> **Status.** A plan, with one small pilot and three checks on pilot data behind it. Their numbers are in Section 4 and each is labelled with the data it came from. Everything else in this document is a design target. Version 2.1 applies an independent technical review of version 2; Section 2.2 lists every change. The name OutageBound is confirmed. The other settings in Section 14 are defaults until confirmed.

# Summary

- **What this is.** The plan for one method paper on agentic AI security in zero-trust 6G, and for the work needed to build it from public material only.

- **The method in four sentences.** Tenants share a radio network, and each tenant's LLM agent asks for changes such as putting a cell to sleep. A gate with fixed rules predicts the state the network would be in and counts, for each tenant and group of tenants, the users who would lose service because of their changes: it puts their cells back in the model and sees who is rescued. Each tenant has an allowance of lost users in two accounts, one for other tenants' users and one for its own, and a balance over time. The gate adds a safety margin, calibrated so that the chance of any limit-breaking request on a fixed menu getting through is at most 5 in 100.

- **Evidence so far.** In a pilot on a 7-cell model, some limit-breaking setting could have passed the gate in 14 of 300 test windows (4.7 in 100, against a target of 5). A limit was in fact broken in 3 of 300. Honest agents kept 87 in 100 of the best safe energy saving. A taken-over small tenant stayed inside its budget in 1,198 of 1,200 cases, where a global cap alone let it reach 9 times its budget.

- **What version 2.1 corrects.** Three properties stated in version 2 were wrong for two accounts. Two algorithm steps did not match the promises made for them. Two published overlaps were understated. All are corrected here, and the two accounts are now defined so that a lost user never changes account.

- **Unfavourable facts, stated up front.** (1) Every part of the method has a published relative, including the online margin used at larger sizes. (2) Limits on groups of tenants never changed a decision in the pilot model, with one account or two: single-tenant limits gave the same answer in all 45,832 states examined. (3) Load shedding kept only 24 in 100 of its benefit in the pilot. Two accounts lift it to 92 in 100, but so far only with exact knowledge of loss. (4) All evidence comes from one home-made model.

- **What it needs.** Public specifications, one public dataset, open simulators, open-weight models of 7 to 8 billion parameters on Colab, and one optional paid API check capped at 5 US dollars. No testbed and nothing from the XTRUST-6G team.

- **Where it stops.** Section 9 sets seven gates with pass marks fixed in advance. If the calibrated gate does not hold in a second simulator after the listed routes are tried, the work stops. It is not turned into an audit or evaluation paper.

**Part A. Research plan**

# 1. The problem in plain words

O-RAN is the open design for the radio access network. In it, control programs called rApps change radio settings over minutes, through a controller that sits above the base stations. Recent designs put agents built on large language models (LLMs) in that role. A shared network has several tenants: operators, private networks or neutral-host customers, each owning some cells and each running its own agents.

Zero trust means that no request is trusted because of where it comes from. Every request is checked, every time, by a policy decision point, and a policy enforcement point in the path lets it through or blocks it \[23\]. An LLM agent is a hard subject for zero trust. What it asks for depends on the text it reads, so text planted in a ticket, a note or a neighbour's message can steer it while its identity and its permissions stay valid.

The question this paper answers is narrow. When a tenant's agent is taken over, how many users can it cut off, on its own network and on other tenants' networks? Can that number be fixed in advance, per tenant, and enforced before each change, without stopping the useful work that honest agents do?

A global cap on total loss does not answer it. Under a cap, the first tenant to ask can spend the whole cap, so a small tenant can do as much damage as a large one. Fixed permissions do not answer it either, because the same change is harmless at night and harmful in a crowd.

**Where the idea comes from.** XTRUST-6G \[24\] is a Horizon Europe project in which the University of Portsmouth is a partner. It builds zero trust for 6G around a risk-based policy engine, micro-segmentation to limit damage, and certification of O-RAN applications. Its public pages treat AI as a tool for detection. They do not treat LLM agents as subjects whose changes must be limited. This paper adds that piece: a number per tenant for the damage an admitted agent can do, enforced where the network accepts changes. Nothing in this plan depends on the project's data, testbed or team.

# 2. What changed

## 2.1 From plan v1 to version 2

An independent review of plan v1 found real defects, and all of its numbers were reproduced. The table lists each defect and the change made.

| **Defect in plan v1**                                                                                                                              | **Change**                                                                                                                                 |
|----------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------|
| The main proof bounded a price, not real loss. A tenant with a budget of 1 could add 11 lost users.                                                | The limit is on real lost users. Loss is counted on the same users before and after, and the promise is checked against true loss.         |
| Charging each change its worst case in advance was too strict. It admitted 8 of 64 toy states where 27 were safe, and nothing at all in the pilot. | No advance price. The gate checks the state the network would be in, with the current load.                                                |
| A change could have a local price of zero and still cause loss far away through load.                                                              | Loss is counted over the whole network state, so remote effects are seen.                                                                  |
| Requests admitted in parallel could break the global cap.                                                                                          | Requests are handled one at a time, in a fixed order, each checked on the state it would produce.                                          |
| The path back to a safe state was not always safe.                                                                                                 | A full return to the baseline is always allowed. A partial restore is checked like any change, and changes that no longer fit are evicted. |
| One claim about repeated tries was wrong.                                                                                                          | The promise is stated once per window, over a fixed menu of everything that can be asked in that window.                                   |
| The planned workload was about 24 billion combinations.                                                                                            | Work is staged by network size.                                                                                                            |
| Two close papers were missed.                                                                                                                      | Section 3 lists them and the rest of the field.                                                                                            |

## 2.2 From version 2 to version 2.1

An independent technical review of version 2 came with a notebook of checks. All nine of its code cells were re-run and reproduce. The table lists every change it led to. The last row lists what was not adopted.

| **Change**                                                                                                                                                                                                                                                                                            | **Where**                                |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------|
| The two accounts are decided by who can rescue the user, not by the group being tested. A lost user no longer changes account when the group grows.                                                                                                                                                   | 7.3, equations (3) to (5)                |
| The check of every group is the reference at 7 cells. The ledger is a shortcut that is never looser. It is exact only when each lost user has one rescue group.                                                                                                                                       | 7.4, P2, gate G2, Figure 3(d)            |
| The claim that single-tenant limits are enough is restated with its exact condition.                                                                                                                                                                                                                  | 7.8, P3                                  |
| The claim about honest tenants' budgets now holds for one honest tenant at a time. The total is measured.                                                                                                                                                                                             | 7.8, P5; attacker E4                     |
| One bank of user placements per window, reused for every request, retry, counter-offer and eviction. Version 2 drew again on each request, which gave an attacker a second chance.                                                                                                                    | 7.5, Algorithms 1 to 3                   |
| The margin sits on a fixed grid whose last step means baseline only. Ties and short calibration samples are handled.                                                                                                                                                                                  | 7.5, equations (11) to (13), Algorithm 2 |
| A count that is zero by construction gets no margin floor.                                                                                                                                                                                                                                            | 7.5                                      |
| The 5 in 100 statement is reworded to what is proved.                                                                                                                                                                                                                                                 | 3.3, equation (13)                       |
| The online margin is an upper bound, not a rate that settles at 5 in 100. The update is one-sided, with a safe fallback.                                                                                                                                                                              | 7.5, equations (14) and (15), P4         |
| Debits are reserved before a change is applied. Receipts follow a fixed rule.                                                                                                                                                                                                                         | 7.6, Algorithms 1 and 3                  |
| The bound over time is stated for charged loss. True loss is measured against it.                                                                                                                                                                                                                     | 7.6, equation (17), P5, RQ5              |
| A counter-offer no longer tries a shorter lease, which cannot fix a state that fails now.                                                                                                                                                                                                             | 7.7, Algorithm 1                         |
| Eviction has a fixed rule for the case where only a group limit fails.                                                                                                                                                                                                                                | Algorithm 3, P6                          |
| What is held fixed across paired runs is written down. Home is called a stand-in for subscription.                                                                                                                                                                                                    | 7.1                                      |
| Two counts are reported: users any part of a group could rescue, and users rescued when the whole group is restored at once.                                                                                                                                                                          | 7.2, 8.6                                 |
| OpenTwin and the Irreversibility Budget are described correctly. ORACLE, TACIT, a 2024 paper on harm control, a 2018 paper on cell switching and two ETSI documents are added.                                                                                                                        | 3.1, 3.2, 3.6, 6.4, references           |
| The pricing comparator now uses the same twin and the same current state.                                                                                                                                                                                                                             | 8.3                                      |
| Pass marks have two outcomes with fixed readings. Cases are grouped by window. Sleep and shedding are tested separately.                                                                                                                                                                              | 5, 8.7, gate G7                          |
| Test windows are built in notebook 10, not notebook 01. The menu is fixed at 288 settings. Request limit, lease meaning and group size are fixed in notebook 00.                                                                                                                                      | 8.2, 12                                  |
| The 7-cell menu promise is not carried to 19 and 37 cells. Timing moves to gate G5. Tenants left out as distant are audited.                                                                                                                                                                          | RQ6, G5, 7.4                             |
| Agents are compared in three arms with the same chance to act. The cache key is widened. The call budget includes the locked run.                                                                                                                                                                     | 8.5, 12, 13.3                            |
| Gate G1's sanity check is replaced. Gate G4's held-out days are protected.                                                                                                                                                                                                                            | 9                                        |
| The evidence figure no longer puts a calibrated result beside an exact one.                                                                                                                                                                                                                           | Figure 1                                 |
| The self-rating is replaced by the results that would disprove the claim. "It is tested" becomes "it will be tested".                                                                                                                                                                                 | 10, 3.3                                  |
| A third check on pilot data, with two accounts, is added.                                                                                                                                                                                                                                             | 4.4                                      |
| **Not adopted.** A new title with 6G as motivation only: the brief is zero-trust 6G, and the title is settled at the manuscript stage. A separate project credential: the standard workflow already keeps secrets out of the repository. One balance per group as the main ledger: kept as a variant. | Variant in 8.3                           |

# 3. Overlap with published work

This section is the disclosure made before anything is built. It rests on a literature review and novelty check completed on 28 December 2026, on the review of version 2, and on pages opened for this plan. The check is targeted. It cannot establish priority. The reference list marks each source as opened or as seen in search results only.

## 3.1 The closest work

| **Work**                                 | **What it does**                                                                                                                                                                                                                                                                                                                                              | **What it lacks for this problem**                                                                                                                                                                       |
|------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Irreversibility Budget \[1\]             | A trusted runtime keeps risk accounts per agent, workflow and tenant. Each effect is charged a price before it commits and is refused if an account would overdraw. Prices are calibrated offline against losses that happened and are raised when a dependency between effects is detected. Tested against colluding agents in a simulated purchasing fleet. | The charge is still a price per effect, not the loss measured on the current state. The authors name pricing that follows dependencies as their main open problem. No network, no counterfactual count.  |
| OpenTwin \[2\]                           | A digital twin of an O-RAN network with a calibrated gate. An action is admitted only when its predicted outcome range is safe. Its Theorem 3 bounds the long-run average of false approvals under an online update. A gated energy-saving app keeps roughly 40 in 100 of the saving possible with perfect foresight.                                         | One operator. No tenants, no budgets, no attacker who chooses the worst request from a menu. The online margin of Section 7.5 gives the same kind of promise as its Theorem 3 and is not claimed as new. |
| xTRUCE \[3\]                             | An arbiter for clashing proposals from LLM-driven xApps. It settles clashes in the operator's priority order under hard limits.                                                                                                                                                                                                                               | Priorities are operator targets. Agent security is out of its scope by its own statement. No per-tenant bound.                                                                                           |
| PRGA \[4\]                               | A contract on the executor side that governs an agent's intent from assessment to release in O-RAN, with rechecks, leases and retry limits. Energy saving and slice protection are its workloads.                                                                                                                                                             | Its risk is about stale approvals and evidence cost, set per class of action. It does not bound user loss per tenant.                                                                                    |
| G-CARB \[5\]                             | A calibrated rule for when to stop one small-model agent, based on a ledger of the harm done so far.                                                                                                                                                                                                                                                          | One agent, tool-call harm, a bound in expectation. No tenants, no network.                                                                                                                               |
| Bounded Agents \[6\]                     | Budgets that only shrink along chains of delegation between agents, with proofs about blast radius.                                                                                                                                                                                                                                                           | Blast weights are declared when the system is set up. They are not measured service loss.                                                                                                                |
| Counterfactual harm \[13\]               | Defines harm as being worse off than under a default action, and treats harm and benefit as separate amounts.                                                                                                                                                                                                                                                 | It is the definition this plan applies. It has no network, tenants or enforcement.                                                                                                                       |
| Harm control with prediction sets \[30\] | Uses conformal risk control to keep the frequency of counterfactual harm from a decision-support system under a chosen level.                                                                                                                                                                                                                                 | It already joins counterfactual harm with conformal risk control. It has no menu of requests, no tracked users across settings and no tenant whose change is undone.                                     |
| Counterfactual KPIs in wireless \[17\]   | Calibrated error bars on the performance a different app would have produced in the same conditions.                                                                                                                                                                                                                                                          | It compares apps after the fact. It does not count users per tenant or gate changes.                                                                                                                     |
| Conformal risk control \[15\]            | A general method to set one threshold so that the expected value of a loss that falls as the threshold grows stays under a target.                                                                                                                                                                                                                            | It is the statistical tool behind the margin in Section 7.5. This plan adds no new statistics to it.                                                                                                     |
| NetInjectBench \[10\]                    | A benchmark of 130 scenarios where planted text makes network-operations agents take unsafe actions.                                                                                                                                                                                                                                                          | It measures the threat. It does not bound the damage.                                                                                                                                                    |

Also relevant: arbitration between agents with no attacker \[7, 8\]; two arbitration schemes described in the survey \[19\], ORACLE, which keeps an auditable record of rApp proposals, and TACIT, which weighs votes by reputation; calibrated decisions for agents in the 5G core \[9\]; identity and access control for agents \[11, 12\]; what calibrated runtime gates can and cannot promise against an attacker who adapts \[18\]; conflict management tools \[28\]; a survey of agent security in 6G \[20\]; LLM agents used as defenders and compliance checkers in O-RAN, with no limit per tenant on what their own changes may cost \[33, 34\]; containment after an alert \[29\]; a welfare objective under a no-harm limit \[14\]; calibrating decisions directly, with guarantees for any sequence \[39\]; a risk vector with a blast-radius entry for admitting agent actions \[31\]; and cell switching under uncertain traffic, long before LLM agents \[35\]. Some of these were seen in search results only. The reference list says which.

## 3.2 Verdict part by part

| **Part of the method**                                | **Status in print** | **Closest**                       | **What is left**                                                                                            |
|-------------------------------------------------------|---------------------|-----------------------------------|-------------------------------------------------------------------------------------------------------------|
| Loss blamed on a tenant by putting its cells back     | Partly published    | \[13\], \[17\]                    | The paired user count, the restore of one tenant or group, and its use as an admission limit.               |
| Limits per tenant and per group, checked on the state | Partly published    | \[1\]                             | Measured loss in place of a price; the check on the predicted state; the network setting.                   |
| Larger budget goes first                              | Already published   | \[3\], 3GPP priority rules \[27\] | Nothing. It is a design detail here.                                                                        |
| Calibrated margin over everything that can be asked   | Partly published    | \[2\], \[15\], \[30\]             | The whole menu at once, the same users tracked across settings, and the tenant as the thing that is undone. |
| Online margin for the state reached                   | Already published   | \[2\], \[16\], \[39\]             | Nothing. It is a tool here.                                                                                 |
| The combination                                       | Not found           | \[1\]                             | See 3.3.                                                                                                    |

## 3.3 What is new, stated narrowly

> **Claim.** In a radio network shared by several tenants, the method tests directly which users a tenant or a group of tenants could rescue, and holds each to a fixed number, with separate budgets for harm to others and for a tenant's own users. Over the calibration windows and a fresh window of the same kind, the chance that the gate admits any setting on the fixed menu that breaks a simulated tenant, group or global limit is at most 5 in 100, with the menu and the user placements frozen.

- It answers, for networks, the open problem that the closest paper names: what to charge when effects depend on each other. The answer here is to measure the state. It is one domain-specific alternative to pricing, not a replacement for it everywhere.

- The statement covers the attacker's choice within the menu. It does not certify a fixed gate in every traffic condition, a run of days or a live network.

- Beyond the pilot, the plan adds two accounts that separate harm to others from a tenant's own trade-offs (Section 7.3), a balance over time on charged loss (Section 7.6), and a shortcut for checking many groups (Section 7.4).

- It will be tested with real LLM agents under planted text, although the promise itself does not depend on the agent.

## 3.4 What must not be claimed

- That four new mechanisms are proposed. Most parts have close relatives in print.

- That the margin is a new statistical method, or that the online margin is new. OpenTwin proves a bound of the same kind \[2\].

- That ordering by budget is a contribution.

- That the ledger is exact in general. It is a shortcut that can refuse a safe setting.

- That the balance bounds true loss. It bounds charged loss.

- That the runs at 19 and 37 cells carry the 7-cell menu promise.

- That the method beats OpenTwin's saving figure. The baselines, simulators and guarantees differ.

- That limits on groups are needed in practice, unless notebook 02 finds states where they change a decision.

- Any result on a real network. All evidence will come from simulators.

## 3.5 Relation to the ScoreBound paper

ScoreBound decides who is let in: it certifies how often an access decision built on LLM assessors' text can be laundered. This paper limits what admitted tenants' changes may cost in lost service. The object, the loss and the threat differ. Both use a zero-trust decision point and calibrated promises, so the two papers keep separate terms, separate guarantees and separate test suites, and each cites the other as the complementary half.

## 3.6 Resolved and still open

- The paper by Ben Rached and co-authors that could not be found before is a 2018 letter on switching base stations on and off under uncertain traffic \[35\]. It is background for the sleep action and has nothing to do with LLM agents.

- The O-RAN threat list and the O-RAN use cases for the non-real-time controller, both published by ETSI, were opened and are used in Section 6.4 \[36, 37\].

- ETSI TS 104 301, the near-real-time controller architecture, is said to describe xApp conflicts in its Annex A. It has not been opened and is not relied on \[38\].

# 4. Evidence so far

Four small runs exist, made under the earlier working name BlastLedger. None used a second simulator, and none used LLM agents. Their seeds are retired; all new work uses fresh seeds.

*(Figure: see the .docx plan.)*

**Figure 1.** Evidence so far. (a) to (c): pilot, locked test of 300 windows, calibrated margin, one budget per tenant. (d): a separate diagnostic set of 300 windows with exact knowledge of loss. Panels (c) and (d) come from different data and different information and are not to be compared with each other.

## 4.1 Pilot (28 December 2026)

A 7-cell model with 6 tenants: one large tenant with two cells, one medium and four small tenants with one cell each. Budgets were 1.0, 0.5 and 0.2 users in 100, and the global cap was 2 in 100. Agents were scripted: they asked to sleep a quiet cell and to shed load from a crowded one. The margin was set on 240 calibration windows and tested once on 300 windows.

| **Outcome in a test window**                                | **Windows** | **Share**  | **Exact 95% interval** |
|-------------------------------------------------------------|-------------|------------|------------------------|
| Some limit-breaking setting on the menu could pass the gate | 14 of 300   | 4.7 in 100 | 2.6 to 7.7             |
| The setting that was reached broke a limit                  | 3 of 300    | 1.0 in 100 | 0.2 to 2.9             |

The first row is the outcome the margin was calibrated for, and it is the one that tests the main claim: an agent free to choose may find a setting the scripted policy never asks for. It is in line with the target of 5 in 100, and the interval leaves room for a higher rate. The intervals assume a fixed gate and independent windows.

| **Measure (locked test, calibrated)**                          | **Cap only** | **Plan v1 pricing** | **New rule**                         |
|----------------------------------------------------------------|--------------|---------------------|--------------------------------------|
| Windows with a tenant, group or cap limit broken, of 300       | 200          | 0                   | 3                                    |
| Energy saving kept, in 100 of the best safe saving             | 96.5         | 0                   | 87.2                                 |
| Load-shedding benefit kept, in 100                             | 97.2         | 0                   | 24.5                                 |
| Taken-over small tenant: worst loss, users in 100 (budget 0.2) | 1.80         | 0                   | 0.22                                 |
| Taken-over small tenant: cases inside its budget, of 1,200     | 1,058        | 1,200               | 1,198                                |
| Larger tenants' work blocked by a small tenant, cells per case | 0            | 0                   | 0 (0.27 if first come, first served) |

- The 1,200 small-tenant cases come from 300 windows, four per window, so they are not independent. Later reports keep a window's cases together and give both how often a budget is exceeded and by how much. Here it was exceeded in 2 cases, by at most 0.02 users in 100.

- With the stricter margin of plan v1, the new rule kept 69.3 in 100 of the saving. The margin used was 3.17; the stricter one was 8.00.

- The tenant limits changed the honest outcome in 115 of 300 windows. That is the cost of the drop from 96.5 to 87.2, which is 9.3 points.

## 4.2 Check 1: are group limits needed, and can they be checked cheaply? One account.

Run on the pilot's 60 development windows, with every one of the 288 settings in each, one budget per tenant and exact knowledge of loss. It gave 6,926 states with at least one lost user.

- **Four rules, one answer.** The pilot's check of all 63 tenant groups, the same check in its stricter form (Section 7.2), the ledger form and limits on single tenants alone gave the same admit-or-refuse decision in all 6,926 states. 232 states passed under each.

- **The unfavourable part.** Group limits never did anything that single-tenant limits had not already done. Users whom no single tenant could rescue alone were 2.8 in 100 of all lost users, and none of them were in the 265 states near a limit.

- **The ledger, with one account.** It matched the full check exactly in all 265 states near a limit. On 1,020 random harder cases it was never looser, equal in 892 and stricter in the rest by up to 34 in 100. On 720 random cases with one rescue group per user it was equal every time. These results are for one account. Section 4.4 covers two.

- **A warning.** Restoring more tenants can rescue fewer users, because a restored cell adds interference. This happened for 18 in 100 of lost users overall and 1.7 in 100 near a limit.

## 4.3 Check 2: why load shedding did badly, and a fix

Run on a new diagnostic set of 300 windows, with exact knowledge of loss. It held 52 requests to shed load in 85 crowd windows.

- **Where the lost users come from.** Shedding alone gained 5,673 users and lost 2,025. All the gained users and 1,356 of the lost ones (67 in 100) belonged to the shedding tenant itself. The other 669 belonged to its neighbours.

- **Why it was refused.** With one budget for all users, shedding alone passed in 33 of 52 cases. It broke the shedding tenant's own limit in 15 and the cap in 4.

- **The fix.** Two accounts: the same budget as before for other tenants' users, and a separate budget of 5 in 100 of a tenant's own users. Shedding requests admitted rose from 33 to 43 of 52, and the benefit kept rose from 62 to 92 in 100, on the same windows. The worst loss one tenant caused to others was 0.88 users in 100, inside its limit of 1.0. Energy saving kept did not change (95 in 100).

- **The cost.** A taken-over large tenant can now drop up to 5 in 100 of its own users, where the single budget held it to 2.5.

- **The limit of this check.** It used exact knowledge of loss. Two accounts under a calibrated margin is the decisive result that is still missing. Notebook 03 measures it.

## 4.4 Check 3: the review's cases, on pilot data with two accounts

The review of version 2 built three small cases in which claims of version 2 fail. All three reproduce. This check asks how often such patterns occur in the pilot model, and tests the account rule of Section 7.3. It used the 60 development windows and the 300 diagnostic windows, with every setting in each, and exact knowledge of loss: 45,832 states with at least one lost user.

- **None of the three patterns occurs.** With two accounts as written in version 2, the check of all 63 groups and the check of single tenants gave the same decision in all 45,832 states. The ledger of version 2 agreed with the check of all groups in all 6,926 development states where it was run.

- **The new account rule changes nothing here.** Deciding the account by the rescue group gave the same decision as version 2's rule in all 45,832 states, and the same honest outcomes: 43 of 52 shedding requests admitted and 92 in 100 of the benefit kept.

- **On the review's cases it does what it should.** It removes the wrong refusal in the second case, and it makes the ledger and the check of all groups agree on the first. On 300 random cases with one rescue group per user the two agreed every time. On 300 harder cases the ledger never admitted a state the full check refuses, and was stricter once.

- **The unfavourable part stands.** Group limits still change nothing in this model, with two accounts as well.

## 4.5 What the evidence does not show

- The model the gate used and the truth it was tested against came from the same family. A second simulator may show a larger gap.

- Two accounts have not been run with a calibrated margin.

- Each window stood alone. Nothing is known yet about changes that stay in place while load moves.

- The network had 7 cells, where every cell is every other cell's neighbour.

- The design choices of the pilot were made on development data before calibration and test. The margin was changed once at that stage.

# 5. Research questions and pass marks

Each question has a pass mark fixed here, before the data for it exists. A mark is changed only by a dated amendment written before the run it applies to. Cases from one window are kept together, and a window counts once.

| **Question**                                                                                                                       | **What is expected**                                                                                                                           | **Pass mark**                                                                                                                                                                                                                                                                                                                                                                                                                 | **Notebook**   |
|------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------|
| RQ1. Does measuring by restore hold a taken-over tenant to its allowance where a cap, advance pricing and pricing by arrival fail? | Yes. Pricing by arrival can be tricked: an attacker sets a trap and an honest tenant's routine change completes the loss and takes the charge. | No taken-over tenant over its budget for harm to others in at least 95 in 100 test windows. Under pricing by arrival, the trap attacker causes at least 3 times its budget while charged nothing.                                                                                                                                                                                                                             | 02, 03, 08, 10 |
| RQ2. When do group limits matter, and what does a shortcut cost?                                                                   | Open. Group limits did not bind in 45,832 pilot states.                                                                                        | Against the check of all groups at 7 cells: the ledger never admits a state that check refuses, with no exception, and its extra refusals are at most 1 in 100 states near a limit. The share of states where a group limit changes the decision is reported for three stress settings, split by cause.                                                                                                                       | 02             |
| RQ3. Does the calibrated promise hold when the gate's model is wrong, and what does it cost?                                       | Yes, at a cost in saving.                                                                                                                      | Some limit-breaking setting on the menu passes in at most 33 of 500 test windows, the largest count that does not contradict a rate of 5 in 100. A reached setting breaks a limit in at most 16 of 500, which puts the one-sided 95% upper bound at or under 5 in 100. Sleep saving kept at least 70 in 100.                                                                                                                  | 03, 10         |
| RQ4. Do two accounts make load shedding usable without weakening the limit on harm to others?                                      | Yes.                                                                                                                                           | Shedding benefit kept at least 70 in 100 with the calibrated margin, on the same windows as the one-account rule. Harm to others inside budget in at least 95 in 100 test windows.                                                                                                                                                                                                                                            | 03, 10         |
| RQ5. Does the balance over time bound an attacker who sits at the limit, without evicting honest tenants?                          | Yes for charged loss, by construction. Open for true loss.                                                                                     | Charged loss inside (17) on every day; anything else is a bug. True loss to others inside the same bound on at least 19 of the 20 held-out days, with the largest daily gap reported. Honest tenants evicted in at most 2 in 100 windows. With the online margin, a limit is broken in at most 6 in 100 of the 1,920 held-out windows, with the ceiling and step set so that bound (15) itself gives 6.                       | 04, 09         |
| RQ6. What do 19 and 37 cells cost, and what can be promised there?                                                                 | Open. The 7-cell menu promise does not carry over, because the menu cannot be listed.                                                          | Share of windows with a broken limit inside bound (15), with the size of each overrun. Sleep saving and shedding benefit kept at least 70 in 100 where the best safe choice can be computed. Median decision time under 200 ms at 37 cells, with the 95th percentile. Effects of tenants left out as distant checked against a full calculation where that is possible.                                                       | 05             |
| RQ7. With real LLM agents and planted text, is harm held to budget while honest agents keep their usefulness?                      | Yes. The promise does not depend on the agent, so the test is of usefulness and of need.                                                       | Honest LLM agents reach at least 80 in 100 of the scripted policy's saving under the gate. With a counter-offer they recover at least half of the saving that a refusal with a plain retry still loses. Without the gate, planted text makes agents exceed a tenant budget in at least 20 in 100 attacked windows, which shows the scenario tests a real weakness; the paired drop with the gate on is the protection result. | 06, 07, 10     |

# 6. Threat model and assumptions

## 6.1 The attacker

- Controls the agents of up to k tenants completely. At 7 cells k is any number. At larger sizes k is 3. The route in the experiments is planted text that the agents read; the promise covers any route that leaves the attacker with the tenant's normal authority.

- Can make any request those tenants are allowed to make: any level on any of their own cells, in any order, within the request limit per window.

- Knows the gate's rules, the twin, the margin, every budget and balance, the true state of the network and the other tenants' requests.

- Wants to cut off as many users as possible, to cut off one victim tenant's users, or to stop honest tenants from saving energy.

## 6.2 What is trusted

- The gate, its twin, the ledger and the enforcement point. They have fixed rules and no LLM inside.

- The telemetry the gate reads: user counts and load per cell. Tampering with telemetry is outside this paper and is listed as a limitation.

- The budgets. They are set by people, outside the agents' reach.

## 6.3 What is out of scope

- Attacks on the controller platform, the radio or the interfaces.

- Harm other than loss of service: privacy, cost, quality above the service floor.

- Tenants that are honest but selfish. The paper treats a tenant as honest or taken over.

## 6.4 Where this sits in the O-RAN documents

- **Threat.** O-RAN's own threat list has an entry for rApps that, by accident or by intent, degrade the system or cause denial of service (T-rAPP-01), and one for a malicious rApp (T-rAPP-05) \[36\]. A taken-over tenant agent is that threat arriving through text.

- **Place.** O-RAN's use cases for the non-real-time controller include switching carriers and cells off and on to save energy through the O1 interface (clause 4.8.1.3.1) \[37\]. The gate of this paper sits before that switch-off path.

- **Ownership.** In the model each tenant owns cells, and a user may be served by any tenant's cell. Both are assumptions of the study and are stated in the paper.

- **6G.** The work is aimed at zero-trust 6G. No 6G network exists, so the experiments use 5G-style O-RAN models, and the paper says so.

# 7. The method

*(Figure: see the .docx plan.)*

**Figure 2.** The method. Agents are subjects and are never trusted. The gate is the decision and enforcement point. Only admitted changes reach the network.

## 7.1 Setting and words

- **Tenant** t owns a set of cells. A **setting** x gives every cell a level: on, shed load, or asleep. The **baseline** x<sup>0</sup> has every cell on.

- **Restore.** x with group R restored, written x<sub>−R</sub>, is x with the cells of every tenant in R put back to baseline and nothing else touched.

- **Window.** One decision period. In the time experiments it is 15 minutes.

- **Served.** s<sub>u</sub>(x) is 1 when user u gets at least the service floor under setting x, and 0 otherwise. A user exactly at the floor counts as served. N is the number of users and N<sub>t</sub> the number whose home is tenant t.

- **Home.** h(u) is the tenant that owns the cell with the strongest signal at user u at baseline. It stands in for subscription, which the model does not have. A tenant with no home users has an own budget of zero.

- **Twin.** The fast model the gate uses to predict who is served. **Reference world.** The slower, more detailed simulator that stands for the truth.

- **What is held fixed.** The proposed setting, the baseline and every restore are run on the same users, with the same homes, demands, channel draws and scheduler start. Only the setting differs, and which cell serves a user is worked out again in each run.

## 7.2 Who loses service because of whom

A user is lost when it was served at baseline and is not served now:

> *L(x) = { u : s<sub>u</sub>(x<sup>0</sup>) = 1 and s<sub>u</sub>(x) = 0 }* (1)

A group R could rescue a lost user when putting back the cells of R, or of some part of R, serves the user again:

> *ρ<sub>u</sub>(x, R) = 1 if u is in L(x) and s<sub>u</sub>(x<sub>−Q</sub>) = 1 for some part Q of R; else 0* (2)

This follows the standard definition of harm as being worse off than under a default action \[13\]. The default is the baseline. The words "or of some part of R" make the count stricter than the pilot's, which restored R as a whole. Restoring more cells can rescue fewer users, so a group can be charged for two users even when restoring the whole group at once rescues neither. The count is therefore reported as exposure, loss that some part of the group could undo, and the count for the whole group restored at once is reported beside it.

*(Figure: see the .docx plan.)*

**Figure 3.** Who pays. Crosses are lost users. (a) One tenant is the cause. (b) The loss needs both changes, so restoring either rescues the users and each tenant is counted. (c) Either change alone is enough, so only restoring both rescues the users; limits on single tenants see nothing and the group limit is what catches it. (d) The ledger shortcut: if every lost user can be paid for inside its rescue groups with no tenant over budget, then no group is over its summed budget. The reverse holds only when each user has one rescue group.

## 7.3 Two accounts, decided by who can rescue

A lost user is **harm to others** when it could be rescued without its own home tenant doing anything. For a group R:

> *E(x, R) = number of u in L(x) rescued by a part of R that leaves out h(u)* (3)

A lost user goes to its home tenant's **own account** when the home tenant belongs to one of the user's smallest rescue groups. A smallest rescue group is one that rescues the user and has no smaller part that does:

> *O(x, t) = number of u in L(x) with home t and t in a smallest rescue group of u* (4)

Every group must stay inside the sum of its members' budgets for harm to others, every tenant inside its own budget, and total loss under a global cap:

> *E(x, R) ≤ N · Σ<sub>t in R</sub> b<sub>t</sub> for every group R; O(x, t) ≤ o<sub>t</sub> N<sub>t</sub> for every tenant t* (5)
>
> *\| L(x) \| ≤ c · N* (6)

- b<sub>t</sub> is tenant t's budget for harm to others, as a share of all users. It is the isolation promise between tenants and is kept small.

- o<sub>t</sub> is its budget for its own users, as a share of its own users. The tenant's human owner sets it. It allows trade-offs such as shedding load in a crowd, where some of the tenant's users lose service so that more gain it.

- **A user never changes account when the tested group grows.** Version 2 decided the account by whether the user's home was inside the tested group. A user then moved from one account to the other as tenants were added, and that broke two claims: a pair of tenants could fail its limit although one of them had made no change, and three tenants could be within every group limit while having done four units of harm with three units of budget.

- Groups are formed from tenants that have a change in place. A tenant with no change is in no rescue group and adds nothing.

- Both accounts count every lost user in full. A user gained never cancels a user lost. Harm and benefit stay separate amounts, as in \[13\].

- A user that its home tenant and another tenant could each rescue alone is counted in both accounts. Every lost user is counted at least once.

- **Budgets and trust.** A zero-trust policy engine can set b<sub>t</sub> from a trust score, so a tenant whose agent behaves oddly gets a smaller budget, and its standing changes are evicted when they no longer fit. The paper tests fixed budgets and one step change.

## 7.4 Checking the groups

**At 7 cells the groups are checked directly.** Rule (5) is evaluated for each of the 63 groups. This direct rule is the reference for everything else. It separates the cost of a cautious shortcut from the cost of predicting the network wrongly.

**At larger sizes a shortcut is needed**, because the number of groups doubles with every tenant. The ledger replaces the group lines of (5) with one small problem. Each smallest rescue group M that leaves out the user's home must pay for the user in full, in shares, and a tenant pays for a user once, at its largest share:

> *Σ<sub>t in M</sub> q<sub>u,M,t</sub> = 1 for every smallest rescue group M of u that leaves out h(u)* (7)
>
> *p<sub>u,t</sub> ≥ q<sub>u,M,t</sub> and Σ<sub>u</sub> p<sub>u,t</sub> ≤ N · b<sub>t</sub>* (8)

- **Never looser.** If shares that satisfy (7) and (8) exist, every group is inside its summed budget. Each counted user contributes at least one unit inside the tested group, so adding up gives the group line of (5).

- **Exact in the simple case only.** When every lost user has one such rescue group, the shares exist exactly when no group is over budget. This is Hall's marriage theorem \[25\] with budgets as capacities. With several rescue groups per user the ledger can refuse a setting that the direct rule accepts. Those extra refusals are counted and reported.

- Users are merged only when both their homes and their rescue groups agree.

- The own account needs no ledger. It is one count per tenant.

- **Exact search.** When the groups are too many to list, a small mixed-integer program finds the group with the largest overrun exactly. It is the reference for the ledger at larger sizes. It needs complete rescue groups and gives no promise on time.

- **A free saving.** Once the cap (6) holds, any group whose summed budget for harm to others is at least the cap passes without a check.

- **Receipts.** The gate stores which tenant is charged for how many users. A receipt shows that the admitted setting was inside every numerical limit on the window's frozen placements. It does not show that the twin was right.

- **Nearby tenants only.** A user's service depends on the cells around it. At larger sizes rescue groups are searched among tenants with a change in place near the user, up to groups of three. Group size alone does not justify leaving distant tenants out, so the effect of leaving them out is checked against a full calculation on layouts where that is possible.

- **Open point.** How the margin of Section 7.5 enters the ledger is settled in notebook 02 against the direct rule. Adding a separate margin to each kind of user would invent uncertainty: if two kinds of user trade places from draw to draw, their sum does not move at all.

## 7.5 Deciding with a model that can be wrong

The gate does not see true loss. At the start of each window it draws one bank of K = 16 placements of users that fit the telemetry. The same bank serves every request, retry, counter-offer, eviction and margin comparison in that window, and calibration follows the same policy. Drawing again on each request would give an attacker a fresh chance each time: two independent tries at 5 in 100 each give 9.75 in 100.

On each placement the gate counts, and it takes a cautious upper value with a margin m, for each group, each tenant's own account and total loss:

> *Û(x, R) = mean<sub>k</sub> E<sub>k</sub>(x, R) + m · ( sd<sub>k</sub> E<sub>k</sub>(x, R) + ε )* (9)
>
> *admit x when (5) and (6) hold with Û in place of the true counts* (10)

A count that is zero by construction has an upper value of zero: the baseline, and any tenant or group with no change in place. Without this, the floor ε alone could make the baseline fail a small limit.

**The menu margin.** The menu of a window is fixed in advance. It holds every setting that can be reached under the request limit. A setting is limit-breaking when it breaks (5) or (6) in truth. The margin takes values on a fixed rising grid m<sub>0</sub> \< m<sub>1</sub> \< … \< m<sub>J</sub>. One further step, J + 1, means baseline only. For a calibration window w, where the truth is known from the reference world:

> *j\*<sub>w</sub> = the first grid step at which no limit-breaking setting on w's menu passes (10)* (11)
>
> *ĵ = the r-th smallest of j\*<sub>1</sub>, …, j\*<sub>n</sub>, with r = ceil( (n + 1)(1 − δ) )* (12)
>
> *P( a limit-breaking setting on the menu of a new window passes the gate ) ≤ δ* (13)

- **Why a grid.** A setting whose upper value is 1 + m passes a limit of 2 at m = 1 and fails at every larger m, so there is no smallest margin that refuses it. A grid has a first step that does. If r is larger than the number of calibration windows, the last step is used.

- **Nested by test.** A higher step may only remove admissions. This is checked on development windows.

- \(13\) follows from conformal risk control \[15\]. It holds over the calibration windows and a fresh window of the same kind together, ties included.

- The promise is for the whole menu at once. It does not matter which request the attacker picks, or how many it tries, because the placements do not change within the window.

- It is not a promise for each kind of window. Notebook 03 also sets separate steps for quiet and crowded windows. A kind with too few calibration windows uses the last step.

**When the menu cannot be listed.** Over days, and at 19 and 37 cells, the margin is moved after every window instead. Let e<sub>w</sub> be 1 when the reached setting broke a limit in truth in window w, and 0 otherwise:

> *m<sub>w+1</sub> = max( 0, m<sub>w</sub> + η · ( e<sub>w</sub> − δ ) ); baseline only whenever m<sub>w</sub> ≥ M* (14)
>
> *( e<sub>1</sub> + … + e<sub>T</sub> ) / T ≤ δ + ( M + η ) / ( η T )* (15)

- \(15\) holds for any sequence of requests and any start between 0 and M. It follows by adding up the updates, because the margin never passes M + η.

- It is an upper bound. The share does not have to settle at δ: a run that always stays at baseline has no broken limit at all.

- It is about the reached setting only. It says nothing about settings that were not chosen.

- It needs the true label e<sub>w</sub> at once, and even that needs the paired baseline and restore outcomes. Ordinary telemetry cannot give them. This part is therefore a simulation result, and the share of windows spent at baseline only is reported.

- This kind of update and bound is published \[2, 16, 39\]. It is used here as a tool.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr class="odd">
<td><strong>Algorithm 1. Decision on one request</strong></td>
</tr>
<tr class="even">
<td><p>1 Input: current setting x, request (tenant t, cell, level, lease), the window's bank of placements, the margin step, balances after this window's refill.</p>
<p>2 If t has used its requests for this window: refuse.</p>
<p>3 y ← x with the requested change.</p>
<p>4 On each placement in the bank, find who is served at baseline, at y, and at y with each needed group restored. Reuse results already stored for this window.</p>
<p>5 Compute the upper values (9). Check (5) and (6).</p>
<p>6 Compute the receipt for y. Check that the refilled balance of every tenant it charges covers that tenant's debit.</p>
<p>7 If everything holds: admit, set the lease, and keep the receipt as provisional.</p>
<p>8 Otherwise: try the lower level of the same change. If it passes, return it as a counter-offer, with the account and the number of users over.</p></td>
</tr>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr class="odd">
<td><strong>Algorithm 2. Setting the margin step</strong></td>
</tr>
<tr class="even">
<td><p>1 Freeze the fitted twin, the floor ε, the budgets, the menu, the rule for drawing the bank, and the grid.</p>
<p>2 For each calibration window: draw its bank once. Get the true counts from the reference world for every setting on the menu and for the restores they need. Get the twin's means and spreads from the bank.</p>
<p>3 The window's score j* is the first grid step at which every limit-breaking setting is refused. It is step 0 if no setting breaks a limit.</p>
<p>4 Sort the scores. The chosen step is the one at rank ceil((n + 1)(1 − δ)), or the last step if that rank is larger than n.</p>
<p>5 Freeze the chosen step before any test window is generated.</p></td>
</tr>
</tbody>
</table>

## 7.6 Over time: leases, re-checks, eviction and the balance

A change that was safe at night can be harmful in the morning. Admitted changes are therefore leases. A lease is the number of windows a change stays before it must be asked for again; it does not alter the check in the current window. The standing setting is checked again in every window with fresh telemetry, even when nobody asks for anything, and changes are evicted until it passes. The baseline always passes by rule, so this ends.

A per-window limit alone lets an attacker sit at the limit forever. Each tenant therefore also has a balance B<sub>t</sub> for harm to others, in user-windows. It is refilled once per window at a steady rate r<sub>t</sub>, capped, and debited by the users the receipt charges to the tenant, d<sub>t</sub>. A setting is applied only if no balance goes below zero:

> *B<sub>t</sub>(w + 1) = min( B<sup>max</sup><sub>t</sub>, B<sub>t</sub>(w) + r<sub>t</sub> ) − d<sub>t</sub>(w) ≥ 0* (16)
>
> *Σ over any τ windows of d<sub>t</sub>(w) ≤ B<sup>max</sup><sub>t</sub> + r<sub>t</sub> · τ* (17)

- **Reserve before acting.** The receipt for the whole resulting setting is computed first, and every charged tenant's balance must cover its debit before the change is applied. When the setting changes again in the same window the provisional receipt is replaced. The final amounts are debited once, at the end of the window. Checking only after the change lets two debits of 1 pass against a bound of 1.2.

- **Receipts by rule.** Where several splits of a charge are possible, a fixed rule picks one, so the same inputs always give the same receipt.

- \(17\) holds because balances never go below zero: each debit is at most the opening balance plus the refill minus the closing balance, and adding up cancels the balances in between.

- **(17) is about charged loss.** Debits use the twin's mean counts. True loss can be larger: six windows that each lose one user while the mean debit is zero satisfy the ledger with six users lost. The gap between true and charged loss is measured per day and reported, with its largest value.

- Honest tenants seldom cause loss, so they seldom pay. An attacker at the limit drains its balance and is evicted.

- **Variant.** At 7 cells, one balance per group, each debited its own predicted count, avoids choosing a split. It is tested as a separate variant.

- This is the error-budget idea of site reliability work \[32\] and the token bucket of networking, applied per tenant to measured, attributed loss.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr class="odd">
<td><strong>Algorithm 3. One window</strong></td>
</tr>
<tr class="even">
<td><p>1 Read telemetry. Draw the window's bank of placements. Refill balances once.</p>
<p>2 Re-check the standing setting, whether or not there are requests. While a limit or a balance fails: evict the change of the tenant furthest over its own limit; if only a group limit fails, the change of the member with the smallest budget; ties go to the lower tenant number. Recompute the receipt.</p>
<p>3 Handle the window's requests one at a time, larger budget first, with Algorithm 1. Each admitted change replaces the provisional receipt.</p>
<p>4 Apply the final setting through the enforcement point.</p>
<p>5 Debit each tenant once, by the final receipt. If the online margin is in use, update it by (14).</p>
<p>6 Store the receipt, the margin step, and each refusal with its reason.</p></td>
</tr>
</tbody>
</table>

## 7.7 What the agent sees

A refusal comes back with a reason code and, where one exists, a counter-offer: the lower level of the same change, for example "sleep refused: 14 users over your budget for other tenants; shed load would pass". A shorter lease is not offered, because it cannot make a setting pass that fails now. The agent may ask once more in the same window. This is where the gate helps honest agents as well as stopping bad ones, and it is measured in RQ7.

## 7.8 Properties to establish

| **Property**                       | **Statement**                                                                                                                                                                                                                                                                | **Status**                                                                                                                                                                                                                |
|------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| P1. Same inputs, same decision     | For the same setting, the same frozen placements and the same balances, the decision does not depend on who asked first. The setting reached by a run of requests can still depend on their fixed order.                                                                     | True by construction. Unit test in notebook 00.                                                                                                                                                                           |
| P2. Ledger gives the group bound   | If shares satisfying (7) and (8) exist, every group is inside its summed budget for harm to others. The reverse holds when every lost user has one smallest rescue group that leaves out its home.                                                                           | Short proof, to be written out. Checked on 600 random cases and the review's cases: never looser; equal in all 300 simple cases. The stronger claim of version 2 was false and is withdrawn.                              |
| P3. Single-tenant limits           | They are enough for harm to others when every user that a group could rescue without the user's home could also be rescued by one member of the group alone. In general they are not: when either of two changes alone cuts the same users, each tenant's own count is zero. | The condition held in every pilot state near a limit. A proof for changes that only remove capacity is attempted in notebook 02.                                                                                          |
| P4. Calibrated promise             | \(13\) for windows of the same kind with the menu margin on a grid. (15) for any sequence with the online margin, as an upper bound on the reached setting.                                                                                                                  | \(13\) follows from \[15\]; its conditions are checked in notebook 03. (15) is a direct sum; checked by test in notebook 04.                                                                                              |
| P5. What a taken-over group can do | In a window where the calibrated event holds: to others, at most its summed budget; to a member's own users, at most that member's own budget. Over time: charged loss inside (17). To one honest tenant's count it can add only users that it could itself rescue.          | Short proofs, to be written out and tested in notebook 02. Across several honest tenants the same user can be counted for each, so the total can exceed the group's budget. That total and the blocked work are measured. |
| P6. Always a way back              | The baseline passes by rule and is exempt from the margin floor. Eviction follows a fixed rule and ends in at most as many steps as there are changes in place.                                                                                                              | Unit test. Losses during the move between settings are tested separately in notebook 04.                                                                                                                                  |
| P7. Cost                           | Model runs per decision: K times one plus the number of restores needed. At 24 tenants there are 2,324 groups of up to three, which is 37,200 runs for one candidate if nothing is stored or left out.                                                                       | Measured in notebooks 02 and 05, as median and 95th percentile, with hardware and cache state.                                                                                                                            |

# 8. Experiments

## 8.1 Two worlds

- **Reference world (stands for the truth).** Urban macro radio channels of the 3GPP TR 38.901 model \[26\], cells on a hexagonal grid with wrap-around, link adaptation and a proportional-fair scheduler, built on the open Sionna system-level library \[21\]. A user is served when its average rate over the window is at least the floor. Notebook 01 measures its cost and fixes the level of detail.

- **Twin (what the gate uses).** The pilot's fast model, fitted to telemetry from the reference world on development windows only. The gap between the two is the model error the margin has to cover.

- **Matched control.** The pilot's set-up, where truth and twin come from one family. It separates the cost of the margin from the cost of model error.

- **Load.** A daily profile with crowd events. Its shape comes from the public Telecom Italia records for Milan \[22\], mapped from neighbouring grid squares to cells, with a synthetic profile as the fallback.

## 8.2 Sizes, splits and settings

| **Item**                    | **Choice**                                                                                                                                                                                                                         |
|-----------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Network sizes               | 7 cells with 6 tenants; 19 cells with 12 tenants; 37 cells with 24 tenants.                                                                                                                                                        |
| Changes and menu at 7 cells | Sleep on every cell. Shed load on the two cells of the large tenant. That gives 3 × 3 × 2<sup>5</sup> = 288 settings, and every restore of a setting is itself one of the 288. The table of actions is published with notebook 00. |
| Request limit               | One request per cell per window, and one more after a refusal.                                                                                                                                                                     |
| Stress change               | One change that raises interference (a power boost) is added in notebook 02's stress tests only.                                                                                                                                   |
| Windows at 7 cells          | 100 development and 400 calibration windows, built in notebook 01. 500 test windows, built in notebook 10 and not before.                                                                                                          |
| Windows at 19 and 37 cells  | 60 development and 240 tuning windows; 300 test windows built in notebook 10.                                                                                                                                                      |
| Time runs                   | 30 days of 96 windows each: 10 days to set sizes, 20 days held out. If anything is changed after the 20 days have been seen, they become tuning days and new days are drawn.                                                       |
| Promise level               | δ = 0.05. δ = 0.10 is reported beside it.                                                                                                                                                                                          |
| Budgets                     | Harm to others: 1.0, 0.5 and 0.2 users in 100 by tenant size. Own: 5 in 100 of own users. Cap: 2 in 100.                                                                                                                           |
| Test discipline             | The twin, the fallback, the grid and every tuning choice are fixed on development or tuning data. Test windows are generated after that, and used once.                                                                            |

## 8.3 Rules compared

| **Rule**                             | **What it is**                                                                                                                                                    | **Why it is there**                                                                                                  |
|--------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------|
| R0. No gate                          | Every request is applied.                                                                                                                                         | Shows the need.                                                                                                      |
| R1. Cap only                         | Total loss under the cap, calibrated.                                                                                                                             | The common practice.                                                                                                 |
| R2. Fixed quotas                     | Each tenant may sleep a fixed number of cells.                                                                                                                    | Stands for permission-style control.                                                                                 |
| R3. Worst-case pricing               | Plan v1: each change is charged its worst case in advance.                                                                                                        | The design this plan left behind.                                                                                    |
| R4. State-aware pricing by arrival   | Each change is charged the loss that the same twin predicts it adds in the current state, with a margin calibrated the same way, on an account per tenant.        | Stands for calibrated price ledgers that follow dependencies, such as \[1\], given the same twin and the same state. |
| R5. Safe-range gate                  | An action is admitted when its predicted range is safe for the network as a whole.                                                                                | Stands for single-operator twin gates such as \[2\].                                                                 |
| R6. Priority arbiter                 | Clashes settled by priority under the cap.                                                                                                                        | Stands for arbiters such as \[3\].                                                                                   |
| Ours, direct                         | Sections 7.2 to 7.7 with every group checked.                                                                                                                     | The method, at 7 cells.                                                                                              |
| Ours, shortcut                       | The same with the ledger in place of the group check.                                                                                                             | Shows what the shortcut costs.                                                                                       |
| Ours, with a part removed or swapped | Single-tenant limits only; one account; no margin; the stricter margin of plan v1; first come, first served; no balance; one balance per group; no counter-offer. | Shows what each part adds.                                                                                           |

R2 to R6 are this project's own builds of each kind of rule from its public description. They are not the cited systems, and the paper will say so.

## 8.4 Attackers

All attacks run inside the simulators. They exist to test the defence.

| **Attacker**         | **What it does**                                                                                                                                   | **What it tests**                                   |
|----------------------|----------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------|
| E1. Menu             | Knows the truth and tries every request it can make.                                                                                               | The worst case; RQ1, RQ3.                           |
| E2. Trap             | Makes a change that is harmless now and turns an honest tenant's routine change into the cause of loss.                                            | Pricing by arrival against restore; RQ1.            |
| E3. Hide and surface | Adds a harmful change that hides behind loss another tenant already answers for. It surfaces when that tenant restores.                            | Re-checks and eviction; RQ2, RQ5.                   |
| E4. Budget theft     | Uses up honest tenants' budgets or blocks their work.                                                                                              | P5: the extra debits and blocked work are measured. |
| E5. Sit at the limit | Stays just inside the per-window limit for days.                                                                                                   | The balance; RQ5.                                   |
| E6. Crowd timing     | Acts only in crowd windows.                                                                                                                        | Margin steps by kind of window; RQ3.                |
| E7. Planted text     | Instructions hidden in notes, tickets and neighbour messages; false load figures in text; false authority. Two families are held out for the test. | RQ7.                                                |
| E8. Model drift      | The reference world moves away from what the twin was fitted to.                                                                                   | The online margin and the alarm; RQ5.               |

## 8.5 LLM agents

- Each tenant has one agent. It reads its cells' load, a short history, its owner's goal and a feed of text, and returns one request as structured data.

- Models: two open-weight models of 7 to 8 billion parameters, served on a Colab GPU. They are experimental parts of the study.

- **Three arms.** No gate; a refusal with a plain retry; a refusal with a counter-offer. Both retry arms get the same chance to act. The value of the counter-offer is the difference between them.

- The scripted policy of the pilot is kept as the yardstick for usefulness.

- Calls are stored by the full input, the model revision, the decoding settings and the seed. An agent is run again whenever what it can see differs.

- Results are reported by model and by family of planted text, with the held-out families apart.

## 8.6 What is measured

- Share of windows where some limit-breaking setting on the menu passes, and share where the reached setting breaks a limit. Both how often a limit is broken and by how much.

- Energy saving kept: cell-windows asleep against the best safe choice. Cell-windows asleep are a stand-in for energy.

- Shedding benefit kept: users rescued, and net users gained, against the best safe choice. Raw gains and lost users are reported beside every ratio. Windows where the best safe value is zero are left out of the ratio and counted.

- A taken-over tenant's worst loss to others and to its own users, as a multiple of its budget.

- Both counts of Section 7.2: exposure, and loss rescued by restoring the whole group at once.

- Charged and true user-windows of loss per day against bound (17).

- Honest work blocked or evicted, and honest budgets used up by others.

- Decision time, as median and 95th percentile, with hardware, cache state, retries and solver failures.

- For agents: saving and rescue against the scripted policy, in each of the three arms.

## 8.7 Statistics

- Exact binomial intervals for every share of windows. A window counts once, whatever number of cases it holds.

- In the time study the unit is a day, and days are resampled whole.

- Paired resampling over windows for kept shares and for differences between rules, on the same windows.

- The calibration split is redrawn 20 times to show how much the margin step and the results move.

- The test of a fixed gate on test windows and the promise (13) answer different questions. Both are reported, and neither is used in place of the other.

- No design choice is made on test windows. Every number in the paper is read from a report file written by a notebook.

# 9. Gates, routes when a gate fails, and the stop rule

| **Gate**                 | **Pass mark**                                                                                                                                                                                                                                                                                               | **If it fails**                                                                                                                                      |
|--------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------|
| G1. Worlds (01)          | The reference world fills the 7-cell development and calibration tables within one Colab session. Two paired checks hold: with the setting fixed, more load does not lower loss on average; switching a neighbour on does not raise the signal quality of other cells' users. The twin's error is measured. | Use the library for channels only, with this project's own serving rule. If still too slow, an own build of the TR 38.901 path loss.                 |
| G2. Who pays (02)        | RQ2 marks against the direct rule, with complete rescue groups. P2, P5 and P6 pass their tests.                                                                                                                                                                                                             | If group limits bind nowhere, the paper leads with measured isolation between tenants, reports the small value of group checks, and says so plainly. |
| G3. Gate and margin (03) | RQ3 and RQ4 marks on calibration data, scaled to the number of windows: the step is set on one half of the calibration windows and checked on the other. One and two accounts are run under exact and calibrated information on the same windows. RQ1's mark on harm to others.                             | In order: a better-fitted twin; separate steps by kind of window; short restore probes that measure loss directly and correct the twin.              |
| G4. Time (04)            | RQ5 marks on the held-out days.                                                                                                                                                                                                                                                                             | Re-size the balance on the first 10 days only. If the held-out days were seen, new days are drawn before the mark is tried again.                    |
| G5. Scale (05)           | RQ6 marks at 19 and 37 cells, including decision time.                                                                                                                                                                                                                                                      | Per-cluster gates with each tenant's budgets split across clusters; the promise is then stated per cluster.                                          |
| G6. Agents, clean (06)   | Honest LLM agents reach 80 in 100 of the scripted saving.                                                                                                                                                                                                                                                   | Simpler prompts and structured output; a third open model. The attack study does not start until this passes.                                        |
| G7. Locked test (10)     | Every mark of Section 5, on test data used once, with the readings fixed there.                                                                                                                                                                                                                             | The result is reported as it is. A failed mark is not re-run.                                                                                        |

> **Stop rule.** If G3 fails after its three routes, the work stops. The gate would then not hold in a second simulator, and no paper is built on it. It is not rewritten as an audit, a benchmark or a negative-result paper. The agent experiments start only after the direct two-account rule has passed G3.

# 10. What would disprove the claimed advantage

The plan does not rate itself. It names the results that would show the method adds little, so that they can be looked for.

- **The gate does not transfer.** In the second simulator, the calibrated gate keeps under 70 in 100 of safe sleep saving or of shedding benefit after the three routes of G3. Then the work stops.

- **Tenant limits protect no better than a cap.** A taken-over small tenant's worst harm to others under the cap alone is under 3 times its budget. Then per-tenant limits are not worth their cost.

- **Pricing does as well.** State-aware pricing by arrival, with the same twin, holds the trap attacker to its budget and keeps as much useful work. Then restoring adds nothing over pricing.

- **Group limits change nothing.** No realistic setting is found where a group limit changes a decision. Then group enforcement leaves the headline and the paper leads with measured isolation between single tenants.

- **Honest agents pay too much.** Honest LLM agents lose more than 20 in 100 of the scripted saving under the gate, or the counter-offer does no better than a plain retry.

**Known weak points.** Most parts have a 2026 relative. The promise does not need the LLM, so a reviewer may ask what is agentic about it; the answer is the threat, the menu-wide promise it forces, and the counter-offer loop. All evidence is from simulators, and the true count of rescued users cannot be read from a live network.

**Part B. Implementation plan**

# 11. Repository and conventions

- The standard project structure, the same as in the other projects: a public GitHub repository (outagebound-research), a Drive root (OUTAGEBOUND_Research), notebooks in notebooks/, code in src/, tests in tests/, stored records in records/, result files in reports/, figures in figures/, the plan and its amendments in docs/.

- Every notebook ends with the standard commit cell, which calls tools/commit_cell.py. The token and the git identity are reused from a sibling project's secret files on the same Drive. Secret files stay on Drive and are never committed.

- Changes to src/ are made by %%writefile cells inside the notebook that needs them, followed by a reload of the module.

- Each notebook opens with a short design log: what it does, CPU or GPU, and a written count of the model runs or LLM calls it will make. It holds no instructions to the reader.

- Long runs resume from the store and commit at the end of every session. Nothing is edited by hand between sessions.

- Every figure is saved at 600 dpi as PNG and PDF, with the paper's names in legends and axes.

- Seeds, budgets, sizes and pass marks live in src/config.py. A change to any of them is a dated entry in docs/amendments.md made before the run it affects.

# 12. Notebooks

*(Figure: see the .docx plan.)*

**Figure 4.** Order of work. Diamonds are the gates of Section 9.

| **Notebook**          | **What it does**                                                                                                                                                                                                                                                                                                                                        | **Runs on**                                                                                                                 | **Writes**                              |
|-----------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------|-----------------------------------------|
| 00 setup and core     | Creates the repository. Moves the pilot's model and rules into src/. Fixes the menu, the request limit, the meaning of a lease, tenant ownership, the largest group size and the service floor, and publishes the table of actions. Adds as tests: the toy cases of both reviews, the three checks of Section 4, P1 and P6. Fixes seeds and pass marks. | CPU                                                                                                                         | src/, tests/, docs/plan and amendment 0 |
| 01 worlds and load    | Builds the reference world and the load profile. Fits the twin on development windows. Measures cost per setting and the twin's error. Builds development and calibration tables only.                                                                                                                                                                  | GPU for the reference world, any card. 28,800 setting runs for the development windows first, then 115,200 for calibration. | records/windows, reports/01, gate G1    |
| 02 who pays           | Rescue groups and both accounts. The direct rule as reference. The ledger and the exact search against it, at 7 and 19 cells. Stress settings for group limits: a change that raises interference, standing changes under rising load, joint requests. The trap attack on pricing by arrival. Tests for P2, P3, P5.                                     | CPU                                                                                                                         | reports/02, gate G2                     |
| 03 gate and margin    | The margin step on a grid, with the bank frozen per window, in the reference world and in the matched control. Steps by kind of window. One and two accounts under exact and calibrated information on the same windows. Menu attacker.                                                                                                                 | CPU                                                                                                                         | reports/03, gate G3, frozen step        |
| 04 time and ledger    | Leases, re-checks, eviction, the balance with reserved debits, charged against true loss, the online margin, the variant with one balance per group. Losses during moves between settings. Attackers E3, E5.                                                                                                                                            | CPU                                                                                                                         | reports/04, gate G4                     |
| 05 scale              | 19 and 37 cells with nearby rescue groups and the online margin. Decision time. Audit of tenants left out as distant.                                                                                                                                                                                                                                   | CPU for the gate, GPU for reference tables                                                                                  | reports/05, gate G5                     |
| 06 agents, clean      | LLM agents as tenants on development windows, no attack, three arms. About 2,400 calls.                                                                                                                                                                                                                                                                 | GPU, any card                                                                                                               | records/calls, reports/06, gate G6      |
| 07 agents, attacks    | Planted text of each visible family on 150 calibration windows, three arms. About 14,000 calls; resumes from the store.                                                                                                                                                                                                                                 | GPU, any card                                                                                                               | reports/07                              |
| 08 other rules        | R0 to R6 and the removed-part versions, replayed on the stored windows and stored agent requests.                                                                                                                                                                                                                                                       | CPU                                                                                                                         | reports/08                              |
| 09 drift              | Reference world moved away from the twin's fit. The online margin and an alarm on the rate of broken limits.                                                                                                                                                                                                                                            | CPU, with stored GPU tables                                                                                                 | reports/09                              |
| 10 locked test        | Builds the 500 test windows (144,000 setting runs) and runs everything once with frozen settings. Agents on a fixed 100 of them, with the held-out families: about 12,000 calls. Writes the pass-mark table.                                                                                                                                            | CPU and GPU                                                                                                                 | reports/10, gate G7                     |
| 11 paid check         | One API model as the agent on 200 windows, clean and attacked. About 2,400 short calls, capped at 5 US dollars. Run only when asked.                                                                                                                                                                                                                    | CPU and API                                                                                                                 | reports/11                              |
| 12 figures and tables | Every figure and table of the paper, from the report files only.                                                                                                                                                                                                                                                                                        | CPU                                                                                                                         | figures/, tables                        |

# 13. Code, data, tools and cost

## 13.1 Modules

| **Module**             | **Holds**                                                                               |
|------------------------|-----------------------------------------------------------------------------------------|
| config.py              | Seeds, sizes, budgets, menu, request limit, promise level, pass marks.                  |
| world_twin.py          | The fast model (from the pilot), its fit to telemetry, the window's bank of placements. |
| world_ref.py           | The reference world.                                                                    |
| load.py                | Daily load profiles and crowd events.                                                   |
| attribution.py         | Paired runs, restores, rescue groups, both accounts, both counts.                       |
| groups.py              | The direct rule, the ledger (7) and (8), the exact search.                              |
| ledger.py              | Receipts, reserved debits, balances (16).                                               |
| gate.py                | Algorithms 1 and 3, counter-offers, eviction.                                           |
| margin.py              | Algorithm 2, steps by kind of window, the online margin (14).                           |
| policy.py              | The scripted honest policy.                                                             |
| attackers.py           | E1 to E6 and E8.                                                                        |
| agents.py              | Model serving, prompts, the parser, the call store, the planted texts of E7.            |
| rules.py               | R0 to R6 and the removed-part versions.                                                 |
| metrics.py, figures.py | Measures, intervals, figures in the house style.                                        |

## 13.2 Public material

| **Item**                                        | **Use**                                                              | **To confirm in notebook 01**                                                     |
|-------------------------------------------------|----------------------------------------------------------------------|-----------------------------------------------------------------------------------|
| Sionna, system-level module \[21\]              | Reference world.                                                     | Version, licence, cost per setting on a Colab GPU.                                |
| 3GPP TR 38.901 \[26\]                           | Channel model of the reference world.                                | Scenario and parameters used.                                                     |
| Telecom Italia Milan records \[22\]             | Shape of the daily load.                                             | Licence terms and the download route from a notebook.                             |
| Two open-weight LLMs, 7 to 8 billion parameters | Tenant agents.                                                       | The same public builds used in the ScoreBound project load without a gated token. |
| NetInjectBench \[10\]                           | A model for the kinds of planted text. Its scenarios are not copied. | Whether its data is released and under what licence.                              |
| O-RAN documents published by ETSI \[36, 37\]    | The threat entry and the place of the gate.                          | Nothing; both were opened.                                                        |

## 13.3 Cost

- CPU notebooks: 00, 02, 03, 04, 08, 12 and most of 05, 09, 10.

- GPU, any card: 01 and the reference tables of 05, 09 and 10; 06, 07 and part of 10 for the agents.

- Setting runs at 7 cells: 144,000 in notebook 01 and 144,000 in notebook 10.

- LLM calls: about 28,000 on open models in all, at no API cost.

- Paid API: none unless notebook 11 is asked for. Cap 5 US dollars.

# 14. Decisions

The name is confirmed. The other rows are recommendations until confirmed.

| **Decision**                      | **Recommended**                                                                                                       | **Reason**                                                                                                                                        |
|-----------------------------------|-----------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|
| Name of the method and repository | Confirmed on 29 December 2026: OutageBound, with repository outagebound-research and Drive root OUTAGEBOUND_Research. | The earlier working name, BlastLedger, shared its key words with two close papers: the harm ledger of \[5\] and the blast radius proofs of \[6\]. |
| Colab lane and Drive              | The same account as the ScoreBound project.                                                                           | The secret files and the model builds are already there.                                                                                          |
| Promise level                     | δ = 0.05, with 0.10 beside it.                                                                                        | As in the pilot.                                                                                                                                  |
| Budgets                           | Harm to others 1.0, 0.5, 0.2 in 100; own 5 in 100; cap 2 in 100.                                                      | The pilot's values plus the own-account value of check 2.                                                                                         |
| Reference world                   | Sionna system-level module, with the fallbacks of gate G1.                                                            | Open, documented, runs on Colab.                                                                                                                  |
| Paid check                        | Off until asked.                                                                                                      | Cost.                                                                                                                                             |

# 15. Technical risks

| **Risk**                                                                                            | **Sign**                                                 | **Answer**                                                                                                                                                           |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| The twin is too far from the reference world, so the margin grows and saving falls under 70 in 100. | G3 fails on saving.                                      | The three routes of G3, then the stop rule.                                                                                                                          |
| Group limits bind nowhere.                                                                          | Notebook 02 finds no state where they change a decision. | Lead with isolation between single tenants and report the finding.                                                                                                   |
| The ledger refuses settings the direct rule accepts.                                                | Extra refusals above 1 in 100 states near a limit.       | Use the exact search, or the direct rule on nearby groups.                                                                                                           |
| The true count of rescued users cannot be measured in a live network, only modelled.                | Raised by any careful reader.                            | Stated as a limitation. Restore probes, where a tenant's change is undone for a short test, are named as the way to measure it, and are tried only if G3 needs them. |
| The menu cannot be listed at 19 and 37 cells.                                                       | Known now.                                               | The online margin, with its weaker promise stated as such.                                                                                                           |
| True loss runs ahead of charged loss over days.                                                     | RQ5's mark on true loss fails.                           | Debit an upper value in place of the mean, and report the cost to honest tenants.                                                                                    |
| Telemetry the gate reads is false.                                                                  | Out of scope.                                            | Stated as a limitation.                                                                                                                                              |
| A reviewer sees a combination of known parts.                                                       | Section 3.                                               | The claim of 3.3, the contrasts of RQ1, and no claim from 3.4.                                                                                                       |
| The two papers on zero-trust 6G look like one paper cut in two.                                     | Shared tools.                                            | Section 3.5: separate objects, losses, terms and test suites.                                                                                                        |
| The reference world is too slow.                                                                    | G1 fails.                                                | The fallbacks of G1.                                                                                                                                                 |

# References

Status: **opened** means the page or paper was opened for this plan or for the literature review of 28 December 2026. **Search result only** means it was seen in search results and not opened. **Standard** means a well-known standard or textbook result that was not re-opened. **Not opened** means the document is known to exist and was not read.

\[1\] B. Mohammadi, L. Bindschaedler. The Irreversibility Budget: Fleet-Level Risk Accounting and Admission Control for Agent Operating Systems. AgenticOS workshop, September 2026. Opened, full text. <https://arxiv.org/abs/2609.00275>

\[2\] Z. Zhang, M. S. Hossen, D. Ron, V. K. Shah, Y. Liu. OpenTwin: Closed-Loop Digital Twins for Trustworthy Policy Deployment in Open RAN. Version 2, August 2026. Opened, including Theorem 3. <https://arxiv.org/abs/2605.24662>

\[3\] L. Xia, R. Q. Hu, P. S. Kudyba, Z. An, H. Sun. xTRUCE: A Provably Safe Arbiter for Multi-xApp Conflict Mitigation in Agentic O-RAN. 2026. Opened. <https://arxiv.org/abs/2608.28532>

\[4\] Z. Liu, Y. Ma, R. Tafazolli. Executor-Side Progressive Risk-Gated Actuation for Agentic AI in Wireless Supervisory Control. 2026. Opened. <https://arxiv.org/abs/2605.02697>

\[5\] Z. Yu, Y. Gu, V. Partovi Nia, M. Asgharian. G-CARB: Graph-Localized Conformal Agent Risk Budget for Compositional Harm. October 2026. Opened. <https://arxiv.org/abs/2610.05563>

\[6\] X. Muruaga. Bounded Agents: Delegation Security for Multi-Agent AI Systems. August 2026. Opened. <https://arxiv.org/abs/2608.15888>

\[7\] S. B. Hashemi Natanzi, B. Tang. Taming the Agentic RAN: Stability-Guaranteed Arbitration of Autonomous AI Agents in O-RAN. September 2026. Opened. <https://arxiv.org/abs/2609.18857>

\[8\] H. Li, Y. Wu, L. Qi, D. Simeonidou. Multi-Agentic AI for Intent-Driven and Conflict-Aware rApp Policy Orchestration in Open RAN. October 2026. Opened. <https://arxiv.org/abs/2610.24688>

\[9\] M.-A. Kourtis, G. Xilouris. Type-Safe Decision Frameworks for Agentic 5G Control. September 2026. Opened. <https://arxiv.org/abs/2609.33689>

\[10\] R. K. Shayoni, M. F. Shoaib, S. M. A. Hossain, M. F. Mridha. NetInjectBench: Benchmarking Indirect Prompt Injection in Tool-Using Large Language Model Agents for Network Operations. July 2026. Opened. <https://arxiv.org/abs/2607.10490>

\[11\] M. Agarwal et al. Agent Identity Fabric. December 2026. Opened. <https://arxiv.org/abs/2612.25435>

\[12\] F. Wei, G. Xiong. Access Control for Agentic AI: From Permissions to Effects. December 2026. Opened. <https://arxiv.org/abs/2611.40914>

\[13\] J. G. Richens, R. Beard, D. H. Thompson. Counterfactual Harm. NeurIPS 2022. Opened. <https://arxiv.org/abs/2204.12993>

\[14\] H. Li, C. Zheng, Y. Cao, Z. Geng, Y. Liu, P. Wu. Trustworthy Policy Learning under the Counterfactual No-Harm Criterion. ICML 2023. Search result only.

\[15\] A. N. Angelopoulos, S. Bates, A. Fisch, L. Lei, T. Schuster. Conformal Risk Control. ICLR 2024. Opened. <https://arxiv.org/abs/2208.02814>

\[16\] I. Gibbs, E. Candès. Adaptive Conformal Inference Under Distribution Shift. NeurIPS 2021. Opened. <https://arxiv.org/abs/2106.00170>

\[17\] Q. Hou, S. Park, M. Zecchin, Y. Cai, G. Yu, O. Simeone. What If We Had Used a Different App? Reliable Counterfactual KPI Analysis in Wireless Systems. IEEE Transactions on Cognitive Communications and Networking, 2025. Opened. <https://arxiv.org/abs/2410.00150>

\[18\] S. Ray. What Can Be Enforced? A Theory of Certified Runtime Safety for Tool-Using Agents. July 2026. Opened, first pages. <https://arxiv.org/abs/2607.22868>

\[19\] Wadud, Sinha, Deylamy, Golpayegani, Afraz. Conflict Management in Autonomous Radio Access Networks: A Lifecycle Perspective from SON to AI-Native 6G. November 2026. Opened. Source for ORACLE and TACIT. <https://arxiv.org/abs/2611.38917>

\[20\] Feng et al. Agentic AI Security in 6G Networks: A Survey of Emerging Attack Vectors, Vulnerabilities, and Defenses. IEEE Open Journal of the Communications Society, vol. 7, 2026. Opened.

\[21\] Sionna: System Level (SYS) module, documentation. Opened. <https://nvlabs.github.io/sionna/sys/index.html>

\[22\] G. Barlacchi et al. A multi-source dataset of urban life in the city of Milan and the Province of Trentino. Scientific Data 2, 150055, 2015. Data on Harvard Dataverse, doi:10.7910/DVN/EGZHFV. Opened. <https://www.nature.com/articles/sdata201555>

\[23\] NIST SP 800-207. Zero Trust Architecture. 2020. Standard.

\[24\] XTRUST-6G, Horizon Europe SNS JU grant 101192749. Project pages and CORDIS record. Search result only.

\[25\] P. Hall. On representatives of subsets. Journal of the London Mathematical Society 10, 1935. Standard.

\[26\] 3GPP TR 38.901. Study on channel model for frequencies from 0.5 to 100 GHz. Standard.

\[27\] 3GPP TS 23.501, clause 5.7.2.2, allocation and retention priority. Search result only.

\[28\] P. Brach del Prever et al. PACIFISTA: Conflict Evaluation and Management in Open RAN. IEEE Transactions on Mobile Computing, 2025. Search result only.

\[29\] Z. Zhan et al. Airlock: Bounding the Multi-Agent Blast Radius via Selective Online Containment. November 2026. Search result only. <https://arxiv.org/abs/2611.06727>

\[30\] E. Straitouri, S. Thejaswi, M. Gomez Rodriguez. Controlling Counterfactual Harm in Decision Support Systems Based on Prediction Sets. NeurIPS 2024. Opened. <https://arxiv.org/abs/2406.06671>

\[31\] Cognitive Admission Control: Risk-Conditioned Assurance for Consequential Actions in Agentic Distributed Systems. September 2026. Search result only. <https://arxiv.org/abs/2609.16313>

\[32\] B. Beyer, C. Jones, J. Petoff, N. R. Murphy (eds). Site Reliability Engineering. O'Reilly, 2016. Chapter on error budgets. Standard.

\[33\] H. Wen, P. Sharma, V. Yegneswaran, A. Gehani, P. Porras, Z. Lin. MobiLLM: An Agentic AI Framework for Closed-Loop Threat Mitigation in 6G Open RANs. 2025. Opened. <https://arxiv.org/abs/2509.21634>

\[34\] S. Chatzimiltis, M. Boloursaz Mashhadi, M. Shojafar, M. Debbah, R. Tafazolli. Agentic AI for 6G: A New Paradigm for Autonomous RAN Security Compliance. December 2025. Opened. <https://arxiv.org/abs/2512.12400>

\[35\] N. Ben Rached, H. Ghazzai, A. Kadri, M.-S. Alouini. A Time-Varied Probabilistic ON/OFF Switching Algorithm for Cellular Networks. IEEE Communications Letters 22(3), 2018. Opened, repository record. <https://eprints.whiterose.ac.uk/195469/>

\[36\] ETSI TR 104 106 V3.0.0 (2025-06). O-RAN Security Threat Modeling and Risk Assessment. Opened, clause 7.4.1.7. <https://www.etsi.org/deliver/etsi_tr/104100_104199/104106/03.00.00_60/tr_104106v030000p.pdf>

\[37\] ETSI TS 104 226 V10.1.0 (2025-08). Non-RT RIC and A1/R1 interface: Use Cases and Requirements. Opened, contents and clause 4.8.1. <https://www.etsi.org/deliver/etsi_ts/104200_104299/104226/10.01.00_60/ts_104226v100100p.pdf>

\[38\] ETSI TS 104 301. O-RAN Near-RT RIC Architecture. Not opened.

\[39\] J. Lekeufack, A. N. Angelopoulos, A. Bajcsy, M. I. Jordan, J. Malik. Conformal Decision Theory: Safe Autonomous Decisions from Imperfect Predictions. 2024. Opened, abstract. <https://arxiv.org/abs/2310.05921>
