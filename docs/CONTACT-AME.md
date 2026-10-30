# Contacting the AME Wizard team about the "malicious" flag

## Where
- **Official site:** https://ameliorated.io  (it has a "Join Discord" button and a Telegram group link; use those first, because invite links can change).
- **Discord invite the team announced on their official Telegram channel:** https://discord.gg/kAnuJUPvGX  (older announcement; if it no longer works, use the button on the site).
- **Their "Getting Support" page:** https://docs.amelabs.net/getting_support.html - it says responses from the Amelabs team can be slow and that requests **without logs may be ignored**.
- Careful: some other Discord servers use the letters "AME" in their name or tag. Only join through the links on ameliorated.io.

## What to attach (they ask for logs)
Zip the folder `C:\ProgramData\AME\Logs` (right-click the folder > Send to > Compressed folder), or just the newest session folder inside it. It contains `Log.yml` and `Output.txt`.
It holds no personal data except your Windows username. Also attach `quietOS-v1.0.2.apbx` (or link the repository) so they can read the playbook.

## What we believe caused the flag (say this, but say "we think")
`playbook.conf` carried `<ProductCode>32</ProductCode>`. A ProductCode identifies one specific registered playbook. quietOS had copied that number from another playbook while it was being built, so AME Wizard saw a playbook claiming
to be a product it is not. Another playbook project reported the same flag, fixed it by removing `ProductCode`, and then saw "Unverified" instead of "Malicious". 1.0.2 removes `ProductCode` and also stops writing placeholder
repository links. This has not been confirmed by the team, and it has not been seen on screen yet.

## A message you can paste (edit the bracketed parts)
> Hi, I'm the author of a playbook called **quietOS** (GPLv3, plain PowerShell, no compiled code). AME Wizard showed it as "intentionally malicious / reported to Ameliorated".
> I think I found my mistake: my playbook.conf contained a ProductCode copied from another playbook, which I should never have done. I removed it in version 1.0.2.
> Could you tell me (1) whether that was the reason, (2) whether anything else in my playbook.conf or actions could trigger the flag, and (3) how a playbook gets verified?
> Everything is readable: [repository link]. The playbook is attached together with my AME logs (Log.yml and Output.txt).
> What it does: it applies one of four modes (Normal, Optimized, Gaming, Extreme) with two passes (machine-wide as TrustedInstaller, then user settings), installs a console menu to the user's Program Files,
> and can optionally remove Windows Defender (it asks the user to turn Tamper Protection off first) and pause Windows Update. It downloads the browser the user picks (after a signature check) and, only if Windows blocks the normal Edge removal, one SHA-256-pinned file for the Edge fallback; nothing else.
> Thank you.

## Things in quietOS that a reviewer will look at (be upfront about them)
These are listed with details in `docs/FOR-REVIEWERS.md`; mention them so nothing surprises the team:
- Optional Defender removal and a Safe Mode helper that the user starts themselves; Windows Update can be paused.
- A bundled TrustedInstaller helper script and two component packages, with their checksums and licence notices (`NOTICE.md`).
- Edge removal uses Microsoft's own installer and, if Windows refuses, a documented Windows region policy edit (with backup and restore). **If Edge is still there after both, it downloads one file from GitHub (a modified copy of Microsoft's setup.exe, not signed by Microsoft) and runs it only if its SHA-256 matches the pinned value.** It can be switched off. Say this plainly; it is the part of quietOS they are most likely to ask about.
- Scheduled tasks created: maintenance (at logon, as SYSTEM) and a one-time measurement.

## After you contact them
- Expect AME Wizard to show the playbook as **Unverified**. That is the normal state of a playbook that has not been through their verification; it is not a warning that something is wrong.
- Do not try to hide or disguise anything to avoid the check. If they find a real problem, fix it and say what you changed.
- When the repository is public, build with your real address so the playbook links to it: `python tools/assemble_playbook.py --out quietOS-Playbook.apbx --repo-url https://github.com/<you>/quietos`.
