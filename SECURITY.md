# Security policy

## Report a problem

Please keep the details out of public issues.

- If the repository's **Security** tab shows **Report a vulnerability**, use it. Your report stays private.
- If it does not, [open an issue](https://github.com/sparrow-decider/sparrow-decider/issues/new) titled "Security
  contact request" and ask for a private contact. **Put no details in it.** A maintainer will reply with one.

In the private report, include the version, the steps, and what an attacker could do. We have no guaranteed response time, but security
reports come before other work. We will credit you in the fix unless you ask us not to.

## Supported versions

Fixes go into the latest release only.

## What counts

- Reading a model file, a request or a text that crashes the program, reads outside memory, or runs code. This
  includes the C library.
- `sparrow-decider serve` or `sparrow-decider mcp` exposing more than they document.
- A problem in how releases are built or published.

**Known and documented, so not a vulnerability:**

- `sparrow-decider serve` has no login and no TLS. It listens on 127.0.0.1 by default. Put a proxy in front before
  you expose it.
- A model can give a wrong answer, or be steered by the text it reads. Do not use it to approve commands, payments
  or deletions. See [docs/limits.md](docs/limits.md). Please report wrong answers as ordinary issues.
- Load model files only from people you trust.
