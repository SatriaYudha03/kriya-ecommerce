package middleware

import (
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/gin-gonic/gin"
)

func newLimitedRouter(rps float64, burst int) *gin.Engine {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(RateLimit(rps, burst, "/healthz"))
	r.GET("/x", func(c *gin.Context) { c.Status(http.StatusOK) })
	r.GET("/healthz", func(c *gin.Context) { c.Status(http.StatusOK) })
	return r
}

func hit(r *gin.Engine, path, remote string) int {
	req := httptest.NewRequest(http.MethodGet, path, nil)
	req.RemoteAddr = remote
	w := httptest.NewRecorder()
	r.ServeHTTP(w, req)
	return w.Code
}

func TestRateLimitBlocksAfterBurst(t *testing.T) {
	r := newLimitedRouter(0.001, 2)
	for i := 0; i < 2; i++ {
		if got := hit(r, "/x", "1.1.1.1:1000"); got != http.StatusOK {
			t.Fatalf("request %d: got %d, want 200", i, got)
		}
	}
	if got := hit(r, "/x", "1.1.1.1:1000"); got != http.StatusTooManyRequests {
		t.Fatalf("got %d, want 429", got)
	}
}

func TestRateLimitPerIP(t *testing.T) {
	r := newLimitedRouter(0.001, 1)
	hit(r, "/x", "1.1.1.1:1000")
	if got := hit(r, "/x", "2.2.2.2:1000"); got != http.StatusOK {
		t.Fatalf("other IP got %d, want 200", got)
	}
}

func TestRateLimitSkipPrefix(t *testing.T) {
	r := newLimitedRouter(0.001, 1)
	for i := 0; i < 5; i++ {
		if got := hit(r, "/healthz", "1.1.1.1:1000"); got != http.StatusOK {
			t.Fatalf("healthz %d: got %d, want 200", i, got)
		}
	}
}

func TestRateLimitDisabled(t *testing.T) {
	r := newLimitedRouter(0, 1)
	for i := 0; i < 5; i++ {
		if got := hit(r, "/x", "1.1.1.1:1000"); got != http.StatusOK {
			t.Fatalf("got %d, want 200", got)
		}
	}
}
