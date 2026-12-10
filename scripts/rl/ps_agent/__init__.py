"""ps_agent — phase-1 RL agent over the whole N3 scheduling pipeline (plan of 9 Oct 2026, workstream C).

One fixed traffic model per experiment; the agent sets every stage (queues per class and dispatch, inner rule, outer rule and
weights, order inside a queue, drop policy, token bucket) and is compared with (a) the exhaustive optimum over all 5 280
configurations the v3 simulator can run, and (b) the v3 sweep's winner, on the same traffic (seeds 1-10)."""
