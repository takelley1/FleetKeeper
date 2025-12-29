// Path: simplectl_agent/internal/metrics/updates_test.go
// Description: Validate package update counting helpers for the agent.
package metrics

import (
	"errors"
	"os"
	"path/filepath"
	"testing"
)

type fakePathLookup struct {
	path string
	err  error
}

func (lookup fakePathLookup) LookPath(name string) (string, error) {
	if lookup.err != nil {
		return "", lookup.err
	}
	return lookup.path, nil
}

type fakeUpdateRunner struct {
	output string
	err    error
}

func (runner fakeUpdateRunner) Run(name string, args ...string) (string, error) {
	if runner.err != nil {
		return "", runner.err
	}
	return runner.output, nil
}

func TestCountAptUpdatesCountsInstLines(t *testing.T) {
	output := "Inst pkg1 [1.0] (1.1 repo)\nInst pkg2 [2.0] (2.1 repo)\n"

	count := countAptUpdates(output)

	if count != 2 {
		t.Fatalf("expected 2 updates, got %d", count)
	}
}

func TestAptUpdateCounterReturnsZeroWhenMissing(t *testing.T) {
	counter := AptUpdateCounter{
		runner: fakeUpdateRunner{},
		lookup: fakePathLookup{err: errors.New("missing")},
	}

	count, err := counter.CountPendingUpdates()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if count != 0 {
		t.Fatalf("expected 0 updates, got %d", count)
	}
}

func TestAptUpdateCounterUsesDefaultRunner(t *testing.T) {
	counter := AptUpdateCounter{
		lookup: fakePathLookup{err: errors.New("missing")},
	}

	count, err := counter.CountPendingUpdates()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if count != 0 {
		t.Fatalf("expected 0 updates, got %d", count)
	}
}

func TestAptUpdateCounterReturnsErrorOnRunFailure(t *testing.T) {
	counter := AptUpdateCounter{
		runner: fakeUpdateRunner{err: errors.New("run")},
		lookup: fakePathLookup{path: "/usr/bin/apt-get"},
	}

	_, err := counter.CountPendingUpdates()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestAptUpdateCounterCountsUpdates(t *testing.T) {
	counter := AptUpdateCounter{
		runner: fakeUpdateRunner{
			output: "Inst pkg1 [1.0] (1.1 repo)\nInst pkg2 [2.0] (2.1 repo)\n",
		},
		lookup: fakePathLookup{path: "/usr/bin/apt-get"},
	}

	count, err := counter.CountPendingUpdates()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if count != 2 {
		t.Fatalf("expected 2 updates, got %d", count)
	}
}

func TestAptUpdateCounterUsesDefaultLookup(t *testing.T) {
	tempDir := t.TempDir()
	aptPath := filepath.Join(tempDir, "apt-get")
	if err := os.WriteFile(aptPath, []byte("#!/usr/bin/env sh\n"), 0o755); err != nil {
		t.Fatalf("failed to write apt-get stub: %v", err)
	}
	t.Setenv("PATH", tempDir)
	counter := AptUpdateCounter{
		runner: fakeUpdateRunner{
			output: "Inst pkg1 [1.0] (1.1 repo)\n",
		},
	}

	count, err := counter.CountPendingUpdates()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if count != 1 {
		t.Fatalf("expected 1 update, got %d", count)
	}
}
