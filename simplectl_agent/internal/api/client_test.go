// Path: simplectl_agent/internal/api/client_test.go
// Description: Validate the agent API client behavior.
package api

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"math"
	"net/http"
	"strings"
	"testing"
)

type roundTripFunc func(*http.Request) (*http.Response, error)

func (handler roundTripFunc) RoundTrip(request *http.Request) (*http.Response, error) {
	return handler(request)
}

func responseWithBody(status int, body string) *http.Response {
	return &http.Response{
		StatusCode: status,
		Body:       io.NopCloser(strings.NewReader(body)),
		Header:     http.Header{"Content-Type": []string{"application/json"}},
	}
}

func TestNewClientTrimsTrailingSlash(t *testing.T) {
	client := NewClient("http://example.com/", "token", nil)

	if strings.HasSuffix(client.baseURL, "/") {
		t.Fatal("expected base URL to be trimmed")
	}
}

func TestRegisterSendsTokenAndPayload(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		if request.Header.Get("Authorization") != "Bearer token" {
			return responseWithBody(http.StatusUnauthorized, ""), nil
		}
		var payload RegisterPayload
		if err := json.NewDecoder(request.Body).Decode(&payload); err != nil {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.Hostname != "host" {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		return responseWithBody(http.StatusOK, ""), nil
	})

	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})
	err := client.Register(context.Background(), RegisterPayload{Hostname: "host"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
}

func TestRegisterReturnsErrorOnFailure(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		return responseWithBody(http.StatusInternalServerError, ""), nil
	})

	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})
	err := client.Register(context.Background(), RegisterPayload{Hostname: "host"})

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestPollJobReturnsNilWhenEmpty(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		if !strings.Contains(request.URL.RawQuery, "hostname=host-1") {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		return responseWithBody(http.StatusOK, "{\"message\":\"No pending jobs.\"}"), nil
	})

	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})
	job, err := client.PollJob(context.Background(), "host-1")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if job != nil {
		t.Fatal("expected nil job")
	}
}

func TestPollJobParsesPayload(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		if !strings.Contains(request.URL.RawQuery, "hostname=host-1") {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		body := "{\"id\":\"job-1\",\"type\":\"run_command\",\"spec\":{\"command\":\"echo hi\"},\"execution_id\":\"exec-1\",\"signature\":\"sig\"}"
		return responseWithBody(http.StatusOK, body), nil
	})

	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})
	job, err := client.PollJob(context.Background(), "host-1")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if job == nil || job.ID != "job-1" {
		t.Fatal("expected job payload")
	}
	if job.Spec["command"] != "echo hi" {
		t.Fatal("expected spec command")
	}
}

func TestPollJobReturnsErrorOnInvalidJSON(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		return responseWithBody(http.StatusOK, "not-json"), nil
	})

	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})
	_, err := client.PollJob(context.Background(), "host-1")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestJobActionsSendPayloads(t *testing.T) {
	calls := 0
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		calls++
		return responseWithBody(http.StatusOK, ""), nil
	})

	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})
	ctx := context.Background()

	if err := client.AckJob(ctx, "job-1", "host-1"); err != nil {
		t.Fatalf("ack error: %v", err)
	}
	if err := client.AppendJobLog(ctx, "job-1", "host-1", "line"); err != nil {
		t.Fatalf("log error: %v", err)
	}
	if err := client.CompleteJob(
		ctx,
		"job-1",
		CompletePayload{Hostname: "host-1", Status: "completed"},
	); err != nil {
		t.Fatalf("complete error: %v", err)
	}
	if calls != 3 {
		t.Fatalf("expected 3 calls, got %d", calls)
	}
}

func TestSendMetricsPostsPayload(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		var payload MetricsPayload
		if err := json.NewDecoder(request.Body).Decode(&payload); err != nil {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.CPUPercent != 1.0 {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.PackagesPendingUpdates != 4 {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.CPUCores != 2 {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.TotalMemoryBytes != 1024 {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.DiskTotalBytes != 2048 {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.DiskUsedBytes != 1024 {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.DiskReadBytes != 256 {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.DiskWriteBytes != 512 {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.OSVersion != "Ubuntu 24.04" {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.PackageVersions["curl"] != "7.88.1" {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		return responseWithBody(http.StatusOK, ""), nil
	})

	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})
	err := client.SendMetrics(
		context.Background(),
		MetricsPayload{
			Hostname:               "host-1",
			CPUPercent:             1.0,
			PackagesPendingUpdates: 4,
			CPUCores:               2,
			TotalMemoryBytes:       1024,
			DiskTotalBytes:         2048,
			DiskUsedBytes:          1024,
			DiskReadBytes:          256,
			DiskWriteBytes:         512,
			OSVersion:              "Ubuntu 24.04",
			PackageVersions:        map[string]string{"curl": "7.88.1"},
		},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
}

func TestHeartbeatPostsPayload(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		var payload HeartbeatPayload
		if err := json.NewDecoder(request.Body).Decode(&payload); err != nil {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.Hostname != "host-1" {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		if payload.Status != "online" {
			return responseWithBody(http.StatusBadRequest, ""), nil
		}
		return responseWithBody(http.StatusOK, ""), nil
	})

	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})
	err := client.Heartbeat(
		context.Background(),
		HeartbeatPayload{Hostname: "host-1", Status: "online"},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
}

func TestDoJSONReturnsMarshalError(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		return responseWithBody(http.StatusOK, ""), nil
	})
	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})

	_, err := client.doJSON(context.Background(), http.MethodPost, "/api/test", math.Inf(1))

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestDoJSONReturnsErrorOnRequestFailure(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		return nil, errors.New("network")
	})
	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})

	_, err := client.doJSON(context.Background(), http.MethodGet, "/api/test", nil)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestDoJSONReturnsErrorOnBadURL(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		return responseWithBody(http.StatusOK, ""), nil
	})
	client := NewClient(":", "token", &http.Client{Transport: transport})

	_, err := client.doJSON(context.Background(), http.MethodGet, "/api/test", nil)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestPollJobReturnsErrorWhenRequestFails(t *testing.T) {
	transport := roundTripFunc(func(request *http.Request) (*http.Response, error) {
		return responseWithBody(http.StatusInternalServerError, ""), nil
	})
	client := NewClient("http://example.com", "token", &http.Client{Transport: transport})

	_, err := client.PollJob(context.Background(), "host-1")

	if err == nil {
		t.Fatal("expected error")
	}
}
