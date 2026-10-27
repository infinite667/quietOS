# Signing quietOS.exe

Unsigned PyInstaller executables are often flagged by antivirus and SmartScreen. Signing helps but does not make the
warnings vanish on day one: reputation builds over time.

Options (check current pricing and eligibility before choosing):
1. **Publish SHA-256 hashes** (the workflow does) and submit false positives to the antivirus vendors, including the Microsoft
   Security Intelligence submission page. Free; works for a small audience.
2. **A code-signing certificate** from a certificate authority (OV or EV). You get a .pfx or a hardware token. Cost and
   validation steps vary.
3. **A cloud signing service** (for example Azure Trusted Signing, or SignPath for open-source projects). No local certificate;
   the CI signs for you. Eligibility rules differ by country and project type.

To sign in the workflow with a .pfx: store it base64-encoded as the secret `CERT_PFX_BASE64`, the password as
`CERT_PASSWORD`, then enable the commented "Sign quietOS.exe" step in `.github/workflows/build.yml`.
Sign before the `.apbx` is created (the step order in the workflow already does this).
