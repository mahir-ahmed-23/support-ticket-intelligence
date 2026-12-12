# Local use and security

Keep the app on `127.0.0.1` and use fictional data. The [demo credentials](docs/QUICKSTART.md) are public. The app lacks the identity, transport and abuse controls needed for internet deployment.

Load model files only from a trusted source. Deserializing a `joblib` file can execute code. Verify the `RELEASE_MANIFEST.json` file against a trusted copy before running the model.

Report security issues privately to the repository owner. Keep credentials, personal data and exploit details out of public issues.
