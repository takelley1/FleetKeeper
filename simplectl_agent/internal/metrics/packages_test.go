// Path: simplectl_agent/internal/metrics/packages_test.go
// Description: Validate package version collection for agent metrics.
package metrics

import (
	"errors"
	"os"
	"path/filepath"
	"testing"
)

type fakePackageLookup struct {
	path string
	err  error
}

func (lookup fakePackageLookup) LookPath(name string) (string, error) {
	if lookup.err != nil {
		return "", lookup.err
	}
	return lookup.path, nil
}

type fakePackageRunner struct {
	outputs map[string]string
	errors  map[string]error
}

func (runner fakePackageRunner) Run(name string, args ...string) (string, error) {
	if len(args) == 0 {
		return "", errors.New("missing args")
	}
	packageName := args[len(args)-1]
	if runner.errors != nil {
		if err := runner.errors[packageName]; err != nil {
			return "", err
		}
	}
	return runner.outputs[packageName], nil
}

func TestDpkgPackageVersionFetcherReturnsEmptyWhenMissing(t *testing.T) {
	fetcher := DpkgPackageVersionFetcher{
		runner: fakePackageRunner{},
		lookup: fakePackageLookup{err: errors.New("missing")},
	}

	versions, err := fetcher.FetchVersions([]string{"curl"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if len(versions) != 0 {
		t.Fatalf("expected empty versions, got %v", versions)
	}
}

func TestDpkgPackageVersionFetcherHandlesEmptyNames(t *testing.T) {
	fetcher := DpkgPackageVersionFetcher{
		runner: fakePackageRunner{},
		lookup: fakePackageLookup{path: "/usr/bin/dpkg-query"},
	}

	versions, err := fetcher.FetchVersions([]string{})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if len(versions) != 0 {
		t.Fatalf("expected empty versions, got %v", versions)
	}
}

func TestDpkgPackageVersionFetcherUsesDefaultRunner(t *testing.T) {
	fetcher := DpkgPackageVersionFetcher{
		lookup: fakePackageLookup{err: errors.New("missing")},
	}

	versions, err := fetcher.FetchVersions([]string{"curl"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if len(versions) != 0 {
		t.Fatalf("expected empty versions, got %v", versions)
	}
}

func TestDpkgPackageVersionFetcherReturnsVersions(t *testing.T) {
	fetcher := DpkgPackageVersionFetcher{
		runner: fakePackageRunner{
			outputs: map[string]string{"curl": "7.88.1\n"},
		},
		lookup: fakePackageLookup{path: "/usr/bin/dpkg-query"},
	}

	versions, err := fetcher.FetchVersions([]string{"curl"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if versions["curl"] != "7.88.1" {
		t.Fatalf("expected curl version, got %s", versions["curl"])
	}
}

func TestDpkgPackageVersionFetcherSkipsMissingPackage(t *testing.T) {
	fetcher := DpkgPackageVersionFetcher{
		runner: fakePackageRunner{
			outputs: map[string]string{"curl": "7.88.1\n"},
			errors:  map[string]error{"nginx": errors.New("missing")},
		},
		lookup: fakePackageLookup{path: "/usr/bin/dpkg-query"},
	}

	versions, err := fetcher.FetchVersions([]string{"curl", "nginx"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if versions["curl"] != "7.88.1" {
		t.Fatalf("expected curl version")
	}
	if _, ok := versions["nginx"]; ok {
		t.Fatalf("expected missing package to be skipped")
	}
}

func TestDpkgPackageVersionFetcherSkipsEmptyOutput(t *testing.T) {
	fetcher := DpkgPackageVersionFetcher{
		runner: fakePackageRunner{
			outputs: map[string]string{"curl": "   \n"},
		},
		lookup: fakePackageLookup{path: "/usr/bin/dpkg-query"},
	}

	versions, err := fetcher.FetchVersions([]string{"curl"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if len(versions) != 0 {
		t.Fatalf("expected empty versions, got %v", versions)
	}
}

func TestDpkgPackageVersionFetcherUsesDefaultLookup(t *testing.T) {
	tempDir := t.TempDir()
	dpkgPath := filepath.Join(tempDir, "dpkg-query")
	if err := os.WriteFile(dpkgPath, []byte("#!/usr/bin/env sh\n"), 0o755); err != nil {
		t.Fatalf("failed to write dpkg-query stub: %v", err)
	}
	t.Setenv("PATH", tempDir)
	fetcher := DpkgPackageVersionFetcher{
		runner: fakePackageRunner{
			outputs: map[string]string{"curl": "7.88.1\n"},
		},
	}

	versions, err := fetcher.FetchVersions([]string{"curl"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if versions["curl"] != "7.88.1" {
		t.Fatalf("expected curl version")
	}
}
