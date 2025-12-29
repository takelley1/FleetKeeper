// Path: simplectl_agent/internal/jobs/signature.go
// Description: Verify signed job payloads using HMAC.
package jobs

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"sort"
)

// SignPayload creates an HMAC signature for the payload.
func SignPayload(payload map[string]interface{}, secret string) (string, error) {
	encoded, err := canonicalJSON(payload)
	if err != nil {
		return "", err
	}
	mac := hmac.New(sha256.New, []byte(secret))
	_, _ = mac.Write(encoded)
	return hex.EncodeToString(mac.Sum(nil)), nil
}

// VerifySignature checks an HMAC signature for the payload.
func VerifySignature(payload map[string]interface{}, signature string, secret string) (bool, error) {
	expected, err := SignPayload(payload, secret)
	if err != nil {
		return false, err
	}
	return hmac.Equal([]byte(expected), []byte(signature)), nil
}

// DeriveSigningSecret returns a deterministic signing secret from the identity token.
func DeriveSigningSecret(token string) string {
	hash := sha256.Sum256([]byte(token))
	return hex.EncodeToString(hash[:])
}

func canonicalJSON(value interface{}) ([]byte, error) {
	buffer := &bytes.Buffer{}
	if err := writeCanonicalJSON(buffer, value); err != nil {
		return nil, err
	}
	return buffer.Bytes(), nil
}

func writeCanonicalJSON(buffer *bytes.Buffer, value interface{}) error {
	switch cast := value.(type) {
	case map[string]interface{}:
		keys := make([]string, 0, len(cast))
		for key := range cast {
			keys = append(keys, key)
		}
		sort.Strings(keys)
		buffer.WriteByte('{')
		for index, key := range keys {
			if index > 0 {
				buffer.WriteByte(',')
			}
			keyJSON, _ := json.Marshal(key)
			buffer.Write(keyJSON)
			buffer.WriteByte(':')
			if err := writeCanonicalJSON(buffer, cast[key]); err != nil {
				return err
			}
		}
		buffer.WriteByte('}')
		return nil
	case []interface{}:
		buffer.WriteByte('[')
		for index, entry := range cast {
			if index > 0 {
				buffer.WriteByte(',')
			}
			if err := writeCanonicalJSON(buffer, entry); err != nil {
				return err
			}
		}
		buffer.WriteByte(']')
		return nil
	case nil:
		buffer.WriteString("null")
		return nil
	default:
		encoded, err := json.Marshal(cast)
		if err != nil {
			return err
		}
		buffer.Write(encoded)
		return nil
	}
}

// BuildJobPayload constructs the payload used for signature verification.
func BuildJobPayload(job Job) (map[string]interface{}, error) {
	if job.ExecutionID == "" {
		return nil, fmt.Errorf("execution id is required")
	}
	return map[string]interface{}{
		"id":           job.ID,
		"type":         job.Type,
		"spec":         job.Spec,
		"execution_id": job.ExecutionID,
	}, nil
}
