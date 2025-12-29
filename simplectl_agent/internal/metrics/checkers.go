// Path: simplectl_agent/internal/metrics/checkers.go
// Description: Check process and service health for the agent metrics payload.
package metrics

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

// DirLister lists directory entries.
type DirLister interface {
	ReadDir(path string) ([]os.DirEntry, error)
}

// ProcChecker inspects running processes by name.
type ProcChecker struct {
	reader FileReader
	lister DirLister
}

// Check reports whether each process name is active.
func (checker ProcChecker) Check(names []string) (map[string]bool, error) {
	results := initResults(names)
	if len(names) == 0 {
		return results, nil
	}
	entries, err := checker.lister.ReadDir("/proc")
	if err != nil {
		return nil, err
	}
	for _, entry := range entries {
		if !entry.IsDir() || !isNumeric(entry.Name()) {
			continue
		}
		procName, err := checker.readProcessName(entry.Name())
		if err != nil {
			continue
		}
		if _, exists := results[procName]; exists {
			results[procName] = true
		}
	}
	return results, nil
}

func (checker ProcChecker) readProcessName(pid string) (string, error) {
	path := filepath.Join("/proc", pid, "comm")
	raw, err := checker.reader.ReadFile(path)
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(string(raw)), nil
}

func initResults(names []string) map[string]bool {
	results := make(map[string]bool, len(names))
	for _, name := range names {
		results[name] = false
	}
	return results
}

func isNumeric(value string) bool {
	for _, runeValue := range value {
		if runeValue < '0' || runeValue > '9' {
			return false
		}
	}
	return value != ""
}

// ServiceChecker inspects systemd service health.
type ServiceChecker struct {
	runner CommandRunner
}

// Check reports whether each service is active according to systemctl.
func (checker ServiceChecker) Check(names []string) (map[string]bool, error) {
	results := initResults(names)
	if len(names) == 0 {
		return results, nil
	}
	for _, name := range names {
		output, err := checker.runner.Run("systemctl", "is-active", name)
		if err != nil {
			return nil, fmt.Errorf("service check failed: %w", err)
		}
		results[name] = strings.TrimSpace(output) == "active"
	}
	return results, nil
}

type osDirLister struct{}

func (osDirLister) ReadDir(path string) ([]os.DirEntry, error) {
	return os.ReadDir(path)
}
