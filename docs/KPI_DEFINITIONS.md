# Historical indicator definitions

All dashboard periods use the purchase month. Financial sums use original BRL values across all order statuses. The month filter applies to the overview, downloads and detail tables except the explicitly labeled full-history segments and reports.

| Measure | Calculation |
|---|---|
| Merchandise value | Sum of item price excluding freight. Orders with no items add zero. |
| Average order value | Merchandise divided by all orders in the period. |
| Payments | Sum of payment records per order, including split payments. |
| Freight | Sum of item-level freight charges. |
| Cancellation rate | Orders marked canceled divided by all orders. |
| Late delivery | Delivered orders arriving after the estimated calendar date divided by delivered orders with both timestamps. |
| Review average | Sum of scores divided by all scored reviews. |
| Retention | Active unique delivered buyers in a cohort and month divided by buyers acquired in that cohort. Acquisition month is 100% by construction. |
| Repeat purchase | Unique buyers with multiple delivered orders divided by buyers with any delivered order. |
| Duration | Actual arrival timestamp minus purchase timestamp, expressed in days for eligible orders. |
| Pilot calculator | Expected preventions equal the selected late count times the user-entered share. Unit cost divides hypothetical spend by expected preventions. |

Rates with no eligible observations are unavailable. Changes in late share are percentage points. The pilot is an assumption-driven calculation. [Simulation metrics](architecture.md)
