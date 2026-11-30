# ServiceApp Referral Engine

Repairs the existing scheduled referral workflow and generates channel-specific, privacy-preserving referral links.

## Automated
- Daily channel links for Instagram bio/Reels, Facebook groups, WhatsApp sharing, offline QR and partner referrals.
- Optional per-user referral codes from a CSV containing an internal user_id column.
- Stable HMAC-derived per-user codes; raw user IDs are never included in generated URLs or reports.
- Daily GitHub Issue with the referral pack.

## Optional per-user setup
1. Add repository secret REFERRAL_SECRET (long random value).
2. Provide referral_users.csv in the repository or run locally with --users /path/to/file.csv.
3. CSV format: user_id header and one internal, non-public user identifier per row.
4. Optionally set repository variable SERVICEAPP_REFERRAL_BASE_URL.

## Attribution boundary
The generator adds ref and UTM parameters. This alone does not establish that a user installed the app or made a referral. The Android app/backend must persist the incoming ref value on first open and emit events such as sign_up, provider_registered or request_created. Do not reward referrals until those server-verified events are available. This workflow does not contact users or send messages.

## Local test
python referral_engine.py --output /tmp/referral-pack.md
