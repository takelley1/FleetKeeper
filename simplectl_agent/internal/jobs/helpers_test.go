// Path: simplectl_agent/internal/jobs/helpers_test.go
// Description: Cover job helper functions for command building and IO.
package jobs

import (
	"context"
	"errors"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

type roundTripFunc func(*http.Request) (*http.Response, error)

func (handler roundTripFunc) RoundTrip(request *http.Request) (*http.Response, error) {
	return handler(request)
}

func TestBuildInstallCommandUsesOverride(t *testing.T) {
	command, err := buildInstallCommand(map[string]interface{}{"command": "custom"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if command != "custom" {
		t.Fatalf("expected custom command, got %s", command)
	}
}

func TestBuildInstallCommandRequiresPackage(t *testing.T) {
	_, err := buildInstallCommand(map[string]interface{}{})

	if err == nil {
		t.Fatal("expected error when package missing")
	}
}

func TestBuildInstallCommandWithoutVersion(t *testing.T) {
	command, err := buildInstallCommand(map[string]interface{}{"package": "nginx"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if command != "sudo apt-get install -y nginx" {
		t.Fatalf("unexpected command: %s", command)
	}
}

func TestBuildRestartCommandRequiresService(t *testing.T) {
	_, err := buildRestartCommand(map[string]interface{}{})

	if err == nil {
		t.Fatal("expected error when service missing")
	}
}

func TestBuildRestartCommandUsesOverride(t *testing.T) {
	command, err := buildRestartCommand(map[string]interface{}{"command": "restart now"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if command != "restart now" {
		t.Fatalf("unexpected command: %s", command)
	}
}

func TestBuildRebootCommandUsesOverride(t *testing.T) {
	command, err := buildRebootCommand(map[string]interface{}{"command": "shutdown -r now"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if command != "shutdown -r now" {
		t.Fatalf("expected override command, got %s", command)
	}
}

func TestBuildUpdatePackagesCommandUsesOverride(t *testing.T) {
	command, err := buildUpdatePackagesCommand(
		map[string]interface{}{"command": "sudo yum update -y"},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if command != "sudo yum update -y" {
		t.Fatalf("expected override command, got %s", command)
	}
}

func TestStringFromSpecHandlesMissingAndNonString(t *testing.T) {
	if _, ok := stringFromSpec(map[string]interface{}{}, "command"); ok {
		t.Fatal("expected missing key to return false")
	}
	if _, ok := stringFromSpec(map[string]interface{}{"command": 1}, "command"); ok {
		t.Fatal("expected non-string to return false")
	}
	if _, ok := stringFromSpec(map[string]interface{}{"command": " "}, "command"); ok {
		t.Fatal("expected blank string to return false")
	}
}

func TestBoolFromSpecHandlesValues(t *testing.T) {
	if boolFromSpec(map[string]interface{}{}, "flag") {
		t.Fatal("expected missing key to return false")
	}
	if !boolFromSpec(map[string]interface{}{"flag": true}, "flag") {
		t.Fatal("expected bool true to return true")
	}
	if !boolFromSpec(map[string]interface{}{"flag": "1"}, "flag") {
		t.Fatal("expected string 1 to return true")
	}
	if !boolFromSpec(map[string]interface{}{"flag": "yes"}, "flag") {
		t.Fatal("expected string yes to return true")
	}
	if boolFromSpec(map[string]interface{}{"flag": "no"}, "flag") {
		t.Fatal("expected string no to return false")
	}
	if boolFromSpec(map[string]interface{}{"flag": 2}, "flag") {
		t.Fatal("expected non-string non-bool to return false")
	}
}

func TestSplitLogsTrimsEmptyLines(t *testing.T) {
	logs := splitLogs("one\n\n two \n")

	if len(logs) != 2 {
		t.Fatalf("expected 2 log lines, got %d", len(logs))
	}
	if logs[1] != "two" {
		t.Fatalf("expected trimmed line, got %s", logs[1])
	}
}

func TestShellRunnerCapturesOutput(t *testing.T) {
	result, err := ShellRunner{}.Run(context.Background(), "echo ok")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if result.ExitCode != 0 {
		t.Fatalf("expected exit code 0, got %d", result.ExitCode)
	}
	if !strings.Contains(result.Output, "ok") {
		t.Fatalf("expected output to contain ok")
	}
}

func TestShellRunnerCapturesExitCode(t *testing.T) {
	result, err := ShellRunner{}.Run(context.Background(), "exit 1")

	if err == nil {
		t.Fatal("expected error")
	}
	if result.ExitCode == 0 {
		t.Fatal("expected non-zero exit code")
	}
}

func TestShellRunnerHandlesCanceledContext(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	result, err := ShellRunner{}.Run(ctx, "echo skipped")

	if err == nil {
		t.Fatal("expected error")
	}
	if result.ExitCode == 0 {
		t.Fatal("expected exit code to be non-zero")
	}
}

func TestNewExecutorDefaults(t *testing.T) {
	executor := NewExecutor(nil, nil)

	if executor == nil {
		t.Fatal("expected executor")
	}
	if executor.runner == nil || executor.fetcher == nil {
		t.Fatal("expected defaults to be set")
	}
}

func TestHTTPFetcherWritesFile(t *testing.T) {
	tempDir := t.TempDir()
	target := filepath.Join(tempDir, "config.txt")
	client := &http.Client{
		Transport: roundTripFunc(func(request *http.Request) (*http.Response, error) {
			return &http.Response{
				StatusCode: http.StatusOK,
				Body:       io.NopCloser(strings.NewReader("config")),
				Header:     http.Header{"Content-Type": []string{"text/plain"}},
			}, nil
		}),
	}
	fetcher := HTTPFetcher{Client: client}

	bytesWritten, err := fetcher.Fetch(context.Background(), "http://example.com", target)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if bytesWritten != int64(len("config")) {
		t.Fatalf("expected bytes written to match")
	}
	content, err := os.ReadFile(target)
	if err != nil {
		t.Fatalf("read file failed: %v", err)
	}
	if string(content) != "config" {
		t.Fatalf("unexpected content: %s", string(content))
	}
}

func TestHTTPFetcherReturnsErrorOnStatus(t *testing.T) {
	client := &http.Client{
		Transport: roundTripFunc(func(request *http.Request) (*http.Response, error) {
			return &http.Response{
				StatusCode: http.StatusBadRequest,
				Body:       io.NopCloser(strings.NewReader("")),
			}, nil
		}),
	}
	fetcher := HTTPFetcher{Client: client}

	_, err := fetcher.Fetch(context.Background(), "http://example.com", "/tmp/ignored")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestHTTPFetcherReturnsErrorOnMkdirFailure(t *testing.T) {
	tempDir := t.TempDir()
	filePath := filepath.Join(tempDir, "file")
	if err := os.WriteFile(filePath, []byte("x"), 0o600); err != nil {
		t.Fatalf("write failed: %v", err)
	}
	target := filepath.Join(filePath, "config.txt")
	client := &http.Client{
		Transport: roundTripFunc(func(request *http.Request) (*http.Response, error) {
			return &http.Response{
				StatusCode: http.StatusOK,
				Body:       io.NopCloser(strings.NewReader("config")),
			}, nil
		}),
	}
	fetcher := HTTPFetcher{Client: client}

	_, err := fetcher.Fetch(context.Background(), "http://example.com", target)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestHTTPFetcherReturnsErrorOnBadURL(t *testing.T) {
	fetcher := HTTPFetcher{}

	_, err := fetcher.Fetch(context.Background(), "http://[::1", "/tmp/ignored")

	if err == nil {
		t.Fatal("expected error for bad URL")
	}
}

func TestHTTPFetcherReturnsErrorOnClientFailure(t *testing.T) {
	client := &http.Client{
		Transport: roundTripFunc(func(request *http.Request) (*http.Response, error) {
			return nil, errors.New("network")
		}),
	}
	fetcher := HTTPFetcher{Client: client}

	_, err := fetcher.Fetch(context.Background(), "http://example.com", "/tmp/ignored")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestHTTPFetcherReturnsErrorOnCreateFailure(t *testing.T) {
	tempDir := t.TempDir()
	client := &http.Client{
		Transport: roundTripFunc(func(request *http.Request) (*http.Response, error) {
			return &http.Response{
				StatusCode: http.StatusOK,
				Body:       io.NopCloser(strings.NewReader("config")),
			}, nil
		}),
	}
	fetcher := HTTPFetcher{Client: client}

	_, err := fetcher.Fetch(context.Background(), "http://example.com", tempDir)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestHTTPFetcherReturnsErrorOnCopyFailure(t *testing.T) {
	tempDir := t.TempDir()
	target := filepath.Join(tempDir, "config.txt")
	reader := &errorReader{}
	client := &http.Client{
		Transport: roundTripFunc(func(request *http.Request) (*http.Response, error) {
			return &http.Response{
				StatusCode: http.StatusOK,
				Body:       io.NopCloser(reader),
			}, nil
		}),
	}
	fetcher := HTTPFetcher{Client: client}

	_, err := fetcher.Fetch(context.Background(), "http://example.com", target)

	if err == nil {
		t.Fatal("expected error")
	}
}

type errorReader struct{}

func (reader *errorReader) Read(buffer []byte) (int, error) {
	return 0, errors.New("read")
}
