# Owner-operated Google OAuth setup (read + upload only)

The direct publisher uses Google's official OAuth and Data API, not vidIQ. This helper is default-explain/no-network. **The account owner runs it on a computer they control and opens consent themselves.** No passwords, refresh/access tokens, authorization codes, client JSON, signed URLs or client secrets should be posted in chat, logged, or committed. No actual Google consent or API access occurred in our tests.

## One-time owner steps

1. Open [Google Cloud API dashboard](https://console.cloud.google.com/apis/dashboard) and select the owner's **existing** Google Cloud project. Do not create a new billing/project account for this workflow. Enable **YouTube Data API v3** in that project if not already enabled, using the [official API library](https://console.cloud.google.com/apis/library/youtube.googleapis.com). If there is no existing authorized project or API setup is unavailable, stop; do not transfer credentials to anyone.
2. Review [Google Auth Platform](https://console.cloud.google.com/auth/overview): configure branding/audience if needed (testing mode may need the owner's account as a test user). In [OAuth clients](https://console.cloud.google.com/auth/clients), select or create a **Desktop app OAuth client** inside that existing project. Download its installed-app JSON to a private local folder. Never upload it into a chat or repository. The helper uses the installed-app PKCE + loopback flow defined in [Google OAuth desktop apps](https://developers.google.com/identity/protocols/oauth2/native-app).
3. On the same owner-controlled computer, use an OS-backed keyring (SecretService/KWallet/macOS/Windows); no file/plaintext fallback. Install local dependencies in a virtual environment, not as a hosted service. On Unix, ensure the credential JSON is owner-readable only:
   
   ```sh
   python -m venv .venv
   . .venv/bin/activate
   python -m pip install -r requirements.txt
   chmod 600 /private/path/desktop-client.json
   python oauth_setup.py
   ```

   The last command is an explanation-only check. If a secure OS keyring is unavailable, stop.
4. Find the exact channel ID of the intended YouTube channel using [YouTube advanced account settings](https://www.youtube.com/account_advanced) while signed into your own account. Do not infer which channel is selected based on its display name. Keep the channel ID on your device.
5. When ready, run locally:

   ```sh
   python oauth_setup.py --live-consent \
     --client-json /private/path/desktop-client.json \
     --channel UC_YOUR_EXACT_CHANNEL_ID
   ```

   The program opens a temporary **127.0.0.1-only** callback listener and prints a consent URL. Personally open that URL in your usual browser on that same computer. Review the Google screen, choose the intended channel/account, grant only the requested read/upload access, and let the browser return to the loopback callback. Do not copy the authorization code out of the browser. The helper validates state, PKCE, callback host and expiry, exchanges the code over TLS, confirms the exact owner channel with channels.list mine, and saves only the verified refresh token/client secret in OS keyring. It prints a success/failure summary, never a token. Existing keyring credentials are not overwritten.

## After setup

This initial grant contains only youtube.readonly and youtube.upload. It suffices for identity/inventory checks, upload and supported thumbnails.set, but not necessarily videos.update scheduling; that API requires a separately reviewed write scope such as youtube.force-ssl. Keep broader scheduling/analytics scopes off until actually required. The owner may schedule manually in YouTube Studio using the exact approved metadata and private upload; no API Premiere is promised.

Prepare a local private owner config with channel, client_id, scopes (only the scopes actually granted above) and conservative per-day limits. See LIVE_ADAPTER.md and synthetic test_official_adapter.py for schema. Real upload remains blocked unless the independently reviewed exact media/cover, stable renderer receipt, complete current owner inventory/provenance, actual channel quota and exclusive publication lane, and exact job invocation approval all pass. The helper's successful authorization is not a publication approval, quota extension, or evidence of a live upload.

For an existing refresh token, a failed consent, or a channel mismatch, stop and reconcile instead of creating another credential. To revoke, use [Google account permissions](https://security.google.com/settings/security/permissions) and the separately tested local purge/revocation path. The helper revokes unwanted newly returned grants on scope/account rejection or partial keyring failure where possible, reports cleanup uncertainty, and never touches existing credentials.

## Tests (not live Google auth)

RFC7636 S256 known vector; randomized verifier/state; callback Host/path/state/code/expiry/one-use validation; actual localhost-only fake callback with invalid then valid state; mocked token exchange and exact scope; expected account check; rejected/expired/wrong-account/excess scope; partial keyring write rollback and mocked revoke; existing credentials no overwrite; CLI explain-only no network/keyring. No real browser consent, access token, Google API requests, cloud project creation or actual user account access tested. A supported OS keyring must still be installed and verified on the owner machine.
