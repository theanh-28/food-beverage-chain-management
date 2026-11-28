# Business rules implementation status

R1-R15 and B01-B13 are derived from the submitted design PDF. Foundation implements identifiers, base PK/FK/UNIQUE/NOT NULL, numeric domains, product/order/channel/payment status domains, no self-manager, and same-day shift end-after-start (B01, part of B04-B05).

The following remain SQL_PENDING: branch-manager employment (R1/B02); management cycles (R3/B03); shift overlap and transaction coverage (R4/B02/B04); product recipe existence and historical immutability (R5/R12); service/order/topping semantics (R6-R10/B06-B11); receiving detail existence (R13-R14); derived stock and analytics (R15). Each is assigned in `docs/tasks/` and must receive module tests.
