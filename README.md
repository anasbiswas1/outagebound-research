# outagebound-research

OutageBound (working name): loss allowances per tenant for agent-requested changes in shared zero-trust 6G radio
networks. Tenants share a radio network, and each tenant's LLM agent asks for changes such as putting a cell to sleep
or shedding load. A gate with fixed rules, placed before the network accepts a change, predicts the resulting state on
a fast radio model and counts, for each tenant and each group of tenants, the users who would lose service because of
their changes: it puts their cells back in the model and sees who is rescued. Each tenant has an allowance of lost
users in two accounts, one for other tenants' users and one for its own, and a balance over time. The gate adds a
safety margin, calibrated so that the chance of any limit-breaking request on a fixed menu getting through is at most
5 in 100. The agents are never trusted; the gate is the policy decision and enforcement point.

## Layout
- `notebooks/` numbered, run in order; each ends with the standard commit cell
- `src/` shared modules; `config.py` holds every path, constant, seed and pass mark
- `tests/` CPU tests (`python -m pytest -q tests`)
- `reports/` result files written by the notebook that produced them
- `figures/` paper figures
- `records/` stored agent calls and window records
- `docs/` the research plan (`plan_v2_1.md`), its amendments, the design log and the table of actions

Window tables and raw public data stay on Drive, outside the repository.

## Data
- Reference-world channels: 3GPP TR 38.901 urban macro model as implemented in Sionna (Apache-2.0).
- Daily load shape: Telecom Italia, Telecommunications - SMS, Call, Internet - MI (Harvard Dataverse,
  doi:10.7910/DVN/EGZHFV), from BigDataChallenge contest (http://www.telecomitalia.com/tit/en/bigdatachallenge.html),
  under the Open Database License (ODbL) 1.0. The derived profile in `records/load_profile_7.csv` is offered under the
  same licence.

## License
MIT for the code. Derived data files keep the licence of their source (see Data).
