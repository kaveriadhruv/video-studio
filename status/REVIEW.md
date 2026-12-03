# Checker review
Checked: 2026-12-03 06:45 IST (01:15 UTC)

Pipeline: Idle. No run in progress. Last run (kick at 23:12 UTC) failed after 93 min.

- ep004 "Everyone Got Superpowers... I Got BUBBLES": OK https://youtu.be/-3oaZDJlvPs
- ep005 "I'm The WORST Singer... But It Saved Everyone": OK https://youtu.be/GpSElv9G4o0
- ep006 "My Town's Rain Falls UP Every Friday (Why?)": OK https://youtu.be/8uunxiqX1RU
- ep007 "Someone Steals Every Cookie At Midnight... Who?": PROBLEM, failed 2 runs in a row. HF ZeroGPU quota is exhausted, so it falls back to Kaggle. The Kaggle queue took longer than the 90 min wait limit (queue was 104 min on 12-02).

Fixed: Kaggle image wait limit raised 90 -> 200 min (rvp/kaggle_gen.py). Push triggers a retry.
