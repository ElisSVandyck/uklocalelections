# UK 2026 Local Elections — Seat Projection

_Generated: 2026-05-06 22:50_

## Scenario comparison

**5,180 seats** projected across 137 councils. Primary forecast in **bold**.

| Scenario | Labour | Conservative | Lib Dem | Green | Reform | Independent | Other | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 re-run (base) | 1,238 | 569 | 968 | 379 | 1,487 | 261 | 278 | 5,180 |
| 2025 + by-election drift (updated) | 1,117 | 688 | 937 | 471 | 1,589 | 185 | 193 | 5,180 |
| **MRP + by-election + national bridge (mrp_national)** | **896** | **551** | **875** | **667** | **1,595** | **263** | **333** | **5,180** |
| MRP poll overlay (45 councils from YouGov MRP) | 787 | 637 | 952 | 747 | 1,641 | 214 | 202 | 5,180 |

The primary forecast (**mrp_national**, δ=0.5) uses:
- Ward-level LightGBM vote-share model trained on 2021–2025 scheduled locals
- By-election residual drift signal (α=0.5)
- Constituency-level MRP adjustment (α=0.4)
- National polling bridge (α=0.666)
- Council-down overlay for 5 reorg councils (East Surrey, West Surrey, Essex, Norfolk, Suffolk)

The "MRP poll overlay" scenario swaps in proportional seat allocation from
YouGov council-level MRP polls (London + West Midlands) where available,
keeping our model for the remaining councils.

## Headline detail

| Party | Seats | % of seats |
| --- | ---: | ---: |
| Reform | 1,595 | 30.8% |
| Labour | 896 | 17.3% |
| Lib Dem | 875 | 16.9% |
| Green | 667 | 12.9% |
| Conservative | 551 | 10.6% |
| Other | 333 | 6.4% |
| Independent | 263 | 5.1% |

- **4,787 seats** from ward-level bottom-up projection
- **393 seats** from council-level top-down projection for reorg councils

## Results by confidence tier

| Confidence | Labour | Conservative | Lib Dem | Green | Reform | Independent | Other | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| high | 779 | 429 | 644 | 536 | 907 | 161 | 253 | 3,709 |
| low | 5 | 66 | 87 | 55 | 167 | 5 | 8 | 393 |
| medium | 24 | 12 | 44 | 37 | 145 | 48 | 20 | 330 |
| medium-low | 88 | 44 | 100 | 39 | 376 | 49 | 52 | 748 |

Confidence tiers:
- **high**: ward-level projection using scheduled priors and current boundaries
- **medium**: ward-level with some wards using boundary-substring fallback
  (2026 ward inheriting 2022 priors from predecessor ward via name match)
- **medium-low**: ward-level with some wards using LAD-average fallback
- **low**: council-down regional projection (reorg councils only)

## Per-council projections

| Council | Total | Winner | Control | Labour | Conservative | Lib Dem | Green | Reform | Independent | Other | Method | Confidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| adur | 14 | Reform | Reform | 1 | 0 | 1 | 1 | 9 | 1 | 1 | bottom up ward | high |
| barking-and-dagenham | 51 | Labour | Labour | 39 | 0 | 0 | 4 | 4 | 2 | 2 | bottom up ward | high |
| barnet | 63 | Labour | Labour | 37 | 15 | 3 | 0 | 0 | 3 | 5 | bottom up ward | high |
| barnsley | 63 | Reform | Reform | 2 | 0 | 7 | 0 | 48 | 4 | 2 | bottom up ward | medium-low |
| basildon | 14 | Reform | Reform | 1 | 2 | 0 | 0 | 10 | 1 | 0 | bottom up ward | high |
| basingstoke-and-deane | 19 | Other | NOC | 0 | 2 | 5 | 1 | 4 | 1 | 6 | bottom up ward | high |
| bexley | 45 | Conservative | NOC | 7 | 16 | 0 | 7 | 14 | 0 | 1 | bottom up ward | high |
| birmingham | 101 | Labour | NOC | 28 | 9 | 13 | 5 | 23 | 16 | 7 | bottom up ward | high |
| blackburn-with-darwen | 17 | Reform | Reform | 0 | 0 | 0 | 0 | 11 | 6 | 0 | bottom up ward | high |
| bolton | 20 | Reform | Reform | 0 | 2 | 3 | 2 | 12 | 0 | 1 | bottom up ward | high |
| bradford | 87 | Reform | NOC | 9 | 1 | 7 | 9 | 36 | 15 | 10 | bottom up ward | medium-low |
| brent | 57 | Labour | Labour | 33 | 2 | 5 | 7 | 0 | 6 | 4 | bottom up ward | high |
| brentwood | 14 | Lib Dem | Lib Dem | 1 | 3 | 9 | 0 | 1 | 0 | 0 | bottom up ward | high |
| bromley | 58 | Conservative | Conservative | 10 | 30 | 6 | 1 | 8 | 0 | 3 | bottom up ward | high |
| broxbourne | 10 | Reform | Reform | 1 | 1 | 0 | 0 | 8 | 0 | 0 | bottom up ward | high |
| burnley | 15 | Reform | Reform | 0 | 0 | 2 | 1 | 8 | 4 | 0 | bottom up ward | high |
| bury | 16 | Reform | NOC | 4 | 1 | 0 | 0 | 7 | 0 | 4 | bottom up ward | high |
| calderdale | 54 | Reform | NOC | 10 | 5 | 6 | 3 | 18 | 5 | 7 | bottom up ward | medium-low |
| cambridge | 15 | Green | NOC | 4 | 0 | 3 | 7 | 0 | 0 | 1 | bottom up ward | high |
| camden | 55 | Labour | Labour | 32 | 2 | 7 | 8 | 0 | 1 | 5 | bottom up ward | high |
| cannock-chase | 13 | Reform | Reform | 0 | 0 | 0 | 1 | 12 | 0 | 0 | bottom up ward | high |
| cheltenham | 20 | Lib Dem | Lib Dem | 0 | 0 | 18 | 2 | 0 | 0 | 0 | bottom up ward | high |
| cherwell | 18 | Lib Dem | NOC | 0 | 2 | 8 | 1 | 4 | 2 | 1 | bottom up ward | high |
| chorley | 14 | Reform | Reform | 3 | 0 | 0 | 1 | 9 | 0 | 1 | bottom up ward | high |
| city-of-lincoln | 11 | Reform | Reform | 2 | 0 | 2 | 0 | 7 | 0 | 0 | bottom up ward | high |
| city-of-london-alder | 1 | Independent | Independent | 0 | 0 | 0 | 0 | 0 | 1 | 0 | bottom up ward | high |
| colchester | 17 | Lib Dem | NOC | 2 | 2 | 6 | 1 | 5 | 0 | 1 | bottom up ward | high |
| coventry | 54 | Reform | NOC | 14 | 2 | 2 | 6 | 15 | 2 | 13 | bottom up ward | medium-low |
| crawley | 13 | Reform | NOC | 2 | 2 | 1 | 0 | 6 | 0 | 2 | bottom up ward | high |
| croydon | 70 | Conservative | NOC | 6 | 33 | 4 | 9 | 11 | 2 | 5 | bottom up ward | high |
| dudley | 25 | Reform | Reform | 1 | 0 | 1 | 0 | 21 | 1 | 1 | bottom up ward | high |
| ealing | 70 | Labour | Labour | 39 | 0 | 7 | 10 | 1 | 4 | 9 | bottom up ward | high |
| east-surrey | 72 | Reform | NOC | 0 | 9 | 24 | 8 | 28 | 1 | 2 | council down regional | low |
| east-sussex | 50 | Reform | NOC | 0 | 7 | 12 | 8 | 21 | 2 | 0 | bottom up ward | high |
| eastleigh | 15 | Lib Dem | Lib Dem | 0 | 0 | 14 | 0 | 0 | 1 | 0 | bottom up ward | high |
| enfield | 63 | Labour | NOC | 31 | 16 | 0 | 7 | 1 | 3 | 5 | bottom up ward | high |
| epping-forest | 18 | Conservative | NOC | 0 | 7 | 3 | 1 | 3 | 0 | 4 | bottom up ward | high |
| essex | 39 | Reform | Reform | 0 | 7 | 6 | 1 | 23 | 0 | 2 | bottom up ward | high |
| essex | 77 | Reform | NOC | 2 | 15 | 12 | 9 | 37 | 1 | 1 | council down regional | low |
| exeter | 14 | Green | NOC | 1 | 1 | 2 | 4 | 3 | 1 | 2 | bottom up ward | high |
| fareham | 16 | Lib Dem | NOC | 0 | 3 | 7 | 0 | 6 | 0 | 0 | bottom up ward | high |
| gateshead | 66 | Reform | NOC | 12 | 0 | 13 | 4 | 33 | 0 | 4 | bottom up ward | medium |
| gosport | 14 | Lib Dem | Lib Dem | 0 | 2 | 8 | 0 | 4 | 0 | 0 | bottom up ward | high |
| greenwich | 55 | Other | NOC | 3 | 4 | 0 | 17 | 3 | 3 | 25 | bottom up ward | high |
| hackney | 57 | Green | Green | 9 | 5 | 0 | 32 | 3 | 3 | 5 | bottom up ward | high |
| halton | 19 | Reform | Reform | 1 | 0 | 2 | 0 | 16 | 0 | 0 | bottom up ward | high |
| hammersmith-and-fulham | 50 | Labour | Labour | 32 | 4 | 1 | 13 | 0 | 0 | 0 | bottom up ward | high |
| hampshire | 78 | Conservative | NOC | 2 | 29 | 26 | 0 | 21 | 0 | 0 | bottom up ward | high |
| haringey | 57 | Labour | NOC | 26 | 0 | 11 | 13 | 5 | 0 | 2 | bottom up ward | high |
| harlow | 11 | Reform | Reform | 0 | 0 | 0 | 0 | 11 | 0 | 0 | bottom up ward | high |
| harrow | 55 | Conservative | NOC | 18 | 23 | 5 | 6 | 1 | 0 | 2 | bottom up ward | high |
| hart | 11 | Lib Dem | NOC | 0 | 2 | 5 | 0 | 1 | 0 | 3 | bottom up ward | high |
| hartlepool | 12 | Reform | Reform | 0 | 1 | 0 | 0 | 9 | 1 | 1 | bottom up ward | high |
| hastings | 17 | Green | NOC | 1 | 0 | 0 | 8 | 7 | 0 | 1 | bottom up ward | high |
| havant | 12 | Reform | Reform | 1 | 0 | 2 | 1 | 8 | 0 | 0 | bottom up ward | high |
| havering | 55 | Reform | NOC | 2 | 12 | 0 | 0 | 21 | 1 | 19 | bottom up ward | high |
| hillingdon | 53 | Conservative | Conservative | 16 | 27 | 0 | 3 | 0 | 3 | 4 | bottom up ward | high |
| hounslow | 62 | Labour | NOC | 31 | 1 | 1 | 21 | 0 | 5 | 3 | bottom up ward | high |
| huntingdonshire | 52 | Reform | NOC | 1 | 9 | 13 | 3 | 21 | 4 | 1 | bottom up ward | high |
| hyndburn | 11 | Reform | Reform | 0 | 0 | 0 | 0 | 8 | 1 | 2 | bottom up ward | high |
| ipswich | 16 | Reform | Reform | 3 | 0 | 1 | 1 | 11 | 0 | 0 | bottom up ward | high |
| isle-of-wight | 39 | Reform | Reform | 0 | 3 | 2 | 1 | 24 | 8 | 1 | bottom up ward | high |
| islington | 51 | Labour | NOC | 21 | 0 | 0 | 19 | 0 | 3 | 8 | bottom up ward | high |
| kensington-and-chelsea | 50 | Conservative | NOC | 7 | 24 | 2 | 9 | 2 | 2 | 4 | bottom up ward | high |
| kingston-upon-hull | 19 | Lib Dem | Lib Dem | 0 | 0 | 11 | 0 | 7 | 0 | 1 | bottom up ward | high |
| kingston-upon-thames | 48 | Lib Dem | Lib Dem | 0 | 1 | 39 | 3 | 3 | 2 | 0 | bottom up ward | high |
| kirklees | 69 | Independent | NOC | 5 | 1 | 7 | 9 | 21 | 22 | 4 | bottom up ward | medium |
| knowsley | 16 | Reform | Reform | 1 | 0 | 1 | 1 | 12 | 0 | 1 | bottom up ward | high |
| lambeth | 63 | Green | Green | 5 | 0 | 2 | 42 | 2 | 2 | 10 | bottom up ward | high |
| leeds | 36 | Reform | NOC | 2 | 5 | 3 | 10 | 14 | 0 | 2 | bottom up ward | high |
| lewisham | 54 | Green | Green | 7 | 0 | 0 | 33 | 3 | 2 | 9 | bottom up ward | high |
| manchester | 32 | Green | NOC | 7 | 0 | 2 | 11 | 8 | 2 | 2 | bottom up ward | high |
| merton | 57 | Labour | Labour | 30 | 3 | 14 | 6 | 1 | 1 | 2 | bottom up ward | high |
| milton-keynes | 60 | Lib Dem | NOC | 7 | 6 | 28 | 0 | 16 | 2 | 1 | bottom up ward | medium-low |
| newcastle-under-lyme | 44 | Reform | Reform | 2 | 7 | 2 | 1 | 31 | 0 | 1 | bottom up ward | high |
| newcastle-upon-tyne | 78 | Lib Dem | NOC | 6 | 1 | 21 | 16 | 21 | 7 | 6 | bottom up ward | medium |
| newham | 66 | Labour | NOC | 20 | 0 | 0 | 20 | 8 | 7 | 11 | bottom up ward | high |
| norfolk | 66 | Reform | Reform | 0 | 7 | 9 | 7 | 41 | 1 | 1 | bottom up ward | high |
| norfolk | 84 | Reform | NOC | 2 | 17 | 14 | 13 | 36 | 1 | 1 | council down regional | low |
| north-east-lincolnshire | 15 | Reform | Reform | 0 | 2 | 2 | 0 | 9 | 2 | 0 | bottom up ward | high |
| north-tyneside | 20 | Labour | Labour | 13 | 1 | 0 | 1 | 4 | 1 | 0 | bottom up ward | high |
| norwich | 14 | Green | Green | 1 | 0 | 1 | 8 | 2 | 0 | 2 | bottom up ward | high |
| nuneaton-and-bedworth | 19 | Reform | Reform | 1 | 0 | 0 | 1 | 17 | 0 | 0 | bottom up ward | high |
| oldham | 20 | Reform | NOC | 0 | 0 | 5 | 0 | 9 | 5 | 1 | bottom up ward | high |
| oxford | 24 | Green | NOC | 5 | 0 | 5 | 7 | 2 | 2 | 3 | bottom up ward | high |
| pendle | 10 | Reform | NOC | 0 | 0 | 2 | 0 | 4 | 4 | 0 | bottom up ward | high |
| peterborough | 18 | Reform | Reform | 0 | 0 | 2 | 2 | 10 | 2 | 2 | bottom up ward | high |
| plymouth | 19 | Reform | Reform | 1 | 0 | 0 | 4 | 12 | 0 | 2 | bottom up ward | high |
| portsmouth | 14 | Lib Dem | NOC | 1 | 0 | 7 | 0 | 6 | 0 | 0 | bottom up ward | high |
| preston | 16 | Lib Dem | NOC | 4 | 0 | 7 | 0 | 3 | 1 | 1 | bottom up ward | high |
| reading | 17 | Labour | NOC | 6 | 2 | 1 | 3 | 4 | 0 | 1 | bottom up ward | high |
| redbridge | 63 | Labour | Labour | 45 | 5 | 1 | 3 | 1 | 5 | 3 | bottom up ward | high |
| redditch | 9 | Reform | Reform | 1 | 0 | 0 | 1 | 7 | 0 | 0 | bottom up ward | high |
| richmond-upon-thames | 54 | Lib Dem | Lib Dem | 0 | 0 | 40 | 12 | 1 | 1 | 0 | bottom up ward | high |
| rochdale | 20 | Reform | Reform | 0 | 1 | 1 | 0 | 14 | 1 | 3 | bottom up ward | high |
| rochford | 15 | Reform | Reform | 0 | 0 | 5 | 0 | 9 | 1 | 0 | bottom up ward | high |
| rugby | 15 | Lib Dem | NOC | 1 | 2 | 6 | 0 | 6 | 0 | 0 | bottom up ward | high |
| rushmoor | 14 | Lib Dem | NOC | 3 | 2 | 4 | 0 | 4 | 0 | 1 | bottom up ward | high |
| salford | 21 | Reform | Reform | 9 | 1 | 0 | 0 | 11 | 0 | 0 | bottom up ward | high |
| sandwell | 72 | Reform | Reform | 14 | 0 | 2 | 0 | 51 | 4 | 1 | bottom up ward | medium-low |
| sefton | 66 | Reform | NOC | 24 | 0 | 12 | 0 | 25 | 0 | 5 | bottom up ward | medium-low |
| sheffield | 30 | Reform | NOC | 1 | 0 | 9 | 8 | 10 | 2 | 0 | bottom up ward | high |
| solihull | 51 | Conservative | NOC | 0 | 21 | 10 | 15 | 5 | 0 | 0 | bottom up ward | medium-low |
| south-cambridgeshire | 45 | Lib Dem | Lib Dem | 0 | 2 | 43 | 0 | 0 | 0 | 0 | bottom up ward | high |
| south-tyneside | 54 | Reform | NOC | 1 | 10 | 0 | 8 | 18 | 17 | 0 | bottom up ward | medium |
| southampton | 17 | Reform | Reform | 4 | 0 | 2 | 2 | 9 | 0 | 0 | bottom up ward | high |
| southend-on-sea | 17 | Reform | Reform | 3 | 0 | 2 | 2 | 9 | 1 | 0 | bottom up ward | high |
| southwark | 63 | Green | NOC | 21 | 0 | 7 | 23 | 3 | 2 | 7 | bottom up ward | high |
| st-albans | 22 | Lib Dem | Lib Dem | 0 | 0 | 20 | 2 | 0 | 0 | 0 | bottom up ward | high |
| st-helens | 46 | Reform | Reform | 0 | 2 | 4 | 8 | 30 | 2 | 0 | bottom up ward | high |
| stevenage | 14 | Other | NOC | 0 | 1 | 2 | 0 | 5 | 0 | 6 | bottom up ward | high |
| stockport | 21 | Lib Dem | Lib Dem | 1 | 0 | 11 | 1 | 4 | 1 | 3 | bottom up ward | high |
| suffolk | 36 | Reform | NOC | 0 | 10 | 3 | 6 | 16 | 1 | 0 | bottom up ward | high |
| suffolk | 70 | Reform | NOC | 1 | 14 | 7 | 15 | 31 | 1 | 1 | council down regional | low |
| sunderland | 75 | Reform | Reform | 1 | 0 | 9 | 0 | 60 | 2 | 3 | bottom up ward | medium-low |
| sutton | 55 | Lib Dem | Lib Dem | 3 | 7 | 40 | 0 | 1 | 4 | 0 | bottom up ward | high |
| swindon | 57 | Reform | Reform | 1 | 1 | 13 | 6 | 29 | 0 | 7 | bottom up ward | medium-low |
| tameside | 19 | Reform | Reform | 1 | 0 | 0 | 2 | 16 | 0 | 0 | bottom up ward | high |
| tamworth | 9 | Reform | Reform | 0 | 0 | 0 | 0 | 9 | 0 | 0 | bottom up ward | high |
| three-rivers | 13 | Lib Dem | Lib Dem | 1 | 2 | 8 | 1 | 1 | 0 | 0 | bottom up ward | high |
| thurrock | 49 | Reform | Reform | 5 | 1 | 1 | 0 | 39 | 3 | 0 | bottom up ward | medium-low |
| tower-hamlets | 45 | Green | Green | 11 | 0 | 1 | 23 | 1 | 5 | 4 | bottom up ward | high |
| trafford | 21 | Labour | NOC | 9 | 2 | 3 | 4 | 3 | 0 | 0 | bottom up ward | high |
| tunbridge-wells | 15 | Lib Dem | Lib Dem | 1 | 2 | 10 | 0 | 1 | 0 | 1 | bottom up ward | high |
| wakefield | 63 | Reform | Reform | 0 | 0 | 3 | 0 | 52 | 2 | 6 | bottom up ward | medium |
| walsall | 60 | Reform | Reform | 1 | 7 | 3 | 0 | 34 | 12 | 3 | bottom up ward | medium-low |
| waltham-forest | 60 | Green | NOC | 16 | 7 | 2 | 22 | 4 | 4 | 5 | bottom up ward | high |
| wandsworth | 58 | Labour | Labour | 30 | 8 | 0 | 12 | 2 | 2 | 4 | bottom up ward | high |
| watford | 12 | Lib Dem | Lib Dem | 1 | 0 | 11 | 0 | 0 | 0 | 0 | bottom up ward | high |
| welwyn-hatfield | 17 | Labour | NOC | 6 | 3 | 5 | 1 | 2 | 0 | 0 | bottom up ward | high |
| west-lancashire | 15 | Reform | Reform | 2 | 0 | 0 | 0 | 10 | 0 | 3 | bottom up ward | high |
| west-oxfordshire | 16 | Lib Dem | Lib Dem | 0 | 0 | 11 | 1 | 2 | 0 | 2 | bottom up ward | high |
| west-surrey | 90 | Reform | NOC | 0 | 11 | 30 | 10 | 35 | 1 | 3 | council down regional | low |
| west-sussex | 70 | Reform | NOC | 2 | 12 | 19 | 2 | 34 | 1 | 0 | bottom up ward | high |
| westminster | 54 | Labour | Labour | 34 | 15 | 3 | 0 | 0 | 1 | 1 | bottom up ward | high |
| wigan | 25 | Reform | Reform | 0 | 0 | 0 | 0 | 24 | 0 | 1 | bottom up ward | high |
| winchester | 15 | Lib Dem | Lib Dem | 0 | 0 | 14 | 1 | 0 | 0 | 0 | bottom up ward | high |
| wokingham | 19 | Lib Dem | Lib Dem | 1 | 4 | 14 | 0 | 0 | 0 | 0 | bottom up ward | high |
| wolverhampton | 21 | Reform | Reform | 3 | 1 | 0 | 0 | 13 | 1 | 3 | bottom up ward | high |
| worthing | 13 | Reform | NOC | 4 | 1 | 1 | 2 | 5 | 0 | 0 | bottom up ward | high |

## Reorg councils — detail

These councils use the council-down method. Results should be treated as
approximate; they depend on the 2021 source vote share + estimated drift
+ empirical seat-share conversion rather than ward-level modelling.

| Council | Source county | Party | Vote share (est.) | Seat share (est.) | Seats |
| --- | --- | --- | ---: | ---: | ---: |
| east-surrey | Surrey | Reform | 32.7% | 39.3% | 28 |
| east-surrey | Surrey | Lib Dem | 24.7% | 32.9% | 24 |
| east-surrey | Surrey | Conservative | 23.3% | 12.8% | 9 |
| east-surrey | Surrey | Green | 15.1% | 10.9% | 8 |
| east-surrey | Surrey | Other | 4.3% | 3.0% | 2 |
| east-surrey | Surrey | Independent | 0.0% | 1.2% | 1 |
| east-surrey | Surrey | Labour | 0.0% | 0.0% | 0 |
| essex | Essex | Reform | 34.6% | 48.2% | 37 |
| essex | Essex | Conservative | 31.5% | 20.0% | 15 |
| essex | Essex | Lib Dem | 13.5% | 15.0% | 12 |
| essex | Essex | Green | 15.5% | 12.2% | 9 |
| essex | Essex | Labour | 5.0% | 2.0% | 2 |
| essex | Essex | Independent | 0.0% | 1.3% | 1 |
| essex | Essex | Other | 0.0% | 1.3% | 1 |
| norfolk | Norfolk | Reform | 31.6% | 42.6% | 36 |
| norfolk | Norfolk | Conservative | 29.1% | 19.8% | 17 |
| norfolk | Norfolk | Lib Dem | 13.8% | 16.6% | 14 |
| norfolk | Norfolk | Green | 19.3% | 16.2% | 13 |
| norfolk | Norfolk | Labour | 6.2% | 2.0% | 2 |
| norfolk | Norfolk | Independent | 0.0% | 1.4% | 1 |
| norfolk | Norfolk | Other | 0.0% | 1.4% | 1 |
| suffolk | Suffolk | Reform | 31.3% | 44.1% | 31 |
| suffolk | Suffolk | Green | 24.1% | 21.5% | 15 |
| suffolk | Suffolk | Conservative | 28.5% | 20.5% | 14 |
| suffolk | Suffolk | Lib Dem | 8.6% | 9.2% | 7 |
| suffolk | Suffolk | Labour | 7.4% | 1.9% | 1 |
| suffolk | Suffolk | Independent | 0.0% | 1.4% | 1 |
| suffolk | Suffolk | Other | 0.0% | 1.5% | 1 |
| west-surrey | Surrey | Reform | 32.7% | 39.3% | 35 |
| west-surrey | Surrey | Lib Dem | 24.7% | 32.9% | 30 |
| west-surrey | Surrey | Conservative | 23.3% | 12.8% | 11 |
| west-surrey | Surrey | Green | 15.1% | 10.9% | 10 |
| west-surrey | Surrey | Other | 4.3% | 3.0% | 3 |
| west-surrey | Surrey | Independent | 0.0% | 1.2% | 1 |
| west-surrey | Surrey | Labour | 0.0% | 0.0% | 0 |

## Methodology

**Bottom-up ward-level projection (`mrp_national` model)**:
A LightGBM vote-share model is fit per party on historical scheduled local
elections (2021-2025 cycle). Features include 2022-era priors, demographic
aggregates from 2021 census, geographic categoricals, and area type.
Monotonic constraints ensure predictions respect own-party prior levels.
Predictions for 2026 are produced per (ward, party), then adjusted using
a by-election residual signal (national + regional drift since May 2025,
with α=0.5). Candidates are ranked with an empirical decay factor derived
from historical multi-seat contests (δ=0.5, modest decay
allows split results in close races), and top N candidates win.

**Council-down projection (reorg councils)**:
For 5 councils undergoing 2026 local government reorganisation where ward
boundaries don't yet exist in ONS lookups, we aggregate at the council
level. We start with the source county's 2021 vote share (Surrey, Essex,
Norfolk, Suffolk), apply a 2021→2025 drift calibrated from counties that
had elections in both years, apply by-election drift since May 2025, and
convert to seat counts using an empirical vote-to-seat curve fit from
2025 county council results.

**MRP poll overlay scenario**:
For the 45 councils covered by YouGov council-level MRP polls (London +
West Midlands), vote shares are converted to seats via largest-remainder
proportional allocation using each council's total seat count. Independent
and Other shares are split evenly from the combined MRP category. All
other councils use the primary forecast's seat projections unchanged.

## Notes and limitations

- **Boundary review impact**: 131 wards (~2,500 seats) sit in councils that
  had boundary reviews for 2026. Where possible, 2022 priors were inherited
  from predecessor wards via name matching (boundary_substring tier). Where
  not possible, LAD-average demographics and priors were used (lad_average
  tier). See per-council table for affected councils.
- **Surrey reorg**: East Surrey and West Surrey receive identical projections
  under v1 because we lack data on which source districts map to which new
  council. Manual reconciliation when the final LGR boundaries are published
  will improve this.
- **Updater α=0.5**: by-election residuals are applied at half-strength to
  account for (a) by-elections' lower turnout vs scheduled, (b) protest-skew
  of by-election electorates, and (c) aggregation noise. This is tunable.
