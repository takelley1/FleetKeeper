// Path: simplectl_agent/internal/metrics/checkers_test.go
// Description: Validate process and service health check helpers.
package metrics

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

type fakeLister struct {
	entries []os.DirEntry
	err     error
}

func (lister fakeLister) ReadDir(path string) ([]os.DirEntry, error) {
	if lister.err != nil {
		return nil, lister.err
	}
	return lister.entries, nil
}

type fakeEntry struct {
	name  string
	isDir bool
}

func (entry fakeEntry) Name() string               { return entry.name }
func (entry fakeEntry) IsDir() bool                { return entry.isDir }
func (entry fakeEntry) Type() os.FileMode          { return 0 }
func (entry fakeEntry) Info() (os.FileInfo, error) { return nil, nil }

type fakeRunner struct {
	output string
	err    error
}

func (runner fakeRunner) Run(name string, args ...string) (string, error) {
	if runner.err != nil {
		return "", runner.err
	}
	return runner.output, nil
}

type mapReader struct {
	values map[string]string
}

func (reader mapReader) ReadFile(path string) ([]byte, error) {
	value, ok := reader.values[path]
	if !ok {
		return nil, errors.New("missing")
	}
	return []byte(value), nil
}

func TestProcCheckerReportsRunningProcess(t *testing.T) {
	reader := mapReader{values: map[string]string{"/proc/123/comm": "nginx\n"}}
	lister := fakeLister{entries: []os.DirEntry{fakeEntry{name: "123", isDir: true}}}
	checker := ProcChecker{reader: reader, lister: lister}

	results, err := checker.Check([]string{"nginx", "sshd"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if results["nginx"] != true {
		t.Fatalf("expected nginx to be true")
	}
	if results["sshd"] != false {
		t.Fatalf("expected sshd to be false")
	}
}

func TestProcCheckerReturnsErrorOnListFailure(t *testing.T) {
	checker := ProcChecker{reader: mapReader{values: map[string]string{}}, lister: fakeLister{err: errors.New("fail")}}

	_, err := checker.Check([]string{"nginx"})

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestProcCheckerHandlesEmptyNames(t *testing.T) {
	checker := ProcChecker{reader: mapReader{values: map[string]string{}}, lister: fakeLister{}}

	results, err := checker.Check([]string{})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if len(results) != 0 {
		t.Fatalf("expected empty results")
	}
}

func TestProcCheckerSkipsNonNumericEntries(t *testing.T) {
	reader := mapReader{values: map[string]string{}}
	lister := fakeLister{entries: []os.DirEntry{fakeEntry{name: "abc", isDir: true}, fakeEntry{name: "1", isDir: false}}}
	checker := ProcChecker{reader: reader, lister: lister}

	results, err := checker.Check([]string{"nginx"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if results["nginx"] != false {
		t.Fatalf("expected nginx to be false")
	}
}

func TestProcCheckerSkipsMissingCommFile(t *testing.T) {
	reader := mapReader{values: map[string]string{}}
	lister := fakeLister{entries: []os.DirEntry{fakeEntry{name: "123", isDir: true}}}
	checker := ProcChecker{reader: reader, lister: lister}

	results, err := checker.Check([]string{"nginx"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if results["nginx"] != false {
		t.Fatalf("expected nginx to be false")
	}
}

func TestReadProcessNameReturnsError(t *testing.T) {
	checker := ProcChecker{reader: mapReader{values: map[string]string{}}, lister: fakeLister{}}

	_, err := checker.readProcessName("999")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestServiceCheckerReportsActive(t *testing.T) {
	checker := ServiceChecker{runner: fakeRunner{output: "active\n"}}

	results, err := checker.Check([]string{"sshd"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if results["sshd"] != true {
		t.Fatalf("expected sshd to be active")
	}
}

func TestServiceCheckerReportsInactive(t *testing.T) {
	checker := ServiceChecker{runner: fakeRunner{output: "inactive\n"}}

	results, err := checker.Check([]string{"sshd"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if results["sshd"] != false {
		t.Fatalf("expected sshd to be inactive")
	}
}

func TestServiceCheckerReturnsErrorWhenCommandFails(t *testing.T) {
	checker := ServiceChecker{runner: fakeRunner{err: errors.New("fail")}}

	_, err := checker.Check([]string{"sshd"})

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestServiceCheckerHandlesEmptyNames(t *testing.T) {
	checker := ServiceChecker{runner: fakeRunner{}}

	results, err := checker.Check([]string{})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if len(results) != 0 {
		t.Fatalf("expected empty results")
	}
}

func TestIsNumericHandlesEmpty(t *testing.T) {
	if isNumeric("") {
		t.Fatal("expected empty string to be false")
	}
	if isNumeric("a1") {
		t.Fatal("expected non-numeric to be false")
	}
	if !isNumeric("123") {
		t.Fatal("expected numeric to be true")
	}
}

func TestSystemCommandRunnerRunsCommand(t *testing.T) {
	output, err := SystemCommandRunner{}.Run("echo", "active")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if !strings.Contains(output, "active") {
		t.Fatalf("expected output to contain active")
	}
}

func TestOSHelpersReadFilesAndStats(t *testing.T) {
	tempDir := t.TempDir()
	path := filepath.Join(tempDir, "test.txt")
	if err := os.WriteFile(path, []byte("ok"), 0o600); err != nil {
		t.Fatalf("write failed: %v", err)
	}

	output, err := osFileReader{}.ReadFile(path)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if string(output) != "ok" {
		t.Fatalf("expected ok, got %s", string(output))
	}

	_, err = osStatfsProvider{}.Statfs(tempDir)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
}

func TestOSDirListerReads(t *testing.T) {
	tempDir := t.TempDir()

	_, err := osDirLister{}.ReadDir(tempDir)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
}

func TestNewSystemCollectorBuildsDependencies(t *testing.T) {
	collector := NewSystemCollector(
		[]string{"nginx"},
		[]string{"sshd"},
		[]string{"curl"},
	)

	if collector.reader == nil || collector.statfs == nil {
		t.Fatal("expected dependencies to be initialized")
	}
	if len(collector.processNames) != 1 || len(collector.serviceNames) != 1 {
		t.Fatal("expected configured names to be set")
	}
	if len(collector.packageNames) != 1 {
		t.Fatal("expected package names to be set")
	}
}
