Balances in this ledger drift because they are stored as floats: ten deposits of
0.10 do not add up to 1.00. Store money as integer cents internally. Keep the public
API (functions and methods taking and returning amounts as floats) and the report
format unchanged.
