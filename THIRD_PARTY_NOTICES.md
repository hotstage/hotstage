# Third-party notices

This file lists the third-party software that Hotstage includes, with the notices that each component's licence requires us to pass on.

**No third-party code is included yet.** Hotstage is pre-alpha and has no code to build or distribute. This file sets out the rules now, so that the first component added comes with its notice.

## How this file relates to LICENSE and NOTICE

- [LICENSE](LICENSE) is the Apache License 2.0, which covers Hotstage's own code and documentation.
- [NOTICE](NOTICE) holds the attribution notices for Hotstage itself. Under section 4(d) of the licence, anyone who redistributes Hotstage, or a work derived from it, must pass those notices on. It therefore holds only what is legally required, and stays short.
- This file holds the notices for components that Hotstage includes but didn't write, each under its own licence.

When a bundled component under the Apache License 2.0 has its own NOTICE file, the parts of it that apply to what Hotstage includes are also copied into Hotstage's NOTICE, as section 4(d) requires.

## When an entry is required

Add an entry when Hotstage includes a third-party work in what it publishes, in source or built form:

- code copied into this repository, whole or in part, including a vendored dependency;
- a dependency bundled into a release artifact, such as a statically linked library or a package inside a container or VM image that Hotstage distributes;
- GitHub's runner ([actions/runner](https://github.com/actions/runner), under the MIT licence as of 2026-12-13), if it ever ships inside an image or package that Hotstage distributes; and
- data, images or text taken from another project and published as part of Hotstage.

No entry is needed for:

- a dependency that a user's tools download separately and Hotstage doesn't redistribute, such as a package fetched from a registry at build time;
- software that Hotstage downloads on the user's machine from its original source, such as the runner if it is fetched from GitHub's releases when a job starts; and
- the workflows in the [conformance corpus](corpus/README.md), which entries identify by repository and commit without copying them. Each entry records its repository's licence.

Third-party documents kept verbatim in the repository carry their notices in place: the Apache License 2.0 in [LICENSE](LICENSE), the Developer Certificate of Origin in [DCO](DCO), and the Contributor Covenant, which [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) adapts and credits in its Attribution section.

## What each entry holds

| Field | What to record |
| --- | --- |
| Component | The project's name and a link to its source |
| Version | The exact version, tag or commit included |
| Licence | The SPDX licence id, such as `MIT` or `BSD-3-Clause` |
| Copyright | The copyright lines, exactly as the component gives them |
| Notice | The full licence text, and the component's own NOTICE text if it has one |
| Where it is used | The paths in this repository, or the artifacts it ships in |
| Modified | Whether Hotstage changed it, and where the changes are marked |

The rules come from section 4 of the Apache License 2.0 and from the licences of the components themselves. Apache-2.0 asks anyone who redistributes a work to give recipients a copy of its licence, to mark changed files with prominent notices, to keep all copyright, patent, trademark and attribution notices, and to pass on the notices in its NOTICE file. Most permissive licences, such as MIT and BSD, ask for their copyright line and licence text to go with every copy. Keep the notices in the copied files as well: never remove or edit a copyright notice or licence in a third-party file.

## Adding an entry

1. Check that the component's licence is compatible with Apache-2.0 ([CONTRIBUTING.md, Licensing](CONTRIBUTING.md#licensing)), and say in the pull request what the component is, where it comes from and its licence.
2. Add a section below, under **Components**, named after the component, with every field in the table above. Put the full licence and NOTICE texts in a fenced code block, copied exactly from the version you include.
3. If the component is under Apache-2.0 and has a NOTICE file, copy the parts that apply to what Hotstage includes into [NOTICE](NOTICE) in the same pull request.
4. If Hotstage changes the component, mark each changed file with a prominent notice that says so.
5. Keep entries in alphabetical order. When a component is removed or replaced, remove or update its entry in the same pull request.

This file is handwritten, so the 500-line limit on files applies to it. When the licence texts would take it past the limit, move them into a `third-party/` folder, one file per component, link each from its entry here, and list those files in [scripts/file-length-exemptions.txt](scripts/file-length-exemptions.txt) as verbatim third-party texts.

## Sources

- [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0), sections 4 and 6, checked on 2026-12-13.
- The Apache Software Foundation, [Assembling LICENSE and NOTICE files](https://infra.apache.org/licensing-howto.html) and [Source Header and Copyright Notice Policy](https://www.apache.org/legal/src-headers.html), checked on 2026-12-13. They are written for Apache projects, and Hotstage follows them as good practice.

## Components

None yet.
