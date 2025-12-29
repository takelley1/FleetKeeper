// Path: simplectl_agent/internal/jobs/signature_test.go
// Description: Ensure job payload signatures match server expectations.
package jobs

import (
	"math"
	"testing"
)

func TestSignAndVerifySignature(t *testing.T) {
	payload := map[string]interface{}{"id": "job-1", "type": "run_command", "spec": map[string]interface{}{"command": "echo"}, "execution_id": "exec"}

	signature, err := SignPayload(payload, "secret")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	valid, err := VerifySignature(payload, signature, "secret")
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if !valid {
		t.Fatal("expected signature to validate")
	}
}

func TestSignPayloadReturnsErrorOnInvalidPayload(t *testing.T) {
	payload := map[string]interface{}{"bad": math.Inf(1)}

	_, err := SignPayload(payload, "secret")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestVerifySignatureReturnsFalseForMismatch(t *testing.T) {
	payload := map[string]interface{}{"id": "job-1", "type": "run_command", "spec": map[string]interface{}{}, "execution_id": "exec"}

	valid, err := VerifySignature(payload, "deadbeef", "secret")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if valid {
		t.Fatal("expected invalid signature")
	}
}

func TestVerifySignatureReturnsErrorOnInvalidPayload(t *testing.T) {
	payload := map[string]interface{}{"bad": math.Inf(1)}

	_, err := VerifySignature(payload, "signature", "secret")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestVerifySignatureHandlesNonHexSignature(t *testing.T) {
	payload := map[string]interface{}{"id": "job-1", "type": "run_command", "spec": map[string]interface{}{}, "execution_id": "exec"}

	valid, err := VerifySignature(payload, "not-hex", "secret")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if valid {
		t.Fatal("expected invalid signature")
	}
}

func TestDeriveSigningSecretIsDeterministic(t *testing.T) {
	first := DeriveSigningSecret("token")
	second := DeriveSigningSecret("token")

	if first == "" {
		t.Fatal("expected signing secret")
	}
	if first != second {
		t.Fatal("expected deterministic signing secret")
	}
}

func TestCanonicalJSONSortsKeys(t *testing.T) {
	payload := map[string]interface{}{"b": 2, "a": 1}

	encoded, err := canonicalJSON(payload)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if string(encoded) != "{\"a\":1,\"b\":2}" {
		t.Fatalf("unexpected canonical JSON: %s", string(encoded))
	}
}

func TestCanonicalJSONHandlesSlicesAndNil(t *testing.T) {
	payload := map[string]interface{}{"items": []interface{}{"a", nil}}

	encoded, err := canonicalJSON(payload)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if string(encoded) != "{\"items\":[\"a\",null]}" {
		t.Fatalf("unexpected canonical JSON: %s", string(encoded))
	}
}

func TestCanonicalJSONHandlesEmptyMap(t *testing.T) {
	encoded, err := canonicalJSON(map[string]interface{}{})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if string(encoded) != "{}" {
		t.Fatalf("unexpected canonical JSON: %s", string(encoded))
	}
}

func TestCanonicalJSONHandlesScalar(t *testing.T) {
	encoded, err := canonicalJSON("value")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if string(encoded) != "\"value\"" {
		t.Fatalf("unexpected canonical JSON: %s", string(encoded))
	}
}

func TestCanonicalJSONReturnsErrorOnSliceEntry(t *testing.T) {
	payload := map[string]interface{}{"items": []interface{}{math.Inf(1)}}

	_, err := canonicalJSON(payload)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCanonicalJSONReturnsErrorForInvalidValue(t *testing.T) {
	payload := map[string]interface{}{"bad": math.Inf(1)}

	_, err := canonicalJSON(payload)

	if err == nil {
		t.Fatal("expected error for invalid JSON")
	}
}

func TestBuildJobPayloadRequiresExecutionID(t *testing.T) {
	_, err := BuildJobPayload(Job{ID: "job-1", Type: JobTypeRunCommand, Spec: map[string]interface{}{}})

	if err == nil {
		t.Fatal("expected error when execution id missing")
	}
}

func TestBuildJobPayloadReturnsMap(t *testing.T) {
	payload, err := BuildJobPayload(Job{ID: "job-1", Type: JobTypeRunCommand, Spec: map[string]interface{}{}, ExecutionID: "exec"})

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if payload["execution_id"] != "exec" {
		t.Fatal("expected execution id in payload")
	}
}
