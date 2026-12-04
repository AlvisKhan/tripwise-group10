# Deploy Tripwise

The repository root is the Vercel project root. Keep the GitHub repository private for the supervisor demo. Commit the application source and configuration. The local SQLite database, raw dataset ZIP, and captured screenshots are ignored by Git.

1. Import the GitHub repository into Vercel using the FastAPI preset.
2. Connect a managed Postgres database. Set `DATABASE_URL` in Vercel to the provider's connection string, including its TLS options. The first API request creates the required tables.
3. Set `TRIPWISE_DEMO_PASSWORD` to a strong shared demo password and `TRIPWISE_SESSION_SECRET` to an independent random secret. The browser sign-in username is `demo`. Share the password privately.
4. Set `TRIPWISE_DATASET_URL` to an authorized HTTPS URL for the IEEE ZIP. Use an access-controlled link that the server can download, with a validity period that covers the deployment. The server caches the dataset per warm instance. Keep the link in Vercel environment variables.
5. Deploy and open the HTTPS URL. Sign in, generate recommendations with a new profile, save a destination, build an itinerary, and confirm it appears in history after a reload.

The password gates the demo. An HTTPS-only signed browser session scopes each visitor's named profiles. Per-browser history persists in Postgres across reloads and deployments when the session secret stays the same. Use the same browser session to revisit it. This demo does not provide individual user accounts or cross-device account recovery.

For local development, place the IEEE ZIP at `prototype/ieee-travel.zip` and run `python3 prototype/app.py`. The local server uses SQLite and does not need hosted credentials.
