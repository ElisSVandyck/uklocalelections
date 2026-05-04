# UK 2026 Local Elections — Seat Projection

_Generated: 2026-04-19 23:17_
_Headline scenario: **updated** model (δ=0.333)_

## Headline

**Total seats projected: 5,185** across 137 councils.

| Party | Seats | % of seats |
| --- | ---: | ---: |
| Reform | 1,553 | 30.0% |
| Labour | 1,129 | 21.8% |
| Lib Dem | 968 | 18.7% |
| Conservative | 685 | 13.2% |
| Green | 455 | 8.8% |
| Other | 209 | 4.0% |
| Independent | 186 | 3.6% |

The headline uses a hybrid approach:
- **4,791 seats** from ward-level bottom-up projection
- **394 seats** from council-level top-down projection for 5 reorg councils (East Surrey, West Surrey, Essex, Norfolk, Suffolk) where ward boundaries for 2026 are not yet published

## Methodology

The pipeline combines two projection methods:

**Bottom-up ward-level projection (`updated` model)**:
A LightGBM vote-share model is fit per party on historical scheduled local
elections (2021-2025 cycle). Features include 2022-era priors, demographic
aggregates from 2021 census, geographic categoricals, and area type.
Monotonic constraints ensure predictions respect own-party prior levels.
Predictions for 2026 are produced per (ward, party), then adjusted using
a by-election residual signal (national + regional drift since May 2025,
with α=0.5). Candidates are ranked with an empirical decay factor derived
from historical multi-seat contests (δ=0.333, modest decay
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
| high | 1,009 | 529 | 702 | 339 | 864 | 107 | 160 | 3,710 |
| low | 5 | 70 | 95 | 53 | 157 | 5 | 9 | 394 |
| medium | 35 | 18 | 52 | 31 | 145 | 38 | 11 | 330 |
| medium-low | 80 | 68 | 119 | 32 | 387 | 36 | 29 | 751 |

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
| barking-and-dagenham | 51 | Labour | 49 | 0 | 0 | 0 | 0 | 2 | 0 | bottom up ward | high |
| barnet | 63 | Labour | 37 | 21 | 2 | 0 | 0 | 1 | 2 | bottom up ward | high |
| barnsley | 63 | Reform | 2 | 0 | 10 | 0 | 48 | 1 | 2 | bottom up ward | medium-low |
| basildon | 14 | Reform | 1 | 3 | 0 | 0 | 9 | 1 | 0 | bottom up ward | high |
| basingstoke-and-deane | 19 | Other | 1 | 3 | 4 | 1 | 4 | 1 | 5 | bottom up ward | high |
| bexley | 45 | Reform | 10 | 13 | 0 | 4 | 17 | 0 | 1 | bottom up ward | high |
| birmingham | 101 | Labour | 33 | 10 | 15 | 5 | 22 | 14 | 2 | bottom up ward | high |
| blackburn-with-darwen | 17 | Reform | 0 | 1 | 0 | 0 | 8 | 8 | 0 | bottom up ward | high |
| bolton | 20 | Reform | 0 | 2 | 3 | 2 | 13 | 0 | 0 | bottom up ward | high |
| bradford | 90 | Reform | 12 | 4 | 12 | 9 | 35 | 14 | 4 | bottom up ward | medium-low |
| brent | 57 | Labour | 39 | 7 | 5 | 0 | 0 | 4 | 2 | bottom up ward | high |
| brentwood | 14 | Lib Dem | 0 | 4 | 10 | 0 | 0 | 0 | 0 | bottom up ward | high |
| bromley | 58 | Conservative | 9 | 31 | 6 | 1 | 8 | 0 | 3 | bottom up ward | high |
| broxbourne | 10 | Reform | 1 | 1 | 0 | 0 | 8 | 0 | 0 | bottom up ward | high |
| burnley | 15 | Reform | 0 | 0 | 3 | 1 | 7 | 4 | 0 | bottom up ward | high |
| bury | 16 | Reform | 5 | 1 | 0 | 0 | 10 | 0 | 0 | bottom up ward | high |
| calderdale | 54 | Reform | 9 | 7 | 7 | 3 | 20 | 3 | 5 | bottom up ward | medium-low |
| cambridge | 15 | Green | 4 | 0 | 5 | 6 | 0 | 0 | 0 | bottom up ward | high |
| camden | 55 | Labour | 38 | 2 | 7 | 3 | 0 | 0 | 5 | bottom up ward | high |
| cannock-chase | 13 | Reform | 0 | 0 | 0 | 1 | 12 | 0 | 0 | bottom up ward | high |
| cheltenham | 20 | Lib Dem | 0 | 0 | 18 | 2 | 0 | 0 | 0 | bottom up ward | high |
| cherwell | 18 | Lib Dem | 0 | 3 | 9 | 1 | 2 | 2 | 1 | bottom up ward | high |
| chorley | 14 | Reform | 4 | 0 | 0 | 1 | 8 | 0 | 1 | bottom up ward | high |
| city-of-lincoln | 11 | Reform | 3 | 0 | 2 | 0 | 6 | 0 | 0 | bottom up ward | high |
| city-of-london-alder | 1 | Independent | 0 | 0 | 0 | 0 | 0 | 1 | 0 | bottom up ward | high |
| colchester | 17 | Lib Dem | 2 | 2 | 6 | 1 | 5 | 0 | 1 | bottom up ward | high |
| coventry | 54 | Labour | 19 | 6 | 0 | 3 | 15 | 2 | 9 | bottom up ward | medium-low |
| crawley | 13 | Reform | 2 | 4 | 0 | 0 | 6 | 0 | 1 | bottom up ward | high |
| croydon | 70 | Conservative | 7 | 34 | 6 | 5 | 12 | 1 | 5 | bottom up ward | high |
| dudley | 25 | Reform | 1 | 0 | 1 | 0 | 21 | 1 | 1 | bottom up ward | high |
| ealing | 70 | Labour | 46 | 1 | 8 | 3 | 1 | 3 | 8 | bottom up ward | high |
| east-surrey | 72 | Reform | 0 | 10 | 25 | 7 | 26 | 1 | 3 | council down regional | low |
| east-sussex | 50 | Reform | 1 | 8 | 15 | 7 | 17 | 2 | 0 | bottom up ward | high |
| eastleigh | 15 | Lib Dem | 0 | 0 | 14 | 0 | 0 | 1 | 0 | bottom up ward | high |
| enfield | 63 | Labour | 40 | 19 | 0 | 1 | 0 | 2 | 1 | bottom up ward | high |
| epping-forest | 18 | Conservative | 0 | 6 | 3 | 1 | 4 | 0 | 4 | bottom up ward | high |
| essex | 39 | Reform | 0 | 9 | 8 | 1 | 20 | 0 | 1 | bottom up ward | high |
| essex | 78 | Reform | 2 | 16 | 14 | 9 | 35 | 1 | 1 | council down regional | low |
| exeter | 14 | Green | 2 | 1 | 3 | 4 | 3 | 1 | 0 | bottom up ward | high |
| fareham | 16 | Lib Dem | 0 | 5 | 8 | 0 | 3 | 0 | 0 | bottom up ward | high |
| gateshead | 66 | Reform | 14 | 0 | 18 | 3 | 29 | 0 | 2 | bottom up ward | medium |
| gosport | 14 | Lib Dem | 0 | 3 | 8 | 0 | 3 | 0 | 0 | bottom up ward | high |
| greenwich | 55 | Other | 12 | 6 | 0 | 7 | 5 | 0 | 25 | bottom up ward | high |
| hackney | 57 | Labour | 26 | 6 | 2 | 20 | 0 | 1 | 2 | bottom up ward | high |
| halton | 19 | Reform | 1 | 0 | 2 | 0 | 16 | 0 | 0 | bottom up ward | high |
| hammersmith-and-fulham | 50 | Labour | 40 | 4 | 1 | 5 | 0 | 0 | 0 | bottom up ward | high |
| hampshire | 78 | Conservative | 1 | 34 | 27 | 0 | 16 | 0 | 0 | bottom up ward | high |
| haringey | 57 | Labour | 32 | 0 | 12 | 8 | 4 | 0 | 1 | bottom up ward | high |
| harlow | 11 | Reform | 2 | 0 | 0 | 0 | 9 | 0 | 0 | bottom up ward | high |
| harrow | 55 | Conservative | 16 | 31 | 3 | 4 | 1 | 0 | 0 | bottom up ward | high |
| hart | 11 | Lib Dem | 0 | 3 | 6 | 0 | 0 | 0 | 2 | bottom up ward | high |
| hartlepool | 12 | Reform | 0 | 1 | 0 | 0 | 10 | 1 | 0 | bottom up ward | high |
| hastings | 17 | Green | 1 | 0 | 0 | 8 | 8 | 0 | 0 | bottom up ward | high |
| havant | 12 | Reform | 1 | 0 | 2 | 1 | 8 | 0 | 0 | bottom up ward | high |
| havering | 55 | Reform | 2 | 12 | 0 | 0 | 23 | 0 | 18 | bottom up ward | high |
| hillingdon | 53 | Conservative | 21 | 29 | 0 | 1 | 0 | 1 | 1 | bottom up ward | high |
| hounslow | 62 | Labour | 46 | 2 | 0 | 10 | 0 | 3 | 1 | bottom up ward | high |
| huntingdonshire | 52 | Reform | 1 | 10 | 15 | 3 | 20 | 3 | 0 | bottom up ward | high |
| hyndburn | 11 | Reform | 0 | 0 | 0 | 0 | 10 | 1 | 0 | bottom up ward | high |
| ipswich | 16 | Reform | 3 | 0 | 1 | 1 | 11 | 0 | 0 | bottom up ward | high |
| isle-of-wight | 39 | Reform | 0 | 6 | 2 | 1 | 26 | 3 | 1 | bottom up ward | high |
| islington | 51 | Labour | 41 | 0 | 0 | 6 | 0 | 2 | 2 | bottom up ward | high |
| kensington-and-chelsea | 50 | Conservative | 7 | 27 | 2 | 8 | 4 | 2 | 0 | bottom up ward | high |
| kingston-upon-hull | 19 | Lib Dem | 1 | 0 | 13 | 0 | 5 | 0 | 0 | bottom up ward | high |
| kingston-upon-thames | 48 | Lib Dem | 0 | 1 | 45 | 2 | 0 | 0 | 0 | bottom up ward | high |
| kirklees | 69 | Reform | 8 | 3 | 9 | 5 | 24 | 19 | 1 | bottom up ward | medium |
| knowsley | 16 | Reform | 1 | 0 | 1 | 2 | 12 | 0 | 0 | bottom up ward | high |
| lambeth | 63 | Labour | 24 | 0 | 6 | 22 | 1 | 0 | 10 | bottom up ward | high |
| leeds | 36 | Reform | 4 | 7 | 3 | 8 | 13 | 0 | 1 | bottom up ward | high |
| lewisham | 54 | Green | 13 | 0 | 3 | 26 | 5 | 0 | 7 | bottom up ward | high |
| manchester | 32 | Labour | 14 | 0 | 2 | 8 | 6 | 1 | 1 | bottom up ward | high |
| merton | 57 | Labour | 30 | 3 | 19 | 3 | 0 | 0 | 2 | bottom up ward | high |
| milton-keynes | 60 | Lib Dem | 5 | 14 | 29 | 0 | 10 | 1 | 1 | bottom up ward | medium-low |
| newcastle-under-lyme | 44 | Reform | 2 | 9 | 2 | 1 | 30 | 0 | 0 | bottom up ward | high |
| newcastle-upon-tyne | 78 | Reform | 6 | 3 | 22 | 14 | 23 | 6 | 4 | bottom up ward | medium |
| newham | 66 | Labour | 33 | 0 | 1 | 15 | 4 | 5 | 8 | bottom up ward | high |
| norfolk | 66 | Reform | 0 | 8 | 9 | 5 | 43 | 1 | 0 | bottom up ward | high |
| norfolk | 84 | Reform | 2 | 17 | 16 | 13 | 34 | 1 | 1 | council down regional | low |
| north-east-lincolnshire | 15 | Reform | 0 | 2 | 2 | 0 | 11 | 0 | 0 | bottom up ward | high |
| north-tyneside | 20 | Labour | 13 | 3 | 0 | 1 | 3 | 0 | 0 | bottom up ward | high |
| norwich | 14 | Green | 1 | 0 | 1 | 9 | 3 | 0 | 0 | bottom up ward | high |
| nuneaton-and-bedworth | 19 | Reform | 1 | 1 | 0 | 1 | 16 | 0 | 0 | bottom up ward | high |
| oldham | 20 | Reform | 1 | 0 | 5 | 0 | 9 | 5 | 0 | bottom up ward | high |
| oxford | 24 | Green | 6 | 0 | 6 | 7 | 3 | 1 | 1 | bottom up ward | high |
| pendle | 10 | Independent | 0 | 1 | 2 | 0 | 3 | 4 | 0 | bottom up ward | high |
| peterborough | 18 | Reform | 0 | 1 | 3 | 2 | 11 | 1 | 0 | bottom up ward | high |
| plymouth | 19 | Reform | 2 | 0 | 0 | 4 | 12 | 0 | 1 | bottom up ward | high |
| portsmouth | 14 | Lib Dem | 1 | 0 | 7 | 0 | 6 | 0 | 0 | bottom up ward | high |
| preston | 16 | Lib Dem | 4 | 0 | 7 | 0 | 3 | 1 | 1 | bottom up ward | high |
| reading | 17 | Labour | 6 | 3 | 1 | 3 | 4 | 0 | 0 | bottom up ward | high |
| redbridge | 63 | Labour | 51 | 6 | 1 | 2 | 0 | 2 | 1 | bottom up ward | high |
| redditch | 9 | Reform | 1 | 0 | 0 | 1 | 7 | 0 | 0 | bottom up ward | high |
| richmond-upon-thames | 54 | Lib Dem | 0 | 0 | 48 | 6 | 0 | 0 | 0 | bottom up ward | high |
| rochdale | 20 | Reform | 1 | 2 | 1 | 0 | 13 | 1 | 2 | bottom up ward | high |
| rochford | 15 | Reform | 0 | 0 | 5 | 0 | 10 | 0 | 0 | bottom up ward | high |
| rugby | 15 | Lib Dem | 3 | 2 | 6 | 0 | 4 | 0 | 0 | bottom up ward | high |
| rushmoor | 14 | Lib Dem | 3 | 3 | 4 | 0 | 4 | 0 | 0 | bottom up ward | high |
| salford | 21 | Reform | 9 | 2 | 0 | 0 | 10 | 0 | 0 | bottom up ward | high |
| sandwell | 72 | Reform | 17 | 0 | 2 | 0 | 48 | 4 | 1 | bottom up ward | medium-low |
| sefton | 66 | Reform | 9 | 0 | 22 | 0 | 34 | 0 | 1 | bottom up ward | medium-low |
| sheffield | 30 | Reform | 1 | 0 | 9 | 8 | 10 | 2 | 0 | bottom up ward | high |
| solihull | 51 | Conservative | 0 | 20 | 10 | 13 | 8 | 0 | 0 | bottom up ward | medium-low |
| south-cambridgeshire | 45 | Lib Dem | 0 | 2 | 43 | 0 | 0 | 0 | 0 | bottom up ward | high |
| south-tyneside | 54 | Reform | 4 | 12 | 0 | 9 | 17 | 12 | 0 | bottom up ward | medium |
| southampton | 17 | Reform | 3 | 0 | 3 | 1 | 10 | 0 | 0 | bottom up ward | high |
| southend-on-sea | 17 | Reform | 3 | 0 | 2 | 1 | 11 | 0 | 0 | bottom up ward | high |
| southwark | 63 | Labour | 28 | 1 | 15 | 10 | 3 | 0 | 6 | bottom up ward | high |
| st-albans | 22 | Lib Dem | 0 | 0 | 20 | 2 | 0 | 0 | 0 | bottom up ward | high |
| st-helens | 46 | Reform | 0 | 5 | 4 | 7 | 28 | 2 | 0 | bottom up ward | high |
| stevenage | 14 | Reform | 0 | 2 | 2 | 0 | 5 | 0 | 5 | bottom up ward | high |
| stockport | 21 | Lib Dem | 1 | 0 | 12 | 1 | 3 | 1 | 3 | bottom up ward | high |
| suffolk | 70 | Reform | 1 | 15 | 8 | 15 | 29 | 1 | 1 | council down regional | low |
| suffolk | 36 | Reform | 1 | 10 | 3 | 6 | 15 | 1 | 0 | bottom up ward | high |
| sunderland | 75 | Reform | 0 | 0 | 9 | 0 | 65 | 0 | 1 | bottom up ward | medium-low |
| sutton | 55 | Lib Dem | 2 | 8 | 41 | 0 | 3 | 1 | 0 | bottom up ward | high |
| swindon | 57 | Reform | 1 | 3 | 14 | 4 | 32 | 0 | 3 | bottom up ward | medium-low |
| tameside | 19 | Reform | 1 | 0 | 0 | 1 | 17 | 0 | 0 | bottom up ward | high |
| tamworth | 10 | Reform | 0 | 0 | 0 | 0 | 10 | 0 | 0 | bottom up ward | high |
| three-rivers | 13 | Lib Dem | 1 | 3 | 8 | 1 | 0 | 0 | 0 | bottom up ward | high |
| thurrock | 49 | Reform | 5 | 4 | 1 | 0 | 38 | 1 | 0 | bottom up ward | medium-low |
| tower-hamlets | 45 | Labour | 27 | 0 | 1 | 12 | 0 | 5 | 0 | bottom up ward | high |
| trafford | 21 | Labour | 9 | 2 | 3 | 4 | 3 | 0 | 0 | bottom up ward | high |
| tunbridge-wells | 15 | Lib Dem | 1 | 3 | 10 | 0 | 1 | 0 | 0 | bottom up ward | high |
| wakefield | 63 | Reform | 3 | 0 | 3 | 0 | 52 | 1 | 4 | bottom up ward | medium |
| walsall | 60 | Reform | 1 | 10 | 3 | 0 | 34 | 10 | 2 | bottom up ward | medium-low |
| waltham-forest | 60 | Labour | 22 | 13 | 1 | 14 | 2 | 3 | 5 | bottom up ward | high |
| wandsworth | 58 | Labour | 41 | 12 | 0 | 1 | 0 | 1 | 3 | bottom up ward | high |
| watford | 12 | Lib Dem | 1 | 0 | 11 | 0 | 0 | 0 | 0 | bottom up ward | high |
| welwyn-hatfield | 17 | Labour | 6 | 4 | 5 | 1 | 1 | 0 | 0 | bottom up ward | high |
| west-lancashire | 15 | Reform | 1 | 1 | 0 | 0 | 12 | 0 | 1 | bottom up ward | high |
| west-oxfordshire | 16 | Lib Dem | 0 | 1 | 11 | 1 | 1 | 0 | 2 | bottom up ward | high |
| west-surrey | 90 | Reform | 0 | 12 | 32 | 9 | 33 | 1 | 3 | council down regional | low |
| west-sussex | 70 | Reform | 2 | 17 | 21 | 2 | 27 | 1 | 0 | bottom up ward | high |
| westminster | 54 | Labour | 35 | 18 | 0 | 0 | 0 | 0 | 1 | bottom up ward | high |
| wigan | 25 | Reform | 1 | 0 | 0 | 0 | 24 | 0 | 0 | bottom up ward | high |
| winchester | 15 | Lib Dem | 0 | 0 | 14 | 1 | 0 | 0 | 0 | bottom up ward | high |
| wokingham | 19 | Lib Dem | 1 | 4 | 14 | 0 | 0 | 0 | 0 | bottom up ward | high |
| wolverhampton | 21 | Reform | 3 | 3 | 0 | 0 | 13 | 1 | 1 | bottom up ward | high |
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
| 2025 re-run (base) | 1,252 | 538 | 985 | 371 | 1,504 | 262 | 273 | 5,185 |
| 2025 + by-election drift (updated) | 1,129 | 685 | 968 | 455 | 1,553 | 186 | 209 | 5,185 |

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
