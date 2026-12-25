# Preregistration, Phase 8: what does the hidden-qubit estimator measure?

Committed and pushed before any of the data named under "Untouched data" were opened. The analysis code is in the same commit
(`src/butterfly/phase8/confirm.py`); the rules below are what that code applies.

## What was learned on development data (exploratory, not evidence for the tests below)

Development data: runs `revival`, `zz`, `direct` of ibm_phoenix and ibm_fez (all opened in Phases 6 and 7) and the idle arms of runs `count`,
`distance`, `excitation` on ibm_fez (opened now).

1. On ibm_phoenix the signal that Phases 6 and 7 read as "0.6 % of the unread qubits were excited" is described better by one process without any
   hidden excitation: two clocks near each other lose their phase together, at about 0.8 events per ms.
2. The same is seen between clocks of ibm_fez in idle runs, beyond the known ZZ coupling: about 3 per ms for coupled pairs, 1 per ms at distance 2,
   0.4 at distance 3, nothing from distance 5.
3. The clocks of ibm_phoenix carry a line at 60 Hz. It fits if the processor goes round a chunk of 100 circuits once per shot with about 9.55 us between shots.
4. Of the readings of 1 of a qubit left in 0, only a small part goes with a real shift of the clock next to it.

## Untouched data

| data | processor | used for |
|---|---|---|
| run `flat` (492 circuits, 2000 shots, 20 clocks). The file has been on disk since Phase 7; its data were never read. Its circuit list was read. | ibm_phoenix | C1, C2 |
| idle arms of `count`, `distance`, `excitation` (not yet downloaded) | ibm_kingston, ibm_marrakesh | C3, C4 |

The data authors have published their own analyses of these runs (phase kicks and beats). None of them concerns joint loss, 60 Hz or co-witnessed excitation.

## Tests

**C1. The hum has a predictable place.** From the circuit list alone, a 60 Hz line and 9.55 us between shots give these aliases (cycles per shot) for the five
chunks: 0.3965, 0.4670, 0.4598, 0.4910, 0.4831. Confirmed if the strongest line above 0.0125 cycles per shot is within 0.0125 of its prediction in at
least 4 of 5 chunks. A random line hits one window with probability 0.05.

**C2. Most readings of 1 are wrong readings.** Co-witness analysis of arm Z (shifts from arms P1, P2; edges with standard error below 0.4 %). Confirmed if the upper
end of the 95 % interval of the genuine share is below 50 % and the weighted mean start excitation plus two standard errors is below 0.3 %.

**C3. Coupled clocks lose phase together beyond their ZZ coupling.** Rate = median over pairs of (L - tan^2(pi J t)) / t, J from the maker's records, waits up to 9 steps with
pi J t < 0.6, 95 % bootstrap over pairs. Confirmed if the interval is above 0 on both processors and L at zero wait is within 3 standard errors of 0.

**C4. The joint loss is short-ranged but reaches beyond the coupling.** Common rate per distance with a common phase noise fitted beside it. Confirmed if on both processors the
95 % interval at distance 2 is above 0, the rate at distance 2 is below the rate of C3, and the rates at distances 5 and 6 are within 3 standard errors of 0.

No other analysis of these data will be called confirmatory. If a test fails it is reported as failed.

## What the tests cannot show

They cannot name the microscopic cause of the joint loss. C3 relies on the maker's stated ZZ values. ibm_kingston, ibm_marrakesh and ibm_fez are the same processor family, so C3 and C4
test transfer between devices, not between designs.
