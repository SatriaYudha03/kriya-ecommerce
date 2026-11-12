package middleware

import (
	"net/http"
	"strings"
	"sync"
	"time"

	"github.com/gin-gonic/gin"
	"golang.org/x/time/rate"
)

// visitor menyimpan limiter satu klien beserta kapan terakhir terlihat.
type visitor struct {
	limiter  *rate.Limiter
	lastSeen time.Time
}

// RateLimit membatasi request per IP klien dengan token bucket: rps = laju isi ulang
// per detik, burst = kapasitas ember. Path yang diawali salah satu entri skipPrefixes
// (mis. /healthz, webhook Midtrans) tidak dibatasi. rps <= 0 mematikan pembatasan.
//
// IP klien diambil dari c.ClientIP(); di belakang proxy/LB set TRUSTED_PROXIES agar
// X-Forwarded-For dipercaya, kalau tidak semua klien tampak berasal dari IP proxy.
func RateLimit(rps float64, burst int, skipPrefixes ...string) gin.HandlerFunc {
	if rps <= 0 {
		return func(c *gin.Context) { c.Next() }
	}
	if burst < 1 {
		burst = 1
	}

	var (
		mu       sync.Mutex
		visitors = make(map[string]*visitor)
	)

	// Bersihkan entri idle supaya map tidak tumbuh tanpa batas.
	go func() {
		for range time.Tick(time.Minute) {
			mu.Lock()
			for ip, v := range visitors {
				if time.Since(v.lastSeen) > 3*time.Minute {
					delete(visitors, ip)
				}
			}
			mu.Unlock()
		}
	}()

	allow := func(ip string) bool {
		mu.Lock()
		defer mu.Unlock()
		v, ok := visitors[ip]
		if !ok {
			v = &visitor{limiter: rate.NewLimiter(rate.Limit(rps), burst)}
			visitors[ip] = v
		}
		v.lastSeen = time.Now()
		return v.limiter.Allow()
	}

	return func(c *gin.Context) {
		path := c.Request.URL.Path
		for _, p := range skipPrefixes {
			if strings.HasPrefix(path, p) {
				c.Next()
				return
			}
		}
		if !allow(c.ClientIP()) {
			c.Header("Retry-After", "1")
			c.AbortWithStatusJSON(http.StatusTooManyRequests, gin.H{
				"error": gin.H{"code": "rate_limited", "message": "terlalu banyak permintaan, coba lagi sebentar"},
			})
			return
		}
		c.Next()
	}
}
