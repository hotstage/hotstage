"""Tables for screening workflows: runner labels, safety rules, tools.

Kept apart from detect.py so that the rules can be read and reviewed on
their own. Every pattern is matched case-insensitively. Action names are
matched on owner/repo, or owner/repo/path for actions in subfolders.
"""

import re

# Standard GitHub-hosted runner labels, from the table in corpus/README.md
# (checked 2026-12-13): label -> (os, arch).
STANDARD_LABELS = {
    **{label: ("linux", "x64") for label in (
        "ubuntu-latest", "ubuntu-26.04", "ubuntu-24.04", "ubuntu-22.04",
        "ubuntu-slim")},
    **{label: ("linux", "arm64") for label in (
        "ubuntu-26.04-arm", "ubuntu-24.04-arm", "ubuntu-22.04-arm")},
    **{label: ("windows", "x64") for label in (
        "windows-latest", "windows-2025", "windows-2025-vs2026",
        "windows-2022")},
    **{label: ("windows", "arm64") for label in (
        "windows-11-arm", "windows-11-vs2026-arm")},
    **{label: ("macos", "arm64") for label in (
        "macos-latest", "macos-26", "macos-15")},
    **{label: ("macos", "x64") for label in (
        "macos-26-intel", "macos-15-intel")},
}

# Labels GitHub has retired, so a job asking for them never runs.
RETIRED_LABEL = re.compile(
    r"^(ubuntu-(16|18|20)\.04|ubuntu-latest-arm|macos-(10\.\d+|11|12|13|14)"
    r"(-(arm64|large|xlarge|xl))?|windows-(2016|2019)|macos-latest-"
    r"(large|xlarge))$", re.I)

# Actions whose use is never safe in a reference organisation, by the
# category of side effect (docs/research/corpus-v1.md, "Safe to run").
UNSAFE_ACTIONS = {
    "deploy": [
        "peaceiris/actions-gh-pages", "jamesives/github-pages-deploy-action",
        "actions/deploy-pages", "actions/upload-pages-artifact",
        "actions/configure-pages", "cloudflare/wrangler-action",
        "cloudflare/pages-action", "amondnet/vercel-action",
        "netlify/actions", "nwtgck/actions-netlify", "aws-actions/",
        "azure/webapps-deploy", "azure/login", "azure/functions-action",
        "google-github-actions/auth", "google-github-actions/deploy",
        "google-github-actions/upload-cloud-storage",
        "superfly/flyctl-actions", "appleboy/ssh-action",
        "appleboy/scp-action", "burnett01/rsync-deployments",
        "easingthemes/ssh-deploy", "firebaseextended/action-hosting-deploy",
        "w9jds/firebase-action", "akhileshns/heroku-deploy",
        "shalzz/zola-deploy-action", "crazy-max/ghaction-github-pages",
        "jakejarvis/s3-sync-action", "samkirkland/ftp-deploy-action",
        "webfactory/ssh-agent", "shimataro/ssh-key-action",
    ],
    "publish": [
        "pypa/gh-action-pypi-publish", "docker/login-action",
        "js-devtools/npm-publish", "rubygems/release-gem",
        "rubygems/configure-rubygems-credentials", "changesets/action",
        "cycjimmy/semantic-release-action", "codfish/semantic-release-action",
        "goreleaser/goreleaser-action", "anchore/sbom-action",
        "actions/attest", "sigstore/gh-action-", "actions/delete-package-versions",
        "katyo/publish-crates", "jreleaser/release-action",
        "julia-actions/register", "dart-lang/setup-dart/.github/workflows/publish",
        "mikepenz/release-changelog-builder",
    ],
    "release": [
        "softprops/action-gh-release", "ncipollo/release-action",
        "actions/create-release", "actions/upload-release-asset",
        "svenstaro/upload-release-action", "googleapis/release-please-action",
        "google-github-actions/release-please-action",
        "release-drafter/release-drafter", "mathieudutour/github-tag-action",
        "anothrnick/github-tag-action", "rickstaa/action-create-tag",
        "taiki-e/upload-rust-binary-action", "taiki-e/create-gh-release-action",
        "marvinpinto/action-automatic-releases", "pyTooling/Actions/releaser",
        "andelf/nightly-release",
    ],
    "push": [
        "stefanzweifel/git-auto-commit-action", "endbug/add-and-commit",
        "peter-evans/create-pull-request", "ad-m/github-push-action",
        "gr2m/create-or-update-pull-request-action",
        "devops-infra/action-commit-push", "benchmark-action/github-action-benchmark",
        "autofix-ci/action",
    ],
    "comment": [
        "actions/labeler", "actions/stale", "actions/first-interaction",
        "marocchino/sticky-pull-request-comment",
        "thollander/actions-comment-pull-request", "mshick/add-pr-comment",
        "peter-evans/create-or-update-comment", "peter-evans/close-",
        "peter-evans/create-issue", "peter-evans/slash-command-dispatch",
        "actions-ecosystem/", "reviewdog/", "dorny/test-reporter",
        "mikepenz/action-junit-report", "enricomi/publish-unit-test-result",
        "danger/danger-js", "dessant/", "actions/add-to-project",
        "github/issue-labeler", "srvaroa/labeler", "github/codeql-action",
        "ossf/scorecard-action", "orgoro/coverage", "5monkeys/cobertura-action",
        "rustsec/audit-check", "actions-rs/audit-check", "super-linter/",
        "github/super-linter", "wearerequired/lint-action",
        "styfle/cancel-workflow-action", "andymckay/cancel-action",
        "potiuk/cancel-workflow-runs", "c-hive/gha-remove-artifacts",
        "actions/delete-package-versions", "py-cov-action/python-coverage-comment-action",
        "madrapps/jacoco-report", "romeovs/lcov-reporter-action",
    ],
    "notify": [
        "slackapi/", "8398a7/action-slack", "rtcamp/action-slack-notify",
        "sarisia/actions-status-discord", "appleboy/telegram-action",
        "appleboy/discord-action", "dawidd6/action-send-mail",
        "ilshidur/action-discord", "tsickert/discord-webhook",
        "zulip/github-actions-zulip", "jdcargile/ms-teams-notification",
        "skitionek/notify-microsoft-teams", "rjstone/discord-webhook-notify",
        "act10ns/slack", "ravsamhq/notify-slack-action",
    ],
    "external": [
        "codecov/", "coverallsapp/", "shogo82148/actions-goveralls",
        "sonarsource/", "qltysh/", "paambaati/codeclimate-action",
        "fossas/", "snyk/", "github/dependency-submission-toolkit",
        "advanced-security/", "gradle/actions/dependency-submission",
        "actions/go-dependency-submission", "mxschmitt/action-tmate",
        "lhotari/action-upterm", "owenthereal/action-upterm",
        "csexton/debugger-action", "deepsourcelabs/", "chromaui/action",
        "browserstack/", "saucelabs/", "getsentry/action-release",
        "datadog/", "launchableinc/", "buildkite/", "codspeedhq/action",
        "bencherdev/bencher", "schneegans/dynamic-badges-action",
        "cloudsmith-io/", "jfrog/setup-jfrog-cli", "depot/",
    ],
}

# Actions that are safe in some configurations and not in others: the
# reader checks how each use is configured.
REVIEW_ACTIONS = [
    "actions/github-script", "cypress-io/github-action", "cachix/cachix-action",
    "pyo3/maturin-action", "dependabot/fetch-metadata", "webfactory/ssh-agent",
    "anchore/sbom-action", "amannn/action-semantic-pull-request",
    "actions/dependency-review-action", "jwalton/gh-find-current-pr",
    "lewagon/wait-on-check-action", "fountainhead/action-wait-for-check",
    "irongut/codecoveragesummary", "trilom/file-changes-action",
    "tj-actions/", "dawidd6/action-download-artifact", "docker/build-push-action",
    "docker/bake-action", "pypa/cibuildwheel", "lycheeverse/lychee-action",
    "treosh/lighthouse-ci-action", "bahmutov/npm-install",
    "peter-evans/find-comment", "nick-fields/retry", "nick-invision/retry",
    "wretry", "mxschmitt/", "hashicorp/", "pulumi/", "azure/", "google-github-actions/",
]

# Run-step commands with side effects outside the job, by category. A
# match on a line that also says --dry-run, --snapshot or --skip-publish is
# ignored.
UNSAFE_RUN = {
    "push": [r"\bgit\s+push\b", r"\bgit\s+commit\b.*&&.*\bpush\b"],
    "publish": [
        r"\b(npm|yarn|pnpm|bun)\s+(npm\s+)?publish\b", r"\bcargo\s+publish\b",
        r"\btwine\s+upload\b", r"\b(poetry|uv|flit|hatch|pdm)\s+publish\b",
        r"\bgem\s+push\b", r"\bdocker\s+(push|login)\b", r"\bpodman\s+push\b",
        r"\bmvnw?\b[^\n]*\bdeploy\b", r"\bgradlew?\b[^\n]*\bpublish",
        r"\b(dotnet\s+)?nuget\s+push\b", r"\b(vsce|ovsx)\s+publish\b",
        r"\bhelm\s+push\b", r"\boras\s+push\b", r"\bcrane\s+(push|copy)\b",
        r"\bgoreleaser\s+release\b", r"\bsemantic-release\b",
        r"\b(changeset|lerna)\s+publish\b", r"\bcachix\s+push\b",
        r"\bmaturin\s+(publish|upload)\b", r"\bmix\s+hex\.publish\b",
        r"\b(dart\s+|flutter\s+)?pub\s+publish\b", r"\bpod\s+trunk\s+push\b",
        r"\b(deno|jsr)\s+publish\b", r"\bsnapcraft\s+upload\b",
        r"\bnimble\s+publish\b", r"\bopam\s+publish\b",
        r"\bmvn\b[^\n]*\bcentral-publishing\b", r"\bjreleaser\b",
    ],
    "release": [
        r"\bgh\s+release\s+(create|upload|edit|delete)\b",
        r"\bgit\s+tag\s+(-[asfm]\s+|--annotate\s+)?['\"]?v?\d",
    ],
    "comment": [
        r"\bgh\s+(pr|issue)\s+(comment|create|edit|close|merge|review|"
        r"reopen|lock|ready)\b", r"\bgh\s+label\b",
        r"\bgh\s+(workflow|run)\s+(run|cancel|rerun|delete|enable|disable)\b",
        r"\bgh\s+(gist|secret)\b", r"\bgh\s+variable\s+(set|delete)\b",
        r"\bgh\s+cache\s+delete\b", r"\bgh\s+repo\s+(create|edit|delete|fork)\b",
        r"\bgh\s+api\b[^\n]*(-X|--method)\s*['\"]?(POST|PUT|PATCH|DELETE)",
        r"\bgh\s+api\b[^\n]*\s(-f|-F|--field|--raw-field|--input)\s",
    ],
    "notify": [r"hooks\.slack\.com", r"discord(app)?\.com/api/webhooks",
                r"api\.telegram\.org", r"\bsendmail\b", r"\bmail\s+-s\b"],
    "external": [
        r"\bcurl\b[^\n]*(\s-X\s*['\"]?(POST|PUT|PATCH|DELETE)|\s--data\b|"
        r"\s-d\s|\s-F\s|\s--form\b|\s--upload-file\b|\s-T\s)",
        r"\bwget\b[^\n]*--post", r"\bInvoke-(RestMethod|WebRequest)\b[^\n]*"
        r"-Method\s+['\"]?(Post|Put|Patch|Delete)",
        r"\baws\s+s3\s+(cp|sync|mv|rm)\b", r"\bgsutil\s+(cp|rsync|mv)\b",
        r"\baz\s+storage\b", r"\b(wrangler|netlify|vercel|firebase|flyctl|"
        r"fly)\s+deploy\b", r"\bterraform\s+apply\b", r"\bssh\s+\S+@",
        r"\bscp\s", r"\brsync\b[^\n]*\S+@\S+:", r"\bcodecov\b",
        r"\bcoveralls\b", r"\bsonar-scanner\b", r"\bupterm\b", r"\btmate\b",
        r"\bcodacy-coverage-reporter\b", r"\bbencher\s+run\b",
        # Cryptocurrency miners: found once in a selected workflow.
        r"\b(xmrig|minerd|cpuminer|nbminer|t-rex|lolminer)\b",
        r"stratum\+(tcp|ssl)://", r"\bunmineable\.com\b",
    ],
}
SAFE_FLAG = re.compile(r"--dry-run|--snapshot|--skip-publish|--no-publish|"
                        r"\bdry_run\b|--dryrun|-n\s+publish", re.I)

# Tool families: commands that the runner image provides, and the setup
# actions that install the family instead. A command used without one of
# its family's setup actions in the job relies on the runner image.
TOOL_FAMILIES = {
    "node": (
        {"corepack", "node", "npm", "npx", "pnpm", "yarn"},
        ["setup-node", "volta-cli/action", "setup-bun"]),
    "python": (
        {"pip", "pip3", "pipx", "py", "python", "python3"},
        ["setup-python", "setup-uv", "miniconda", "micromamba", "setup-pixi", "setup-rye"]),
    "go": (
        {"go"},
        ["setup-go"]),
    "rust": (
        {"cargo", "rustc", "rustfmt", "rustup"},
        ["rust-toolchain", "toolchain", "setup-rust", "rustup"]),
    "java": (
        {"./gradlew", "./mvnw", "ant", "gradle", "java", "javac", "mvn",
          "sbt"},
        ["setup-java", "setup-gradle", "gradle-build-action", "setup-sbt", "setup-graalvm"]),
    "dotnet": (
        {"dotnet", "msbuild", "nuget"},
        ["setup-dotnet", "setup-msbuild", "setup-nuget", "msvc-dev-cmd"]),
    "ruby": (
        {"bundle", "bundler", "gem", "rake", "ruby"},
        ["setup-ruby"]),
    "php": (
        {"composer", "php"},
        ["setup-php"]),
    "image": (
        {"7z", "R", "Rscript", "ansible", "apt-get", "automake",
          "autoreconf", "aws", "az", "bazel", "bazelisk", "brew", "buildah",
          "cabal", "ccache", "choco", "chromedriver", "cl", "clang",
          "clang-format", "clang-tidy", "cmake", "conda", "docker",
          "docker-compose", "firefox", "g++", "gcc", "gcloud", "gh", "ghc",
          "google-chrome", "helm", "jq", "julia", "kind", "kubectl", "lld",
          "make", "meson", "minikube", "mongosh", "mysql", "ninja", "nvm",
          "packer", "pacman", "pkg-config", "podman", "psql", "pwsh",
          "shellcheck", "sqlite3", "stack", "swift", "terraform", "valgrind",
          "vcpkg", "xcodebuild", "xcrun", "xvfb-run", "yamllint", "zstd"},
        []),
}
# Words that may come before a command: they are skipped to find it.
COMMAND_PREFIXES = {"sudo", "then", "do", "time", "exec", "env", "else",
                    "!", "{", "nohup", "xvfb-run", "&"}
COMMAND_SPLIT = re.compile(r"[;&|()`\n]|\$\(")

SYSTEM_PACKAGES = re.compile(
    r"\b(apt-get|apt|aptitude|brew|choco|winget|pacman|dnf|yum|apk|zypper|"
    r"port|snap|scoop)\s+(-\S+\s+)*(install|add|upgrade|-S\w*|-U)\b|"
    r"\bsudo\b|\bInstall-Module\b|\bAdd-WindowsCapability\b", re.I | re.M)

DOCKER_RUN = re.compile(
    r"\b(docker|podman)(-compose)?\s+(-\S+\s+)*(build|run|compose|pull|exec|"
    r"buildx|load|create|start|up|network|volume|cp|save|tag)\b|"
    r"\bdocker-compose\b", re.I)

DOCKER_ACTIONS = ("docker/setup-buildx-action", "docker/build-push-action",
                  "docker/setup-qemu-action", "docker/bake-action",
                  "docker/setup-compose-action", "hoverkraft-tech/compose-action",
                  "isbang/compose-action", "helm/kind-action",
                  "medyagh/setup-minikube")

SETUP_ACTION = re.compile(
    r"(^|/)(setup-[\w.-]+|[\w-]*-toolchain|toolchain|install-nix-action|"
    r"nix-installer-action|mise-action|asdf-vm/actions|flutter-action|"
    r"msvc-dev-cmd|install-action|action-setup|install-crystal|"
    r"gh-actions-lua|setup|setup-homebrew|setup-action|install-qt-action|"
    r"cache-apt-pkgs-action|install-llvm-action|setup-cpp)(@|/|$)", re.I)

# Caching: an action that always uses the Actions cache, or a setup action
# input that turns its cache on.
CACHE_ACTIONS = ("actions/cache", "swatinem/rust-cache",
                  "mozilla-actions/sccache-action", "hendrikmuhs/ccache-action",
                  "gradle/actions/setup-gradle", "gradle/gradle-build-action",
                  "cache-apt-pkgs-action", "actions/setup-go",
                  "astral-sh/setup-uv", "prefix-dev/setup-pixi",
                  "denoland/setup-deno", "oven-sh/setup-bun",
                  "julia-actions/cache", "nix-community/cache-nix-action",
                  "magic-nix-cache-action", "leafo/gh-actions-luarocks",
                  "chetan/git-restore-mtime-action", "jdx/mise-action",
                  "pnpm/action-setup", "useblacksmith/cache")
CACHE_INPUTS = ("cache", "bundler-cache", "enable-cache", "cache-dependency-path",
                "cache-binary", "cache-on-failure", "use-cache", "cache-key")

EXPRESSION_FUNCTIONS = re.compile(
    r"\b(contains|startsWith|endsWith|format|join|toJSON|fromJSON|case)\s*\(",
    re.I)
STATUS_FUNCTIONS = re.compile(r"\b(always|failure|success|cancelled)\s*\(\s*\)",
                              re.I)
WORKFLOW_COMMANDS = re.compile(
    r"::(group|endgroup|add-mask|error|warning|notice|debug|add-matcher|"
    r"remove-matcher|stop-commands|set-output|save-state|echo)\b")
LOCAL_RUN_GUARD = re.compile(r"\benv\.ACT\b|\$\{?ACT\}?\b|\$env:ACT\b|"
                              r"nektos/act|\bACT\s*[!=]=", re.M)
GH_SUBCOMMANDS = {"api", "release", "pr", "issue", "run", "repo", "search",
                  "workflow", "attestation", "cache", "label", "browse"}
GIT_HISTORY = re.compile(r"git\s+fetch\b[^\n]*(--unshallow|--tags|--depth|"
                          r"--deepen|--shallow)|git\s+describe\b|"
                          r"git\s+log\b[^\n]*\.\.", re.I)
