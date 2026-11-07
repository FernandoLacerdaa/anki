"""Accounts: who is asking, and how much they may spend.

Sign-in (passwords, sessions, watch pairing), ownership, per-user usage limits and account deletion.
Like the game layer, this sits outside `app/pipeline/`: knowing who a student is decides WHOSE data a
request may touch, never what gets taught.
"""
