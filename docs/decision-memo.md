# Mumbai warehouse pilot decision

**Decision requested:** Authorize Supply Chain Ops West to audit wrong and missing-item contacts at WH-BOM before funding a packing-line change.

The first matching alert arrived on August 10 in the simulation. Wrong and missing items accounted for 60.68% of Mumbai tickets in the incident window. The corresponding share at other warehouses was 11.41%. Triage should check packing operations and the mix of dispatched SKUs. The simulation supplies a faulty-scanner explanation. Ticket messages alone cannot identify a particular scanner.

## Economics

The detector estimates INR 23,049 in excess support costs for this episode. At assumed preventable fractions of 25%, 50% and 75%, the corresponding gross opportunity is approximately INR 5,762, INR 11,525 and INR 17,287 per comparable episode. Deduct audit labour, equipment and throughput costs before approving rollout. Frequency of recurrence remains unknown.

## Pilot

1. Ask the warehouse lead to compare scan exceptions, outbound weights and affected SKUs across packing lanes. Check whether the same SKUs generated complaints at other warehouses.
2. If records implicate a lane, pilot an additional scan on comparable shifts. Log intervention timing, units dispatched, order IDs, staffing and scan exceptions.
3. Measure wrong or missing-item contacts per 1,000 fulfilled orders after a fixed follow-up window. Track packing time as a guardrail. Compare trends with a similar untreated lane and review uncertainty before extending the change.
4. Group related alerts into one case for the operations queue. Track weekly false escalations and analyst minutes alongside detection lag.

The reported -55.21 percentage-point contrast compares incident-period ticket share with later simulated recovery. Use it to demonstrate the reporting workflow. Use measured pilot economics to decide rollout.

[Incident evidence](../deliverables/evidence_packs/INC-001_evidence_pack.md) | [Alert evaluation](../outputs/spike_eval_metrics.json) | [Metric definitions](architecture.md)
