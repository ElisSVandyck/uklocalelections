# UK 2026 Local Elections — Seat Projection

_Generated: 2026-05-06 22:03_
_Headline scenario: **mrp_national** model (δ=0.5)_

## Headline

**Total seats projected: 5,185** across 137 councils.

| Party | Seats | % of seats |
| --- | ---: | ---: |
| Reform | 1,544 | 29.8% |
| Lib Dem | 980 | 18.9% |
| Labour | 906 | 17.5% |
| Green | 673 | 13.0% |
| Conservative | 497 | 9.6% |
| Other | 314 | 6.1% |
| Independent | 271 | 5.2% |

The headline uses a hybrid approach:
- **4,791 seats** from ward-level bottom-up projection
- **394 seats** from council-level top-down projection for 5 reorg councils (East Surrey, West Surrey, Essex, Norfolk, Suffolk) where ward boundaries for 2026 are not yet published

## Methodology

The pipeline combines two projection methods:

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

## Results by confidence tier

| Confidence | Labour | Conservative | Lib Dem | Green | Reform | Independent | Other | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| high | 801 | 377 | 717 | 542 | 864 | 169 | 240 | 3,710 |
| low | 5 | 70 | 95 | 53 | 157 | 5 | 9 | 394 |
| medium | 28 | 12 | 49 | 36 | 140 | 47 | 18 | 330 |
| medium-low | 72 | 38 | 119 | 42 | 383 | 50 | 47 | 751 |

Confidence tiers:
- **high**: ward-level projection using scheduled priors and current boundaries
- **medium**: ward-level with some wards using boundary-substring fallback
  (2026 ward inheriting 2022 priors from predecessor ward via name match)
- **medium-low**: ward-level with some wards using LAD-average fallback
- **low**: council-down regional projection (reorg councils only)

## Per-council projections

| Council | Total | Winner | Labour | Conservative | Lib Dem | Green | Reform | Independent | Other | Method | Confidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| adur | 14 | Reform | 1 | 0 | 1 | 1 | 9 | 1 | 1 | bottom up ward | high |
| barking-and-dagenham | 51 | Labour | 41 | 0 | 0 | 5 | 1 | 2 | 2 | bottom up ward | high |
| barnet | 63 | Labour | 36 | 13 | 5 | 0 | 0 | 4 | 5 | bottom up ward | high |
| barnsley | 63 | Reform | 2 | 0 | 9 | 0 | 47 | 3 | 2 | bottom up ward | medium-low |
| basildon | 14 | Reform | 1 | 1 | 1 | 0 | 10 | 1 | 0 | bottom up ward | high |
| basingstoke-and-deane | 19 | Other | 0 | 2 | 5 | 1 | 4 | 1 | 6 | bottom up ward | high |
| bexley | 45 | Reform | 8 | 12 | 0 | 7 | 17 | 0 | 1 | bottom up ward | high |
| birmingham | 101 | Labour | 28 | 8 | 14 | 5 | 24 | 16 | 6 | bottom up ward | high |
| blackburn-with-darwen | 17 | Reform | 0 | 0 | 0 | 0 | 9 | 8 | 0 | bottom up ward | high |
| bolton | 20 | Reform | 0 | 2 | 3 | 3 | 11 | 0 | 1 | bottom up ward | high |
| bradford | 90 | Reform | 6 | 1 | 12 | 10 | 37 | 15 | 9 | bottom up ward | medium-low |
| brent | 57 | Labour | 36 | 2 | 5 | 5 | 0 | 6 | 3 | bottom up ward | high |
| brentwood | 14 | Lib Dem | 0 | 4 | 10 | 0 | 0 | 0 | 0 | bottom up ward | high |
| bromley | 58 | Conservative | 11 | 28 | 6 | 1 | 9 | 0 | 3 | bottom up ward | high |
| broxbourne | 10 | Reform | 1 | 1 | 0 | 0 | 8 | 0 | 0 | bottom up ward | high |
| burnley | 15 | Reform | 0 | 0 | 3 | 1 | 7 | 4 | 0 | bottom up ward | high |
| bury | 16 | Reform | 5 | 1 | 0 | 0 | 7 | 0 | 3 | bottom up ward | high |
| calderdale | 54 | Reform | 9 | 5 | 7 | 3 | 19 | 4 | 7 | bottom up ward | medium-low |
| cambridge | 15 | Green | 3 | 0 | 4 | 7 | 0 | 0 | 1 | bottom up ward | high |
| camden | 55 | Labour | 31 | 1 | 8 | 9 | 0 | 1 | 5 | bottom up ward | high |
| cannock-chase | 13 | Reform | 0 | 0 | 0 | 1 | 12 | 0 | 0 | bottom up ward | high |
| cheltenham | 20 | Lib Dem | 0 | 0 | 18 | 2 | 0 | 0 | 0 | bottom up ward | high |
| cherwell | 18 | Lib Dem | 0 | 2 | 9 | 1 | 2 | 2 | 2 | bottom up ward | high |
| chorley | 14 | Reform | 3 | 0 | 0 | 1 | 9 | 0 | 1 | bottom up ward | high |
| city-of-lincoln | 11 | Reform | 3 | 0 | 2 | 0 | 6 | 0 | 0 | bottom up ward | high |
| city-of-london-alder | 1 | Independent | 0 | 0 | 0 | 0 | 0 | 1 | 0 | bottom up ward | high |
| colchester | 17 | Lib Dem | 2 | 2 | 6 | 1 | 5 | 0 | 1 | bottom up ward | high |
| coventry | 54 | Reform | 12 | 2 | 3 | 6 | 16 | 2 | 13 | bottom up ward | medium-low |
| crawley | 13 | Reform | 2 | 2 | 1 | 0 | 6 | 0 | 2 | bottom up ward | high |
| croydon | 70 | Conservative | 7 | 30 | 6 | 12 | 9 | 1 | 5 | bottom up ward | high |
| dudley | 25 | Reform | 1 | 0 | 1 | 0 | 21 | 1 | 1 | bottom up ward | high |
| ealing | 70 | Labour | 42 | 0 | 8 | 7 | 1 | 4 | 8 | bottom up ward | high |
| east-surrey | 72 | Reform | 0 | 10 | 25 | 7 | 26 | 1 | 3 | council down regional | low |
| east-sussex | 50 | Reform | 0 | 7 | 15 | 8 | 18 | 2 | 0 | bottom up ward | high |
| eastleigh | 15 | Lib Dem | 0 | 0 | 14 | 0 | 0 | 1 | 0 | bottom up ward | high |
| enfield | 63 | Labour | 32 | 16 | 1 | 5 | 0 | 3 | 6 | bottom up ward | high |
| epping-forest | 18 | Conservative | 0 | 5 | 3 | 1 | 5 | 0 | 4 | bottom up ward | high |
| essex | 39 | Reform | 0 | 6 | 10 | 1 | 21 | 0 | 1 | bottom up ward | high |
| essex | 78 | Reform | 2 | 16 | 14 | 9 | 35 | 1 | 1 | council down regional | low |
| exeter | 14 | Green | 2 | 1 | 3 | 4 | 2 | 1 | 1 | bottom up ward | high |
| fareham | 16 | Lib Dem | 0 | 3 | 9 | 0 | 4 | 0 | 0 | bottom up ward | high |
| gateshead | 66 | Reform | 13 | 0 | 16 | 3 | 31 | 0 | 3 | bottom up ward | medium |
| gosport | 14 | Lib Dem | 0 | 2 | 9 | 0 | 3 | 0 | 0 | bottom up ward | high |
| greenwich | 55 | Other | 4 | 3 | 0 | 15 | 5 | 3 | 25 | bottom up ward | high |
| hackney | 57 | Green | 14 | 3 | 1 | 30 | 4 | 3 | 2 | bottom up ward | high |
| halton | 19 | Reform | 1 | 0 | 2 | 0 | 16 | 0 | 0 | bottom up ward | high |
| hammersmith-and-fulham | 50 | Labour | 35 | 3 | 1 | 11 | 0 | 0 | 0 | bottom up ward | high |
| hampshire | 78 | Lib Dem | 2 | 27 | 30 | 0 | 19 | 0 | 0 | bottom up ward | high |
| haringey | 57 | Labour | 28 | 0 | 12 | 11 | 4 | 0 | 2 | bottom up ward | high |
| harlow | 11 | Reform | 0 | 0 | 0 | 0 | 11 | 0 | 0 | bottom up ward | high |
| harrow | 55 | Conservative | 19 | 23 | 4 | 6 | 1 | 0 | 2 | bottom up ward | high |
| hart | 11 | Lib Dem | 0 | 1 | 6 | 0 | 1 | 0 | 3 | bottom up ward | high |
| hartlepool | 12 | Reform | 0 | 1 | 0 | 0 | 9 | 1 | 1 | bottom up ward | high |
| hastings | 17 | Green | 1 | 0 | 0 | 8 | 8 | 0 | 0 | bottom up ward | high |
| havant | 12 | Reform | 1 | 0 | 2 | 2 | 7 | 0 | 0 | bottom up ward | high |
| havering | 55 | Reform | 2 | 12 | 0 | 0 | 21 | 2 | 18 | bottom up ward | high |
| hillingdon | 53 | Conservative | 17 | 26 | 0 | 3 | 0 | 3 | 4 | bottom up ward | high |
| hounslow | 62 | Labour | 34 | 0 | 2 | 19 | 0 | 4 | 3 | bottom up ward | high |
| huntingdonshire | 52 | Reform | 1 | 8 | 16 | 3 | 18 | 5 | 1 | bottom up ward | high |
| hyndburn | 11 | Reform | 0 | 0 | 0 | 0 | 8 | 1 | 2 | bottom up ward | high |
| ipswich | 16 | Reform | 3 | 0 | 1 | 1 | 11 | 0 | 0 | bottom up ward | high |
| isle-of-wight | 39 | Reform | 0 | 4 | 3 | 2 | 20 | 9 | 1 | bottom up ward | high |
| islington | 51 | Labour | 23 | 0 | 0 | 17 | 0 | 5 | 6 | bottom up ward | high |
| kensington-and-chelsea | 50 | Conservative | 7 | 22 | 4 | 9 | 3 | 2 | 3 | bottom up ward | high |
| kingston-upon-hull | 19 | Lib Dem | 1 | 0 | 12 | 0 | 5 | 0 | 1 | bottom up ward | high |
| kingston-upon-thames | 48 | Lib Dem | 0 | 0 | 42 | 3 | 2 | 1 | 0 | bottom up ward | high |
| kirklees | 69 | Independent | 6 | 1 | 8 | 8 | 21 | 22 | 3 | bottom up ward | medium |
| knowsley | 16 | Reform | 1 | 0 | 1 | 2 | 11 | 0 | 1 | bottom up ward | high |
| lambeth | 63 | Green | 5 | 0 | 4 | 40 | 0 | 4 | 10 | bottom up ward | high |
| leeds | 36 | Reform | 3 | 4 | 3 | 10 | 14 | 0 | 2 | bottom up ward | high |
| lewisham | 54 | Green | 5 | 0 | 2 | 37 | 2 | 2 | 6 | bottom up ward | high |
| manchester | 32 | Green | 7 | 0 | 2 | 12 | 7 | 2 | 2 | bottom up ward | high |
| merton | 57 | Labour | 28 | 1 | 17 | 7 | 1 | 1 | 2 | bottom up ward | high |
| milton-keynes | 60 | Lib Dem | 8 | 4 | 29 | 0 | 16 | 2 | 1 | bottom up ward | medium-low |
| newcastle-under-lyme | 44 | Reform | 3 | 7 | 2 | 1 | 30 | 0 | 1 | bottom up ward | high |
| newcastle-upon-tyne | 78 | Lib Dem | 5 | 0 | 22 | 17 | 20 | 7 | 7 | bottom up ward | medium |
| newham | 66 | Green | 15 | 0 | 0 | 22 | 8 | 8 | 13 | bottom up ward | high |
| norfolk | 66 | Reform | 0 | 6 | 11 | 7 | 41 | 1 | 0 | bottom up ward | high |
| norfolk | 84 | Reform | 2 | 17 | 16 | 13 | 34 | 1 | 1 | council down regional | low |
| north-east-lincolnshire | 15 | Reform | 0 | 2 | 2 | 0 | 9 | 2 | 0 | bottom up ward | high |
| north-tyneside | 20 | Labour | 13 | 1 | 0 | 1 | 4 | 0 | 1 | bottom up ward | high |
| norwich | 14 | Green | 1 | 0 | 1 | 9 | 2 | 0 | 1 | bottom up ward | high |
| nuneaton-and-bedworth | 19 | Reform | 1 | 0 | 0 | 1 | 17 | 0 | 0 | bottom up ward | high |
| oldham | 20 | Reform | 1 | 0 | 5 | 0 | 9 | 5 | 0 | bottom up ward | high |
| oxford | 24 | Green | 5 | 0 | 5 | 7 | 2 | 2 | 3 | bottom up ward | high |
| pendle | 10 | Reform | 0 | 0 | 2 | 0 | 4 | 4 | 0 | bottom up ward | high |
| peterborough | 18 | Reform | 0 | 0 | 3 | 2 | 9 | 2 | 2 | bottom up ward | high |
| plymouth | 19 | Reform | 1 | 0 | 0 | 4 | 12 | 0 | 2 | bottom up ward | high |
| portsmouth | 14 | Lib Dem | 1 | 0 | 7 | 0 | 6 | 0 | 0 | bottom up ward | high |
| preston | 16 | Lib Dem | 4 | 0 | 7 | 0 | 3 | 1 | 1 | bottom up ward | high |
| reading | 17 | Labour | 5 | 2 | 1 | 3 | 4 | 0 | 2 | bottom up ward | high |
| redbridge | 63 | Labour | 45 | 5 | 2 | 3 | 1 | 4 | 3 | bottom up ward | high |
| redditch | 9 | Reform | 1 | 0 | 0 | 1 | 7 | 0 | 0 | bottom up ward | high |
| richmond-upon-thames | 54 | Lib Dem | 0 | 0 | 42 | 11 | 0 | 1 | 0 | bottom up ward | high |
| rochdale | 20 | Reform | 0 | 0 | 1 | 0 | 13 | 2 | 4 | bottom up ward | high |
| rochford | 15 | Reform | 0 | 0 | 5 | 0 | 9 | 1 | 0 | bottom up ward | high |
| rugby | 15 | Lib Dem | 3 | 2 | 6 | 0 | 4 | 0 | 0 | bottom up ward | high |
| rushmoor | 14 | Reform | 3 | 1 | 4 | 0 | 5 | 0 | 1 | bottom up ward | high |
| salford | 21 | Reform | 9 | 1 | 0 | 0 | 11 | 0 | 0 | bottom up ward | high |
| sandwell | 72 | Reform | 16 | 0 | 2 | 0 | 49 | 4 | 1 | bottom up ward | medium-low |
| sefton | 66 | Reform | 12 | 0 | 20 | 0 | 30 | 1 | 3 | bottom up ward | medium-low |
| sheffield | 30 | Lib Dem | 1 | 0 | 9 | 9 | 8 | 3 | 0 | bottom up ward | high |
| solihull | 51 | Conservative | 0 | 18 | 10 | 17 | 6 | 0 | 0 | bottom up ward | medium-low |
| south-cambridgeshire | 45 | Lib Dem | 0 | 0 | 45 | 0 | 0 | 0 | 0 | bottom up ward | high |
| south-tyneside | 54 | Reform | 2 | 11 | 0 | 8 | 17 | 16 | 0 | bottom up ward | medium |
| southampton | 17 | Reform | 3 | 0 | 3 | 2 | 9 | 0 | 0 | bottom up ward | high |
| southend-on-sea | 17 | Reform | 3 | 0 | 2 | 2 | 9 | 1 | 0 | bottom up ward | high |
| southwark | 63 | Green | 17 | 0 | 11 | 24 | 3 | 2 | 6 | bottom up ward | high |
| st-albans | 22 | Lib Dem | 0 | 0 | 20 | 2 | 0 | 0 | 0 | bottom up ward | high |
| st-helens | 46 | Reform | 0 | 3 | 4 | 10 | 27 | 2 | 0 | bottom up ward | high |
| stevenage | 14 | Reform | 0 | 1 | 2 | 0 | 6 | 0 | 5 | bottom up ward | high |
| stockport | 21 | Lib Dem | 1 | 0 | 12 | 1 | 3 | 1 | 3 | bottom up ward | high |
| suffolk | 36 | Reform | 1 | 9 | 4 | 6 | 15 | 1 | 0 | bottom up ward | high |
| suffolk | 70 | Reform | 1 | 15 | 8 | 15 | 29 | 1 | 1 | council down regional | low |
| sunderland | 75 | Reform | 0 | 0 | 9 | 0 | 61 | 2 | 3 | bottom up ward | medium-low |
| sutton | 55 | Lib Dem | 3 | 3 | 46 | 0 | 0 | 3 | 0 | bottom up ward | high |
| swindon | 57 | Reform | 1 | 0 | 14 | 6 | 31 | 0 | 5 | bottom up ward | medium-low |
| tameside | 19 | Reform | 1 | 0 | 0 | 2 | 15 | 1 | 0 | bottom up ward | high |
| tamworth | 10 | Reform | 0 | 0 | 0 | 0 | 10 | 0 | 0 | bottom up ward | high |
| three-rivers | 13 | Lib Dem | 1 | 2 | 8 | 1 | 1 | 0 | 0 | bottom up ward | high |
| thurrock | 49 | Reform | 5 | 1 | 1 | 0 | 36 | 6 | 0 | bottom up ward | medium-low |
| tower-hamlets | 45 | Green | 6 | 0 | 1 | 28 | 0 | 5 | 5 | bottom up ward | high |
| trafford | 21 | Labour | 8 | 2 | 3 | 4 | 4 | 0 | 0 | bottom up ward | high |
| tunbridge-wells | 15 | Lib Dem | 1 | 2 | 11 | 0 | 1 | 0 | 0 | bottom up ward | high |
| wakefield | 63 | Reform | 2 | 0 | 3 | 0 | 51 | 2 | 5 | bottom up ward | medium |
| walsall | 60 | Reform | 1 | 7 | 3 | 0 | 35 | 11 | 3 | bottom up ward | medium-low |
| waltham-forest | 60 | Green | 16 | 5 | 3 | 20 | 7 | 3 | 6 | bottom up ward | high |
| wandsworth | 58 | Labour | 34 | 3 | 0 | 14 | 1 | 2 | 4 | bottom up ward | high |
| watford | 12 | Lib Dem | 1 | 0 | 11 | 0 | 0 | 0 | 0 | bottom up ward | high |
| welwyn-hatfield | 17 | Labour | 6 | 3 | 5 | 1 | 2 | 0 | 0 | bottom up ward | high |
| west-lancashire | 15 | Reform | 2 | 0 | 0 | 0 | 10 | 0 | 3 | bottom up ward | high |
| west-oxfordshire | 16 | Lib Dem | 0 | 0 | 11 | 1 | 2 | 0 | 2 | bottom up ward | high |
| west-surrey | 90 | Reform | 0 | 12 | 32 | 9 | 33 | 1 | 3 | council down regional | low |
| west-sussex | 70 | Reform | 2 | 10 | 21 | 2 | 34 | 1 | 0 | bottom up ward | high |
| westminster | 54 | Labour | 35 | 13 | 3 | 1 | 0 | 1 | 1 | bottom up ward | high |
| wigan | 25 | Reform | 1 | 0 | 0 | 0 | 22 | 0 | 2 | bottom up ward | high |
| winchester | 15 | Lib Dem | 0 | 0 | 14 | 1 | 0 | 0 | 0 | bottom up ward | high |
| wokingham | 19 | Lib Dem | 2 | 3 | 14 | 0 | 0 | 0 | 0 | bottom up ward | high |
| wolverhampton | 21 | Reform | 3 | 1 | 0 | 0 | 12 | 2 | 3 | bottom up ward | high |
| worthing | 13 | Reform | 4 | 1 | 1 | 2 | 5 | 0 | 0 | bottom up ward | high |

## Reorg councils — detail

These councils use the council-down method. Results should be treated as
approximate; they depend on the 2021 source vote share + estimated drift
+ empirical seat-share conversion rather than ward-level modelling. When
MRP data or provisional LSOA→2026 ward mappings become available, these
projections should be revisited.

| Council | Source county | Party | Vote share (est.) | Seat share (est.) | Seats |
| --- | --- | --- | ---: | ---: | ---: |
| east-surrey | Surrey | Reform | 31.0% | 36.2% | 26 |
| east-surrey | Surrey | Lib Dem | 25.6% | 35.1% | 25 |
| east-surrey | Surrey | Conservative | 23.8% | 13.8% | 10 |
| east-surrey | Surrey | Green | 13.8% | 10.3% | 7 |
| east-surrey | Surrey | Other | 5.8% | 3.4% | 3 |
| east-surrey | Surrey | Independent | 0.0% | 1.2% | 1 |
| east-surrey | Surrey | Labour | 0.0% | 0.0% | 0 |
| essex | Essex | Reform | 33.3% | 45.5% | 35 |
| essex | Essex | Conservative | 32.4% | 21.0% | 16 |
| essex | Essex | Lib Dem | 14.8% | 17.3% | 14 |
| essex | Essex | Green | 14.2% | 11.4% | 9 |
| essex | Essex | Labour | 5.0% | 2.0% | 2 |
| essex | Essex | Independent | 0.0% | 1.3% | 1 |
| essex | Essex | Other | 0.3% | 1.5% | 1 |
| norfolk | Norfolk | Reform | 30.5% | 39.9% | 34 |
| norfolk | Norfolk | Conservative | 30.0% | 20.8% | 17 |
| norfolk | Norfolk | Lib Dem | 15.1% | 18.9% | 16 |
| norfolk | Norfolk | Green | 18.1% | 15.5% | 13 |
| norfolk | Norfolk | Labour | 6.2% | 2.0% | 2 |
| norfolk | Norfolk | Independent | 0.0% | 1.4% | 1 |
| norfolk | Norfolk | Other | 0.0% | 1.5% | 1 |
| suffolk | Suffolk | Reform | 30.2% | 41.4% | 29 |
| suffolk | Suffolk | Conservative | 29.4% | 21.6% | 15 |
| suffolk | Suffolk | Green | 23.1% | 20.9% | 15 |
| suffolk | Suffolk | Lib Dem | 9.9% | 11.2% | 8 |
| suffolk | Suffolk | Labour | 7.4% | 1.9% | 1 |
| suffolk | Suffolk | Independent | 0.0% | 1.5% | 1 |
| suffolk | Suffolk | Other | 0.0% | 1.5% | 1 |
| west-surrey | Surrey | Reform | 31.0% | 36.2% | 33 |
| west-surrey | Surrey | Lib Dem | 25.6% | 35.1% | 32 |
| west-surrey | Surrey | Conservative | 23.8% | 13.8% | 12 |
| west-surrey | Surrey | Green | 13.8% | 10.3% | 9 |
| west-surrey | Surrey | Other | 5.8% | 3.4% | 3 |
| west-surrey | Surrey | Independent | 0.0% | 1.2% | 1 |
| west-surrey | Surrey | Labour | 0.0% | 0.0% | 0 |

## Sensitivity

| Scenario | Labour | Conservative | Lib Dem | Green | Reform | Independent | Other | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 re-run (base) | 1,257 | 539 | 981 | 368 | 1,495 | 264 | 281 | 5,185 |
| 2025 + by-election drift (updated) | 1,126 | 682 | 968 | 447 | 1,554 | 185 | 223 | 5,185 |
| MRP + by-election + national bridge (mrp_national) | 906 | 497 | 980 | 673 | 1,544 | 271 | 314 | 5,185 |

## Notes and limitations

- **MRP enrichment pending**: The base and updated models rely on historical
  local election patterns and by-election drift. Adding constituency-level
  MRP polling data would allow calibration toward polling-grounded regional
  targets, especially valuable for reorg councils (low confidence).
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
