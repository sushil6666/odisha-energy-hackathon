"""Every assumed number in one place. None is measured; replace with utility figures when known."""
WAGE_PER_HOUR = 100.0            # rupees, decks slide 5
MACHINE_MINUTES = 1.0            # time to file an auto-routed case
OFFICER = {"low": (1, 5.0), "expected": (1, 3.0), "high": (2, 2.0)}  # (officers on duty all day, minutes per case)
LAPTOP_WATTS, RUPEES_PER_UNIT = 45.0, 7.0
SUPPORT_PER_YEAR, CASES_PER_YEAR = 24e5, 1803247   # P6 deck: four DISCOMs; OERC 2022-23 cases
# P2: (share of peak energy shifted, net rupees per unit, outreach rupees per consumer per year)
SHIFT = {"low": (.001, .50, 100.0), "expected": (.0025, 1.80, 50.0), "high": (.005, 3.80, 30.0)}
PEAK_HOURS = (18, 24)            # OERC FY27 time-of-day peak
P2_ENROLLED_SHIFT = .10          # assumed: a consumer who joins a peak campaign moves 10% of their peak-hour use (not measured)
