// Path: simplectl_agent/internal/api/client.go
// Description: Provide HTTP client helpers for Simplectl agent communication.
package api

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
)

// Client wraps API communication for the Simplectl agent.
type Client struct {
	baseURL    string
	token      string
	httpClient *http.Client
}

// NewClient constructs an API client.
func NewClient(baseURL string, token string, httpClient *http.Client) *Client {
	trimmed := strings.TrimRight(baseURL, "/")
	if httpClient == nil {
		httpClient = http.DefaultClient
	}
	return &Client{baseURL: trimmed, token: token, httpClient: httpClient}
}

// Register sends registration metadata to the server.
func (client *Client) Register(ctx context.Context, payload RegisterPayload) error {
	_, err := client.doJSON(ctx, http.MethodPost, "/api/agents/register", payload)
	return err
}

// Heartbeat reports agent status to the server.
func (client *Client) Heartbeat(ctx context.Context, payload HeartbeatPayload) error {
	_, err := client.doJSON(ctx, http.MethodPost, "/api/agents/heartbeat", payload)
	return err
}

// SendMetrics posts a metrics snapshot.
func (client *Client) SendMetrics(ctx context.Context, payload MetricsPayload) error {
	_, err := client.doJSON(ctx, http.MethodPost, "/api/agents/metrics", payload)
	return err
}

// PollJob fetches the next pending job, returning nil when none exist.
func (client *Client) PollJob(ctx context.Context, hostname string) (*Job, error) {
	pollURL := fmt.Sprintf("/api/agents/jobs/poll?hostname=%s", url.QueryEscape(hostname))
	resp, err := client.doJSON(ctx, http.MethodGet, pollURL, nil)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	payload := Job{}
	if err := json.NewDecoder(resp.Body).Decode(&payload); err != nil {
		return nil, err
	}
	if payload.ID == "" {
		return nil, nil
	}
	return &payload, nil
}

// AckJob acknowledges job receipt.
func (client *Client) AckJob(ctx context.Context, jobID string, hostname string) error {
	_, err := client.doJSON(
		ctx,
		http.MethodPost,
		jobPath(jobID, "ack"),
		AckPayload{Hostname: hostname},
	)
	return err
}

// AppendJobLog posts an execution log line.
func (client *Client) AppendJobLog(
	ctx context.Context,
	jobID string,
	hostname string,
	logLine string,
) error {
	payload := LogPayload{Hostname: hostname, Log: logLine}
	_, err := client.doJSON(ctx, http.MethodPost, jobPath(jobID, "logs"), payload)
	return err
}

// CompleteJob reports job completion results.
func (client *Client) CompleteJob(
	ctx context.Context,
	jobID string,
	payload CompletePayload,
) error {
	_, err := client.doJSON(ctx, http.MethodPost, jobPath(jobID, "complete"), payload)
	return err
}

func (client *Client) doJSON(
	ctx context.Context,
	method string,
	path string,
	payload interface{},
) (*http.Response, error) {
	var body io.Reader
	if payload != nil {
		raw, err := json.Marshal(payload)
		if err != nil {
			return nil, err
		}
		body = bytes.NewBuffer(raw)
	}
	request, err := http.NewRequestWithContext(ctx, method, client.baseURL+path, body)
	if err != nil {
		return nil, err
	}
	if payload != nil {
		request.Header.Set("Content-Type", "application/json")
	}
	request.Header.Set("Authorization", "Bearer "+client.token)
	response, err := client.httpClient.Do(request)
	if err != nil {
		return nil, err
	}
	if response.StatusCode >= http.StatusBadRequest {
		defer response.Body.Close()
		return nil, fmt.Errorf("unexpected status: %d", response.StatusCode)
	}
	return response, nil
}

func jobPath(jobID string, action string) string {
	return fmt.Sprintf("/api/agents/jobs/%s/%s", jobID, action)
}
