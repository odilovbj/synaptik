# Security

Please report problems privately to the maintainers, not in a public issue.

- Keep keys only in `.env`. It is ignored by git. If a key leaks, replace it at once.
- Never store names or health records of participants. Synaptik uses codes.
- The server limits sign-in attempts, stores only hashes of passwords and session tokens, and sends a strict content security policy.
- Not done yet: an outside security test, two-step sign-in, e-mail confirmation.
