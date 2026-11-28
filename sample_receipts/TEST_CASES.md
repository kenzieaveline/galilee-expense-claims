# Sample receipts and what each one tests

All merchants are fictional.

| File | What it tests |
|---|---|
| r01_staff_lunch.png | Clean claim: should pass straight to approval |
| r02_taxi.png | Clean claim |
| r03_client_dinner.png | Client entertainment with wine: allowed, but attendees must be named |
| r04_old_stationery.png | Late submission: receipt older than 30 days |
| r05_hotel_phnom_penh.png | Foreign currency (USD) converted; over the per-night accommodation limit |
| r06_conference.png | Above S$1,000 after conversion: needs a second approval |
| r07_lunch_resubmitted.png | Exact duplicate of r01: should be blocked |
| r08_weekend_bar.png | Multiple flags: weekend, alcohol on a staff meal, over the meal limit |
| r09_kl_ride.png | Malaysian ringgit converted; otherwise clean |
