# COPR packages

RPM packaging for Fedora 45 (x86_64), built by [Fedora COPR](https://copr.fedorainfracloud.org/coprs/vuquan/).

| Package | COPR project | Install |
| --- | --- | --- |
| keyd | [vuquan/keyd](https://copr.fedorainfracloud.org/coprs/vuquan/keyd/) | `sudo dnf copr enable vuquan/keyd && sudo dnf install keyd` |
| scrcpy | [vuquan/scrcpy](https://copr.fedorainfracloud.org/coprs/vuquan/scrcpy/) | `sudo dnf copr enable vuquan/scrcpy && sudo dnf install scrcpy` |
| starship | [vuquan/starship](https://copr.fedorainfracloud.org/coprs/vuquan/starship/) | `sudo dnf copr enable vuquan/starship && sudo dnf install starship` |
| yazi, resvg | [vuquan/yazi](https://copr.fedorainfracloud.org/coprs/vuquan/yazi/) | `sudo dnf copr enable vuquan/yazi && sudo dnf install yazi` |

## Updates

The [COPR packages workflow](.github/workflows/packages.yml) checks upstream stable releases daily. It also supports manual runs from the Actions tab.

For each new version, it updates the spec version, resets the RPM release to 1, downloads all RPM sources to calculate their SHA256 checksums, validates the spec with RPM, and opens a pull request. Merge the pull request to request a build of that package on COPR. Subsequent `dnf upgrade` runs pick up successful builds.

Each COPR package uses this repository as its SCM source, with branch `main`, subdirectory `packages`, its own spec filename, and the `rpkg` build method. The workflow uses package-specific custom webhooks stored in GitHub Actions secrets. Build results and logs are available from the corresponding COPR project above.

The updater is also available locally on Fedora with `gh`, `python3-rpm`, `rpm-build`, `redhat-rpm-config`, and `cargo-rpm-macros` installed:

```sh
python3 scripts/update-package.py starship
```
