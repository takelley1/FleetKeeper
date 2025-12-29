// Path: simplectl_agent/internal/metrics/packages.go
// Description: Collect installed package versions for agent metrics.
package metrics

import (
	"strings"
)

// DpkgPackageVersionFetcher queries dpkg for package versions.
type DpkgPackageVersionFetcher struct {
	runner CommandRunner
	lookup PathLookup
}

// FetchVersions returns versions for installed packages.
func (fetcher DpkgPackageVersionFetcher) FetchVersions(names []string) (map[string]string, error) {
	versions := make(map[string]string, len(names))
	if len(names) == 0 {
		return versions, nil
	}
	runner := fetcher.runner
	if runner == nil {
		runner = SystemCommandRunner{}
	}
	lookup := fetcher.lookup
	if lookup == nil {
		lookup = execPathLookup{}
	}
	if _, err := lookup.LookPath("dpkg-query"); err != nil {
		return versions, nil
	}
	for _, name := range names {
		output, err := runner.Run("dpkg-query", "-W", "-f=${Version}", name)
		if err != nil {
			continue
		}
		version := strings.TrimSpace(output)
		if version == "" {
			continue
		}
		versions[name] = version
	}
	return versions, nil
}
