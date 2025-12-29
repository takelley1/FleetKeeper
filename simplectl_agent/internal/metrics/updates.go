// Path: simplectl_agent/internal/metrics/updates.go
// Description: Count pending package updates for agent metrics payloads.
package metrics

import (
	"fmt"
	"os/exec"
	"strings"
)

// PathLookup checks whether an executable is available on PATH.
type PathLookup interface {
	LookPath(name string) (string, error)
}

type execPathLookup struct{}

func (execPathLookup) LookPath(name string) (string, error) {
	return exec.LookPath(name)
}

// AptUpdateCounter reports pending updates using apt-get when available.
type AptUpdateCounter struct {
	runner CommandRunner
	lookup PathLookup
}

// CountPendingUpdates returns the number of pending package updates.
func (counter AptUpdateCounter) CountPendingUpdates() (int, error) {
	runner := counter.runner
	if runner == nil {
		runner = SystemCommandRunner{}
	}
	lookup := counter.lookup
	if lookup == nil {
		lookup = execPathLookup{}
	}
	if _, err := lookup.LookPath("apt-get"); err != nil {
		return 0, nil
	}
	output, err := runner.Run("apt-get", "-s", "upgrade")
	if err != nil {
		return 0, fmt.Errorf("apt-get upgrade failed: %w", err)
	}
	return countAptUpdates(output), nil
}

func countAptUpdates(output string) int {
	count := 0
	for _, line := range strings.Split(output, "\n") {
		trimmed := strings.TrimSpace(line)
		if strings.HasPrefix(trimmed, "Inst ") {
			count++
		}
	}
	return count
}
