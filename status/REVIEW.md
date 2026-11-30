# Checker review
Checked: 2026-12-01 03:45 IST (2026-11-30 22:15 UTC)

Pipeline: Idle (no run in progress). Last run 46488516113 failed after ~3h (images + clips done on Kaggle, then narration crashed).

- ep004 "Everyone Got Superpowers... I Got BUBBLES": problem — run failed at narration (edge-tts ConnectionClosedBeforeAudio). 1st failure at this stage; earlier runs were GPU-queue/setup issues. Images cached per run only on runner, so next run re-renders.

Fixed: added 6x retry with backoff to narrate() in rvp/core.py (edge-tts drops connections intermittently).
