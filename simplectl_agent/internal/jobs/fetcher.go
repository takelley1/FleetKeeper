// Path: simplectl_agent/internal/jobs/fetcher.go
// Description: Download artifacts for fetch_config jobs.
package jobs

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
)

// HTTPFetcher downloads files over HTTP.
type HTTPFetcher struct {
	Client *http.Client
}

// Fetch downloads the URL and writes it to the path.
func (fetcher HTTPFetcher) Fetch(ctx context.Context, url string, path string) (int64, error) {
	client := fetcher.Client
	if client == nil {
		client = http.DefaultClient
	}
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return 0, err
	}
	response, err := client.Do(request)
	if err != nil {
		return 0, err
	}
	defer response.Body.Close()
	if response.StatusCode >= http.StatusBadRequest {
		return 0, fmt.Errorf("unexpected status: %d", response.StatusCode)
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
		return 0, err
	}
	file, err := os.Create(path)
	if err != nil {
		return 0, err
	}
	defer file.Close()
	return io.Copy(file, response.Body)
}
