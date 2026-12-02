# Checker review
Checked: 2026-12-02 06:50 IST (01:20 UTC)

Pipeline: Idle on main. ep006 has now failed 3 runs (last 00:13 UTC, ~1 min): Kaggle `kernels push` -> 400 Bad Request (SaveKernel). Scheduled cron still not firing.

- ep004 "Everyone Got Superpowers... I Got BUBBLES": OK, uploaded (private, processed) https://youtu.be/-3oaZDJlvPs
- ep005 "I'm The WORST Singer... But It Saved Everyone": OK, uploaded (private, processed) https://youtu.be/GpSElv9G4o0
- ep006 "My Town's Rain Falls UP Every Friday (Why?)": PROBLEM, not rendered (script valid, 17 shots, 178 words)

Fixed: rvp/kaggle_gen.py now treats a push error (400) as "wait and retry" (up to 2h) instead of aborting; re-triggered via ep006.json touch. If it still fails, check Kaggle account (kernel/session limits, token) .
