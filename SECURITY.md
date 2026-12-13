# Security policy

This policy says how to report a security vulnerability in Hotstage, what happens after you report it, and what is in scope.

Hotstage is in early planning (pre-alpha). It has no releases yet, and nothing in the repository is meant to be run. This policy applies now, and it will apply to releases once they exist.

## Reporting a vulnerability

**Do not report security vulnerabilities in public issues, pull requests or comments.**

Report them privately, in one of these two ways:

1. **GitHub private vulnerability reporting (preferred).** Go to the repository's [Security tab](https://github.com/hotstage/hotstage/security) and select **Report a vulnerability**, or open the [report form](https://github.com/hotstage/hotstage/security/advisories/new) directly. Only you and the maintainers can see the report. GitHub's documentation explains [how private reporting works](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately).
2. **Email security@hotstage.dev.** Use a clear subject line, such as "Vulnerability: `<short summary>`".

Use either channel for any repository in the [hotstage GitHub organisation](https://github.com/hotstage).

We don't have a PGP key for encrypted email. If you need to send sensitive details, use GitHub private vulnerability reporting.

If you have already posted details in public by mistake, report the vulnerability privately as well and tell us where the public post is. We will remove or hide it where GitHub allows.

## What to include

Give as much of the following as you can. Don't delay a report to collect missing details; send what you have and add the rest later.

- **What is affected:** the repository, file or artifact, and the commit, version or release.
- **The problem:** what an attacker can do that they shouldn't be able to, and under what conditions.
- **How to reproduce it:** step-by-step instructions, a proof of concept, or a minimal workflow that shows it.
- **Impact:** whose data, secrets or systems are at risk, and which boundary is crossed (for example, from a job to the host machine).
- **Severity:** your own assessment, if you have one, as a CVSS v4.0 vector (see [Severity](#severity)).
- **Disclosure plans:** whether the issue is already public or being exploited, and any disclosure date you have in mind.
- **Credit:** how you would like to be credited, or that you'd rather not be (see [Credit](#credit)).

Don't include secrets, tokens or personal data that belong to someone else. If you need to show that something leaks, use test values.

## What happens after you report

These are the targets we work to. Today one person handles every report (see [Who handles reports](#who-handles-reports)), so they are set at a pace that one person can keep.

| Step | Target |
| --- | --- |
| Acknowledge your report | Within 7 days of receiving it |
| Initial assessment | Within 14 days of receiving it |
| Progress updates | At least every 14 days until the report is closed |

The steps are:

1. **Acknowledge.** We confirm that we have your report, and tell you who is handling it.
2. **Assess.** We try to reproduce the issue, decide whether it is a vulnerability in Hotstage, and give it a severity. The initial assessment tells you what we found and what we plan to do next. If we decide it is not a vulnerability, or it is out of scope, we explain why, and tell you where to report it instead if it belongs to someone else.
3. **Fix.** We develop and test the fix in private, using a draft GitHub Security Advisory and its temporary private fork. We may invite you to review the fix.
4. **Agree a date.** We agree a disclosure date with you (see [Coordinated disclosure](#coordinated-disclosure)).
5. **Release and publish.** We release the fix and publish a [GitHub Security Advisory](https://github.com/hotstage/hotstage/security/advisories). The release notes list every vulnerability the release fixes. We request a CVE identifier through GitHub when the vulnerability affects a release that people may be using. Issues found and fixed before any release normally get no CVE.

If you dispute our assessment, reply with your reasons or new information, and we will look at it again.

### If you don't hear from us

If you have no acknowledgement after 7 days, or no update for more than 14 days, try the other reporting channel. If you still have no reply 7 days later, open a public issue that says only that you are trying to reach the security contact. Don't include any details of the vulnerability in it.

### Severity

We assess severity with the [Common Vulnerability Scoring System version 4.0](https://www.first.org/cvss/v4.0/specification-document) (CVSS v4.0), using its Base metrics. You can use FIRST's [CVSS v4.0 calculator](https://www.first.org/cvss/calculator/4.0). The score gives the severity rating:

| CVSS v4.0 score | Severity |
| --- | --- |
| 0.1 to 3.9 | Low |
| 4.0 to 6.9 | Medium |
| 7.0 to 8.9 | High |
| 9.0 to 10.0 | Critical |

We fix Critical and High vulnerabilities first. We aim to fix every vulnerability rated Medium or higher before its details become public. If one becomes public before it is fixed, we aim to release a fix within 60 days of it becoming public.

## Coordinated disclosure

- **Default embargo: 90 days.** We ask you to keep the vulnerability private until a fix is released or until 90 days after we received your report, whichever comes first. We publish the advisory when the fix is released.
- **Extending it.** We may ask you for more time, for example when the fix is complex or another project must fix it first. The embargo is extended only if you agree.
- **Shortening it.** We can agree a shorter embargo with you. We will also shorten it if the vulnerability is being actively exploited, or its details are already public. Then we publish as soon as we have a fix, or earlier with advice on how to protect yourself if a fix will take longer.
- **Other projects.** If the vulnerability is also in software from another project, such as GitHub's runner or a dependency, we coordinate with that project, and its disclosure policy may affect the date.

### Credit

We credit reporters in the security advisory and the release notes, by name or handle as you choose, or not at all if you prefer. Hotstage has no bug bounty and cannot pay for reports.

## Good-faith security research

We want security researchers to feel safe looking for vulnerabilities in Hotstage and reporting them to us.

If you make a good-faith effort to follow this policy, the Hotstage maintainers:

- consider your research authorised, as far as the project can authorise it;
- will not take, or support, legal action against you for it; and
- if someone else takes legal action against you for research that followed this policy, will make it known that you acted under this policy.

Good faith means that you:

- test only against Hotstage installations, forks and accounts that you own or have permission to use;
- do not access, change or delete data that isn't yours, and stop and tell us if you come across any;
- do not degrade or disrupt services that other people use, including GitHub, package registries and the project's repositories;
- do not use social engineering, phishing or physical attacks against maintainers, contributors or users;
- report the vulnerability promptly and keep it confidential until it is disclosed as set out above; and
- do not demand payment or anything else in exchange for your report.

This commitment covers only what the Hotstage project can authorise. It cannot authorise testing of systems that belong to others, such as GitHub, package registries or third-party actions; their own policies apply. It is not legal advice. If you are unsure whether something you plan to do is covered, ask us first through one of the private channels above.

## Scope

### In scope

- The code in the repositories of the [hotstage GitHub organisation](https://github.com/hotstage), including the project's own GitHub Actions workflows.
- Images that the project builds or publishes, such as virtual machine and container images.
- Release artifacts: binaries, installers, packages published under the hotstage name (on PyPI, crates.io and, later, npm), checksums and signatures.
- Services that the project runs under the hotstage.dev domain. There are none yet.

Examples of in-scope vulnerabilities, once there is code to have them: a way for a job to escape its virtual machine and reach the host, secrets exposed outside the job that should see them, or a release artifact that can be tampered with. If Hotstage makes a workflow less safe than it would be on GitHub, that is in scope too.

### Out of scope, and where to report instead

| Issue | Where to report it |
| --- | --- |
| A vulnerability in GitHub's runner ([actions/runner](https://github.com/actions/runner)) or in GitHub's services, including GitHub Actions itself | GitHub, through the [GitHub Security Bug Bounty](https://bounty.github.com/) on [HackerOne](https://hackerone.com/github) |
| A vulnerability in a third-party action | That action's maintainers, through its repository's security policy or private vulnerability reporting. Report a malicious action to GitHub through [Reporting abuse or spam](https://docs.github.com/en/communities/maintaining-your-safety-on-github/reporting-abuse-or-spam). |
| A weakness in your own workflows, such as script injection or overly broad token permissions | The workflow's owner. GitHub's [secure use reference](https://docs.github.com/en/actions/reference/security/secure-use) explains how to fix common problems. Hotstage runs workflows as written, so a workflow that is unsafe on GitHub is unsafe in Hotstage too. |
| A vulnerability in a dependency or in virtualisation software that Hotstage uses | That project or vendor. If Hotstage's use of it makes the vulnerability exploitable, report it to us as well. |

We also don't treat these as vulnerabilities in Hotstage:

- scanner output or missing hardening, with no demonstrated way to exploit it;
- attacks that need an attacker to already control the host machine or the user's account; and
- a workflow using up resources on the machine of the user who chose to run it.

If you're not sure whether an issue belongs to Hotstage or to someone else, report it to us. We will help route it.

## Supported versions

There are no releases yet, so no version receives security fixes. Don't rely on Hotstage for anything that needs to be secure.

Once there are releases, this is the policy:

- **Before version 1.0:** only the latest release receives security fixes. Fixes ship in a new release.
- **From version 1.0:** the latest minor release of the current major version receives security fixes. When a new major version comes out, the latest minor release of the previous major version also receives security fixes for 6 months.

A table of supported versions will be added here with the first release.

## Who handles reports

Today the founding maintainer, Thomas Bernier ([@thomasbernier97](https://github.com/thomasbernier97)), handles every report alone. Reports sent to security@hotstage.dev and through GitHub private vulnerability reporting reach only the founding maintainer.

As maintainers join, a security response team will be formed from them, as set out in [GOVERNANCE.md](GOVERNANCE.md#security-response). Its members will be listed here.

## Changes to this policy

Changes to this policy go through the RFC process in [GOVERNANCE.md](GOVERNANCE.md#significant-changes-rfcs). Updates to [Who handles reports](#who-handles-reports) follow GOVERNANCE.md, not an RFC. Corrections that don't change the policy's meaning, such as a fixed link, can be made in an ordinary pull request.

See also: [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
