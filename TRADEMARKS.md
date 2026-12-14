# Trademarks

This document covers two things: the trademarks of other companies that Hotstage's documentation and software name, and how others may use the Hotstage name.

Hotstage's [licence](LICENSE) covers its code and documentation, not names. Section 6 of the Apache License 2.0 says the licence "does not grant permission to use the trade names, trademarks, service marks, or product names of the Licensor", except to describe where the work comes from and to reproduce the NOTICE file. This policy says what else you may do with the Hotstage name.

This is not legal advice. If you are unsure whether a use is allowed, ask (see [Questions](#questions)).

## Third-party trademarks

Hotstage plans to run GitHub Actions workflows on your own machine, with jobs on Linux, macOS and Windows. To say so, it has to name other companies' products. Hotstage uses these names only to describe what it works with. It is not affiliated with, sponsored by or endorsed by any of these companies.

| Mark | Owner | How Hotstage writes it |
| --- | --- | --- |
| GitHub | GitHub, Inc. | "GitHub", with a capital G and H, never "Github" |
| GitHub Actions | GitHub, Inc. | "GitHub Actions", as a descriptive name for what Hotstage runs: "runs GitHub Actions workflows locally" |
| macOS | Apple Inc. | "macOS", with a lower-case m, as an adjective: "macOS jobs", "macOS virtual machines" |
| Xcode | Apple Inc. | "Xcode", as an adjective: "Xcode developer software" |
| Mac | Apple Inc. | "Mac", singular: "a Mac", "Mac computers", never "Macs" |
| Apple silicon | Apple Inc. (the "Apple" part) | "Apple silicon", with a lower-case s, as Apple writes it |
| Windows | Microsoft | "Windows": "Windows jobs", "Windows images" |
| Hyper-V | Microsoft | "Hyper-V", with the hyphen |
| Visual Studio | Microsoft | "Visual Studio", in full |

### Statements

These statements appear in the [README](README.md#trademarks), and anywhere else the project describes itself at length:

> Hotstage is not affiliated with or endorsed by GitHub, Inc. GitHub and GitHub Actions are trademarks of GitHub, Inc.
>
> Apple, Mac, macOS and Xcode are trademarks of Apple Inc., registered in the U.S. and other countries and regions.
>
> Microsoft, Hyper-V, Visual Studio and Windows are trademarks of the Microsoft group of companies.

Apple silicon isn't on Apple's trademark list, so the Apple statement doesn't name it. Its "Apple" part is Apple's mark, and the project treats the phrase as Apple's.

Other names in the project, such as those of other open source tools, may be trademarks of their owners.

### Rules the project follows

- **Describe, never brand.** Use the marks only to say what Hotstage works with or runs: "runs GitHub Actions workflows locally", "uses GitHub's official actions/runner, unmodified", "runs macOS jobs on a Mac". Never use a mark as part of Hotstage's name or a product name, such as "Hotstage for GitHub Actions".
- **No affiliation or endorsement.** Never call Hotstage "official", "GitHub-approved", "certified" or anything that suggests GitHub, Apple or Microsoft made, approved or supports it. "Official" may describe GitHub's own runner, never Hotstage.
- **Marks as adjectives.** Follow each mark with a generic word ("macOS jobs", "Windows images", "Xcode developer software"). Don't make marks plural, possessive or into verbs, and don't abbreviate or alter them.
- **No marks in names or domains.** No project, package, domain, repository or account name contains a GitHub, Apple or Microsoft mark. Hotstage's domain is hotstage.dev.
- **No third-party logos as identity.** No GitHub, Apple or Microsoft logo is used as Hotstage's logo, icon or identity. GitHub's guidelines allow a permitted GitHub logo only to show integration, less prominently than the project's own name and unmodified. If one is ever used, it goes only in a secondary "integrates with" position, and only after a pull request that checks GitHub's guidelines at the time. Apple and Microsoft logos are never used: both companies require a licence for any use.
- **Hotstage's own parts carry its name.** Hotstage's own control plane is called the "Hotstage server" in the CLI and documentation, never "GitHub" or a GitHub product name.
- **Trademark symbols.** The project's documents are published worldwide and don't add ™ or ® symbols, as Apple's list advises for publications outside the United States. The statements above give notice instead.

## The Hotstage name

The Hotstage name identifies one project: the software developed in [hotstage/hotstage](https://github.com/hotstage/hotstage) and the releases the project publishes. This policy keeps the name meaningful, so that people know what they get when they install something called Hotstage. It is meant to be generous to users, packagers and contributors.

The name is not a registered trademark at present.

### What you may do without asking

- **Refer to the project.** Use "Hotstage" in articles, talks, blog posts, books, courses, documentation and discussions about the project, including critical ones.
- **Say that your work works with Hotstage.** For example: "a plugin for Hotstage", "tested with Hotstage", "compatible with Hotstage". The statement must be true, and your own name must be more prominent than Hotstage's.
- **Redistribute it unmodified.** Distribute unmodified source code, or the release binaries the project publishes, under the name Hotstage, as the licence allows. This includes packaging for an operating system distribution or a package registry, with only the changes needed to build, install or integrate it there, provided those changes don't alter what the software does for its users.
- **Fork it for contributing.** Keep the name in a fork that exists to develop changes for the project, such as a fork on GitHub for a pull request, as long as you don't distribute builds of it to others under the Hotstage name.
- **Run community activities.** Use the name for free, non-commercial meetups, workshops and study groups about the project, as long as they don't appear to be run by the project.

### What needs care

- **Modified versions you distribute.** If you distribute a build that changes Hotstage beyond packaging, you may say it is "based on Hotstage" or "derived from Hotstage", but you must make clear that it is modified, and say how. Don't call it simply "Hotstage", and don't suggest that the project made, reviewed or endorses it.
- **Forks that become separate projects.** A fork that is developed and distributed on its own needs its own name. It may say truthfully that it is a fork of Hotstage.
- **Hosted services.** A service that runs Hotstage for others may say that it does, but must not be named "Hotstage" or suggest that the project operates or endorses it.

### What is not allowed

- **Implying official status or endorsement.** Don't present a product, service, build, event or account as official, or as made, approved or supported by the Hotstage project, unless it is.
- **Confusingly similar names.** Don't use "Hotstage", or a name or logo similar enough to cause confusion, for different software, especially software that runs CI workflows or virtual machines.
- **Registering the name.** Don't register "Hotstage", or a confusingly similar name, as a trademark, company name, domain name or package name of your own.
- **Misleading use.** Don't use the name in a way that is false or misleading, or that disparages the project or its contributors.

### Questions

If you aren't sure whether a use is allowed, or want permission for something this policy doesn't cover, open an issue in [hotstage/hotstage](https://github.com/hotstage/hotstage/issues). If you notice a use that seems to break this policy, open an issue too, rather than contacting the person or organisation yourself.

### How this policy changes

This policy may change through the project's RFC process ([GOVERNANCE.md, Significant changes](GOVERNANCE.md#significant-changes-rfcs)). A change that narrows what people may do applies only from the date the change is merged.

## Sources

Each was checked on 2026-12-13.

- GitHub: [Logo](https://brand.github.com/foundations/logo) guidance in the brand toolkit; [GitHub Logo Policy](https://docs.github.com/en/site-policy/other-site-policies/github-logo-policy); [GitHub Trademark Policy](https://docs.github.com/en/site-policy/content-removal-policies/github-trademark-policy); [GitHub Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service), section G (effective 27 April 2026).
- Apple: [Guidelines for Using Apple Trademarks and Copyrights](https://www.apple.com/legal/intellectual-property/guidelinesfor3rdparties.html); [Apple Trademark List](https://www.apple.com/legal/intellectual-property/trademark/appletmlist.html) (updated 20 November 2026); [Mac computers with Apple silicon](https://support.apple.com/en-us/116943), for Apple's spelling of Apple silicon.
- Microsoft: [Trademark and Brand Guidelines](https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks), with the Microsoft trademark list (November 2026) and the Windows trademark guidelines (February 2026) that it links to.
- [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0), section 6.
- Models for the Hotstage name policy, used for structure: the [Rust Language Trademark Policy](https://rustfoundation.org/policy/rust-trademark-policy/), the Linux Foundation's [Trademark Usage](https://www.linuxfoundation.org/legal/trademark-usage) guidelines and the [PSF Trademark Usage Policy](https://www.python.org/psf/trademarks/).
